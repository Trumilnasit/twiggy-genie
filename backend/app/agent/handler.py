"""Orchestrates one chat message. Approvals are decided here, in code, before any model is consulted:
only a pure "yes" (or the Confirm button) can lead to place_order or cancel_order, and the model only
words the replies that are not fixed templates.
"""
import asyncio
import logging
from typing import AsyncIterator

from sqlalchemy.orm import Session

from app.agent.approval import is_pure_affirmative, is_pure_negative
from app.agent import grounding, group_chat, loop, swap
from app.agent.loop import Event, TurnContext
from app.agent.scope import (VAGUE_QUESTION, is_context_question, is_off_topic, is_vague_request, off_topic_reply,
                             small_talk_kind, small_talk_reply)
from app.agent.state import State, add_message, can_place, load_history, save_state
from app.config import get_settings
from app.models import Conversation, User
from app.services.menu import get_menu
from app.services.preferences import preference_hint
from app.services.profile import profile_view
from app.services.suggestions import context_answer, context_for, suggestions_for

log = logging.getLogger(__name__)
INTERRUPTED_REPLY = "Sorry, that request didn't finish. Please send it again."
STALE_PREVIEW_CODES = {"CONFIRMATION_EXPIRED", "CART_CHANGED", "CONFIRMATION_SUPERSEDED"}


def approval_kind(text: str | None, action: dict | None) -> str | None:
    """"yes", "no" or None. Buttons and pure phrases count; anything with extra words does not."""
    if action:
        return "yes" if action["type"] == "confirm" else "no"
    if text and is_pure_affirmative(text):
        return "yes"
    if text and is_pure_negative(text):
        return "no"
    return None


def profile_snapshot(user: User) -> dict:
    return {"city": user.city, "neighbourhood": user.neighbourhood, "diet": user.diet,
            "allergens": sorted(user.allergens or []), "budget": user.default_budget}


def profile_change_note(old: dict | None, new: dict) -> str:
    """Tells the model what changed in the profile since the previous turn, so it stops repeating old facts."""
    changes = [f"{key} {old[key]} -> {new[key]}" for key in new if old and old.get(key) != new[key]]
    if not changes:
        return ""
    return ("The user's profile changed since their last message (" + "; ".join(changes) + "). "
            "Use only the current profile above and ignore the older values mentioned earlier in the conversation.")


def warnings_message(preview: dict) -> str:
    """One message listing every warning of the preview, asked before the second approval."""
    lines = []
    if "OVER_BUDGET" in preview["warnings"]:
        lines.append(f"- Over budget: this order is Rs {preview['over_budget_by']} above your budget.")
    if "HIGH_VALUE" in preview["warnings"]:
        lines.append(f"- High value: the total is Rs {preview['total']}, above Rs {get_settings().high_value_threshold}.")
    return ("Before I place this order, please note:\n" + "\n".join(lines)
            + f"\nReply yes again to place the order for Rs {preview['total']}, or no to cancel.")


def _reply(ctx: TurnContext, text: str) -> list[Event]:
    ctx.final_text = text
    return loop.token_events(text)


async def _cart_event(ctx: TurnContext) -> list[Event]:
    result = await ctx.mcp.call("view_cart", {}, loop.TOOL_TIMEOUT_S)
    return [("cart", result.data["cart"])] if result.ok else []


async def _place(ctx: TurnContext) -> list[Event]:
    """place_order with the stored id and every stored warning code. Reachable only via can_place."""
    preview = ctx.last_preview
    result, trace = await loop.execute(ctx, "place_order", {
        "confirmation_id": preview["confirmation_id"], "acknowledge_warnings": preview["warnings"]})
    if result.ok:
        order = result.data["order"]
        ctx.state, ctx.last_preview = State.PLACED, None
        text = (f"Your order {order['order_id']} from {order['restaurant']['name']} is placed. Total Rs {order['total']}, "
                f"arriving in about {order['eta_minutes']} minutes at {order['address']}. Pay on delivery.")
        return [trace, ("order", order), *await _cart_event(ctx), *_reply(ctx, text)]
    loop.set_state(ctx, State.CART_BUILDING)
    ctx.last_preview = None
    if result.code in STALE_PREVIEW_CODES:
        events = await loop.do_preview(ctx)  # shows a fresh card; the user must approve it again
        if ctx.state == State.PREVIEW_SHOWN:
            ctx.final_text = "That preview was out of date, so here is an updated one. " + ctx.final_text
        return [trace, *events, *loop.token_events(ctx.final_text)]
    return [trace, *_reply(ctx, f"I couldn't place the order: {result.error['message']} {result.error['hint']}".strip())]


async def _approve(ctx: TurnContext) -> list[Event]:
    if ctx.state == State.PREVIEW_SHOWN and ctx.last_preview["warnings"]:
        loop.set_state(ctx, State.WARNINGS_PENDING)
        return _reply(ctx, warnings_message(ctx.last_preview))
    return await _place(ctx)


async def _resolve_pending(ctx: TurnContext, kind: str) -> list[Event]:
    """The user answered yes or no to a replace-cart or cancel-order question."""
    action, ctx.pending_action = ctx.pending_action, None
    if kind == "no":
        return _reply(ctx, "Okay, I left your cart as it is." if action["type"] == "replace"
                      else f"Okay, order {action['order_id']} stays as it is.")
    if action["type"] == "cancel":
        result, trace = await loop.execute(ctx, "cancel_order", {"order_id": action["order_id"]})
        text = (f"Order {action['order_id']} is cancelled." if result.ok
                else f"I couldn't cancel it: {result.error['message']}")
        return [trace, *_reply(ctx, text)]
    result, trace = await loop.execute(ctx, "add_to_cart", {**action["args"], "replace_cart": True})
    if not result.ok:
        return [trace, *_reply(ctx, f"I couldn't replace your cart: {result.error['message']}")]
    events = [trace, *loop.apply_result(ctx, "add_to_cart", action["args"], result), *await loop.do_preview(ctx)]
    return [*events, *loop.token_events(ctx.final_text)]


async def _approval(ctx: TurnContext, kind: str, action: dict | None) -> list[Event] | None:
    """Events for an approval or refusal, or None when there is nothing to approve (the message goes to the model)."""
    wants_preview = bool(action and action.get("confirmation_id"))
    if ctx.pending_action and not wants_preview:
        return await _resolve_pending(ctx, kind)
    if not (can_place(ctx.state) and ctx.last_preview):
        return None if not action else _reply(ctx, "There is no order waiting for confirmation.")
    if wants_preview and action["confirmation_id"] != ctx.last_preview["confirmation_id"]:
        return _reply(ctx, "That preview is out of date. Please use the latest one.")
    if kind == "no":
        ctx.state, ctx.last_preview = State.BROWSING, None
        return _reply(ctx, "Okay, I won't place the order. Your cart is saved. Tell me what to change.")
    return await _approve(ctx)


async def _small_talk(ctx: TurnContext, user: User, kind: str) -> list[Event]:
    info = await asyncio.to_thread(suggestions_for, user.city)
    first = (user.name or "").strip().split(" ")[0]
    events = _reply(ctx, small_talk_reply(kind, first, info["period"]))
    return [*events, ("suggestions", {"items": info["prompts"]})] if kind in ("hello", "ack") else events


async def handle_turn(db: Session, conv: Conversation, user: User, mcp, router,
                      text: str | None, action: dict | None) -> AsyncIterator[Event]:
    """Run one user message to completion, persisting messages and conversation state."""
    state = State.BROWSING if conv.state == State.PLACED.value else State(conv.state)  # PLACED ends with the next message
    cart = await mcp.call("view_cart", {}, loop.TOOL_TIMEOUT_S)  # the server, not memory, is the source of truth
    cart_data = cart.data.get("cart", {}) if cart.ok else {}
    if state == State.BROWSING and cart_data.get("lines"):
        state = State.CART_BUILDING  # items added from the browse page
    profile = {**profile_view(user), "budget": user.default_budget}
    snapshot = profile_snapshot(user)
    seen_dishes = dict(conv.seen_dishes or {})
    grounding.remember(seen_dishes, "view_cart", {"cart": cart_data})
    ctx = TurnContext(router, mcp, profile, cart_data, load_history(db, conv), text or "", state,
                      conv.last_preview, conv.pending_action,
                      usual_hint=preference_hint(db, user), seen_dishes=seen_dishes,
                      context_line=(await asyncio.to_thread(context_for, user.city))["line"],
                      profile_note=profile_change_note(conv.profile_snapshot, snapshot),
                      group_starter=lambda restaurant_id, name=None: group_chat.start_for_chat(
                          db, user, restaurant_id, ctx.seen_dishes, name, ctx.user_text))
    add_message(db, conv, "user", text or ("Confirm" if action["type"] == "confirm" else "Decline"))
    replied = False
    try:
        kind = approval_kind(text, action)
        talk = small_talk_kind(text) if text else None
        events = await _approval(ctx, kind, action) if kind else None
        if events is not None:
            for event in events:
                yield event
        elif talk:
            for event in await _small_talk(ctx, user, talk):  # greetings and thanks: template, no model call
                yield event
        elif text and is_context_question(text):
            answer = await asyncio.to_thread(context_answer, user.city)  # weather, time, date: template, no model call
            for event in [*_reply(ctx, answer["text"]), ("suggestions", {"items": answer["prompts"]})]:
                yield event
        elif text and is_vague_request(text, not cart_data.get("lines")):
            ctx.pending_action = None
            for event in _reply(ctx, VAGUE_QUESTION):  # nothing to search or edit: one question, no model call
                yield event
        elif text and is_off_topic(text):
            period = (await asyncio.to_thread(context_for, user.city))["period"]
            for event in _reply(ctx, off_topic_reply(text, period)):  # refused in code, the model is never called
                yield event
        elif text and cart_data.get("lines") and (swap_request := swap.parse_swap(text)):
            ctx.pending_action = None  # "swap X for Y": code picks, adds, removes and previews; no model call
            for event in await swap.run_swap(ctx, swap_request, lambda rid: get_menu(db, user, rid)):
                yield event
        elif text and ((target := group_chat.link_target(text))
                       or (cart_data.get("restaurant") and group_chat.wants_group_order(text))):
            ctx.pending_action = None
            outcome = await loop.start_group(ctx, None, target)  # "share link for <name>" or "share my cart": no model call
            if not outcome.end:
                ctx.final_text = outcome.content["error"]["message"]
            for event in [*outcome.events, *loop.token_events(ctx.final_text)]:
                yield event
        else:
            ctx.pending_action = None  # any other message abandons an open replace or cancel question
            async for event in loop.run_turn(ctx):
                yield event
        if not ctx.final_text:  # every turn must end with something the user can read
            log.warning("Turn ended without a reply for conversation %s", conv.id)
            for event in _reply(ctx, loop.EMPTY_REPLY):
                yield event
        add_message(db, conv, "assistant", ctx.final_text, ctx.model_name)
        replied = True
        yield "state", {"state": ctx.state.value}
    finally:
        if not replied:  # an error or a closed connection: leave a visible note instead of a silent gap
            add_message(db, conv, "assistant", INTERRUPTED_REPLY)
        conv.seen_dishes, conv.profile_snapshot = ctx.seen_dishes, snapshot  # committed by save_state
        save_state(db, conv, ctx.state, ctx.last_preview, ctx.pending_action)
