"""Group orders: friends join by invite code and add their own dishes; the host places one order.

Every dish is checked against its OWNER's diet and allergens (never the host's), and checked again
when the host previews and places, because any profile can change meanwhile. The host's order is a
normal Order, so tracking, cancelling and the Orders page work unchanged.
"""
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock, get_clock
from app.config import get_settings
from app.errors import RuleError
from app.models import (
    Dish, GroupLine, GroupMember, GroupOrder, GuardrailLog, Order, OrderItem, Restaurant, User, new_id,
)
from app.rules.eta import cart_eta_minutes, haversine_km, is_deliverable, travel_minutes
from app.rules.guardrails import check_dish, violation_message, warnings
from app.rules.lifecycle import stage_durations
from app.rules.sanitizer import clean_name
from app.services.cart import get_cart
from app.services.menu import get_menu
from app.services.profile import address_text

GROUP_TTL = timedelta(hours=2)
CONFIRMATION_TTL = timedelta(seconds=get_settings().confirmation_ttl_seconds)
MAX_MEMBERS = 10
MODES = ("add", "set_quantity")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite drops tzinfo


def _now(clock: Clock | None) -> datetime:
    return (clock or get_clock()).now()


def _not_found() -> RuleError:
    # Same error for unknown groups and groups the caller is not part of, so ids cannot be probed.
    return RuleError("NOT_FOUND", "No such group order.")


def _closed(group: GroupOrder, now: datetime) -> RuleError:
    reason = "expired" if group.status == "OPEN" and now >= _utc(group.expires_at) else group.status.lower()
    return RuleError("GROUP_CLOSED", "This group order is no longer open.", {"status": reason},
                     "Ask the host to start a new group order.")


def _shown_status(group: GroupOrder, now: datetime) -> str:
    return "EXPIRED" if group.status == "OPEN" and now >= _utc(group.expires_at) else group.status


def _require_open(group: GroupOrder, now: datetime) -> None:
    if _shown_status(group, now) != "OPEN":
        raise _closed(group, now)


def _member_of(group: GroupOrder, user: User) -> GroupMember | None:
    return next((m for m in group.members if m.user_id == user.id), None)


def _load(session: Session, user: User, group_id: str) -> tuple[GroupOrder, GroupMember]:
    group = session.get(GroupOrder, group_id) if isinstance(group_id, str) else None
    member = _member_of(group, user) if group else None
    if member is None:
        raise _not_found()
    return group, member


def _require_host(group: GroupOrder, user: User) -> None:
    if group.host_id != user.id:
        raise RuleError("NOT_GROUP_HOST", "Only the host can do this.", {}, "Ask the host.")


def _display_name(user: User) -> str:
    return clean_name(user.name) if user.name else "A friend"


def _restaurant_ref(restaurant: Restaurant) -> dict:
    return {"id": restaurant.id, "name": clean_name(restaurant.name)}


def share_url(group: GroupOrder) -> str:
    return f"/join/{group.invite_code}"


def _set_lines(member: GroupMember, lines: dict[str, int]) -> None:
    member.lines.clear()
    member.lines.extend(GroupLine(member_id=member.id, dish_id=d, quantity=q) for d, q in lines.items())


def start_group(session: Session, host: User, restaurant_id: str | None, clock: Clock | None = None) -> dict:
    now = _now(clock)
    cart = get_cart(session, host)
    restaurant_id = restaurant_id or cart.restaurant_id
    if not restaurant_id:
        raise RuleError("VALIDATION_ERROR", "Pick a restaurant for the group order.", {"field": "restaurant_id"})
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise RuleError("NOT_FOUND", f"Restaurant {restaurant_id!r} was not found.")
    if not restaurant.is_open:
        raise RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                        {"restaurant_id": restaurant.id}, "Pick an open restaurant.")
    distance = haversine_km(host.lat, host.lng, restaurant.lat, restaurant.lng)
    if not is_deliverable(distance):
        raise RuleError("NOT_DELIVERABLE", f"{clean_name(restaurant.name)} is too far to deliver to you.",
                        {"restaurant_id": restaurant.id, "distance_km": round(distance, 1)}, "Pick a closer restaurant.")

    # One live group per host: the same restaurant returns the existing group, another one replaces it.
    for old in session.scalars(select(GroupOrder).where(
            GroupOrder.host_id == host.id, GroupOrder.status.in_(("OPEN", "LOCKED")))):
        if old.restaurant_id == restaurant.id and _shown_status(old, now) in ("OPEN", "LOCKED"):
            return group_view(session, host, old, clock)
        old.status, old.preview = "CANCELLED", None

    group = GroupOrder(restaurant_id=restaurant.id, host_id=host.id, invite_code=secrets.token_urlsafe(12),
                       expires_at=now + GROUP_TTL)
    host_member = GroupMember(user_id=host.id)
    group.members.append(host_member)
    session.add(group)
    session.flush()
    if cart.restaurant_id == restaurant.id:  # the host's cart was already checked against the host's profile
        _set_lines(host_member, {l.dish_id: l.quantity for l in cart.lines})
    session.commit()
    return group_view(session, host, group, clock)


def invite_info(session: Session, code: str, clock: Clock | None = None) -> dict:
    """Public preview for the join page (shown before sign-in): only first name, restaurant and state."""
    now = _now(clock)
    group = session.scalar(select(GroupOrder).where(GroupOrder.invite_code == code)) if isinstance(code, str) else None
    if group is None:
        raise _not_found()
    host = session.get(User, group.host_id)
    return {
        "host_name": _display_name(host).split(" ")[0],
        "restaurant": _restaurant_ref(session.get(Restaurant, group.restaurant_id)),
        "status": _shown_status(group, now),
        "expires_at": _utc(group.expires_at).isoformat(),
    }


def join_group(session: Session, user: User, invite_code: str, clock: Clock | None = None) -> dict:
    now = _now(clock)
    group = session.scalar(select(GroupOrder).where(GroupOrder.invite_code == invite_code)) \
        if isinstance(invite_code, str) else None
    if group is None:
        raise _not_found()
    if _member_of(group, user) is None:  # joining twice is harmless
        _require_open(group, now)
        if len(group.members) >= MAX_MEMBERS:
            raise RuleError("GROUP_FULL", f"This group order already has {MAX_MEMBERS} people.")
        group.members.append(GroupMember(user_id=user.id))
        session.commit()
    return group_view(session, user, group, clock)


def _dish_for_group(session: Session, group: GroupOrder, dish_id) -> Dish:
    dish = session.get(Dish, dish_id) if isinstance(dish_id, str) else None
    if dish is None:
        raise RuleError("DISH_NOT_FOUND", "No such dish.", {"dish_id": dish_id}, "Pick a dish from the menu.")
    if dish.restaurant_id != group.restaurant_id:
        raise RuleError("WRONG_RESTAURANT", "This dish is not from the group's restaurant.",
                        {"dish_id": dish.id}, "Pick a dish from the group's menu.")
    return dish


def _guard(session: Session, owner: User, dish: Dish, tool: str, for_whom: str = "") -> None:
    """The one safety check: the dish must pass check_dish for the person who will eat it."""
    violations = check_dish(owner.diet, owner.allergens or [], dish)
    if violations:
        v = violations[0]
        session.add(GuardrailLog(rule=v.code, user_id=owner.id, tool=tool, dish_id=dish.id))
        session.commit()  # kept even though the call is rejected
        raise RuleError(v.code, f"{clean_name(dish.name)}{for_whom}: {violation_message(v)}",
                        {"dish_id": dish.id, "dish_name": clean_name(dish.name), "violation": v.detail},
                        "Pick another dish; allergens and diet can only be changed on the profile page.")


def set_item(session: Session, user: User, group_id: str, dish_id: str, quantity,
             mode: str = "add", clock: Clock | None = None) -> dict:
    now = _now(clock)
    group, member = _load(session, user, group_id)
    _require_open(group, now)
    if mode not in MODES:
        raise RuleError("VALIDATION_ERROR", f"mode must be one of {MODES}.", {"field": "mode"})
    dish = _dish_for_group(session, group, dish_id)
    lines = {l.dish_id: l.quantity for l in member.lines}
    max_q = get_settings().max_cart_line_quantity
    valid_int = isinstance(quantity, int) and not isinstance(quantity, bool)
    if mode == "set_quantity" and quantity == 0 and valid_int:  # taking a dish out is always allowed
        lines.pop(dish.id, None)
    else:
        restaurant = session.get(Restaurant, group.restaurant_id)
        if not restaurant.is_open:
            raise RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                            {"restaurant_id": restaurant.id}, "The group order cannot continue.")
        _guard(session, user, dish, "group_add_item")
        new_q = quantity if mode == "set_quantity" or not valid_int else lines.get(dish.id, 0) + quantity
        if not valid_int or quantity < 1 or new_q > max_q:
            raise RuleError("QUANTITY_INVALID", f"Quantity must be a whole number from 1 to {max_q}.",
                            {"dish_id": dish.id, "quantity": quantity})
        lines[dish.id] = new_q
    _set_lines(member, lines)
    session.commit()
    return group_view(session, user, group, clock)


def remove_item(session: Session, user: User, group_id: str, member_id: str, dish_id: str,
                clock: Clock | None = None) -> dict:
    """A member removes their own dish; the host can remove anyone's."""
    group, me = _load(session, user, group_id)
    _require_open(group, _now(clock))
    target = next((m for m in group.members if m.id == member_id), None)
    if target is None:
        raise RuleError("NOT_A_MEMBER", "That person is not in this group order.", {"member_id": member_id})
    if target.id != me.id:
        _require_host(group, user)
    _set_lines(target, {l.dish_id: l.quantity for l in target.lines if l.dish_id != dish_id})
    session.commit()
    return group_view(session, user, group, clock)


def remove_member(session: Session, user: User, group_id: str, member_id: str, clock: Clock | None = None) -> dict:
    group, _ = _load(session, user, group_id)
    _require_host(group, user)
    _require_open(group, _now(clock))
    target = next((m for m in group.members if m.id == member_id), None)
    if target is None:
        raise RuleError("NOT_A_MEMBER", "That person is not in this group order.", {"member_id": member_id})
    if target.user_id == group.host_id:
        raise RuleError("VALIDATION_ERROR", "The host cannot be removed.", {"field": "member_id"})
    group.members.remove(target)
    session.commit()
    return group_view(session, user, group, clock)


def _review_lines(session: Session, group: GroupOrder) -> tuple[list[tuple[GroupMember, Dish, int]], dict[str, Dish]]:
    rows = [(m, l) for m in group.members for l in m.lines]
    dishes = {d.id: d for d in session.scalars(select(Dish).where(Dish.id.in_({l.dish_id for _, l in rows})))}
    return [(m, dishes[l.dish_id], l.quantity) for m, l in rows], dishes


def _recheck_members(session: Session, group: GroupOrder, tool: str) -> list[tuple[GroupMember, Dish, int]]:
    """Each member's dishes against that member's CURRENT profile."""
    rows, _ = _review_lines(session, group)
    owners = {u.id: u for u in session.scalars(select(User).where(User.id.in_([m.user_id for m in group.members])))}
    for member, dish, _qty in rows:
        owner = owners[member.user_id]
        _guard(session, owner, dish, tool, f" (for {_display_name(owner)})")
    return rows


def _merged_lines(rows) -> list[dict]:
    """The same dish chosen by several people becomes one line (an order has one line per dish)."""
    merged: dict[str, dict] = {}
    for _member, dish, qty in rows:
        line = merged.setdefault(dish.id, {"dish_id": dish.id, "name": clean_name(dish.name), "price": dish.price,
                                           "quantity": 0, "veg_type": dish.veg_type})
        line["quantity"] += qty
    out = sorted(merged.values(), key=lambda l: l["dish_id"])
    for line in out:
        line["line_total"] = line["price"] * line["quantity"]
    return out


def checkout(session: Session, host: User, group_id: str, clock: Clock | None = None) -> dict:
    """Lock the group and issue a review with a confirmation id. Calling it again re-issues the review."""
    now = _now(clock)
    group, _ = _load(session, host, group_id)
    _require_host(group, host)
    if group.status != "LOCKED":  # a locked group may be reviewed again to get a fresh confirmation
        _require_open(group, now)
    restaurant = session.get(Restaurant, group.restaurant_id)
    if not restaurant.is_open:
        raise RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                        {"restaurant_id": restaurant.id}, "The group order cannot continue.")
    rows = _recheck_members(session, group, "group_checkout")
    if not rows:
        raise RuleError("GROUP_EMPTY", "Nobody has added anything yet.", {}, "Add dishes before checking out.")
    lines = _merged_lines(rows)
    total = sum(l["line_total"] for l in lines)
    # Budget is a personal setting, so only the high-value rule applies to a shared order.
    codes = [w for w in warnings(total, float("inf")) if w == "HIGH_VALUE"]
    expires_at = now + CONFIRMATION_TTL
    group.status = "LOCKED"
    group.preview = {"confirmation_id": "gconf_" + secrets.token_urlsafe(24), "expires_at": expires_at.isoformat(),
                     "total": total, "warnings": codes}
    session.commit()
    return group_view(session, host, group, clock)


def review_view(session: Session, host: User, group: GroupOrder) -> dict:
    restaurant = session.get(Restaurant, group.restaurant_id)
    rows, _ = _review_lines(session, group)
    distance = haversine_km(host.lat, host.lng, restaurant.lat, restaurant.lng)
    eta = cart_eta_minutes([d.prep_minutes for _, d, _ in rows], distance) if rows else None
    p = group.preview or {}
    return {
        "group_id": group.id, "confirmation_id": p.get("confirmation_id"), "expires_at": p.get("expires_at"),
        "restaurant": _restaurant_ref(restaurant), "lines": _merged_lines(rows), "total": p.get("total", 0),
        "eta_minutes": eta, "address": address_text(host), "warnings": p.get("warnings", []),
        "payment_note": "Pay on delivery.",
        "summary": f"{sum(q for _, _, q in rows)} item(s) from {clean_name(restaurant.name)} "
                   f"for Rs {p.get('total', 0)}, arriving in about {eta} minutes.",
    }


def reopen(session: Session, host: User, group_id: str, clock: Clock | None = None) -> dict:
    group, _ = _load(session, host, group_id)
    _require_host(group, host)
    if group.status != "LOCKED":
        raise _closed(group, _now(clock))
    group.status, group.preview = "OPEN", None
    session.commit()
    return group_view(session, host, group, clock)


def cancel(session: Session, host: User, group_id: str, clock: Clock | None = None) -> dict:
    group, _ = _load(session, host, group_id)
    _require_host(group, host)
    if group.status not in ("OPEN", "LOCKED"):
        raise _closed(group, _now(clock))
    group.status, group.preview = "CANCELLED", None
    session.commit()
    return group_view(session, host, group, clock)


def place(session: Session, host: User, group_id: str, confirmation_id: str | None,
          acknowledge_warnings: list[str] | None = None, clock: Clock | None = None) -> dict:
    now = _now(clock)
    group = session.scalar(select(GroupOrder).where(GroupOrder.id == group_id).with_for_update()) \
        if isinstance(group_id, str) else None
    if group is None or _member_of(group, host) is None:
        raise _not_found()
    _require_host(group, host)
    if group.status == "ORDERED":
        raise RuleError("CONFIRMATION_ALREADY_USED", "This group order was already placed.",
                        {"order_id": group.order_id}, "Track the existing order.")
    p = group.preview
    if group.status != "LOCKED" or not p or not confirmation_id or confirmation_id != p["confirmation_id"]:
        raise RuleError("CONFIRMATION_NOT_FOUND", "No such confirmation.", {}, "Check out the group order again.")
    if now >= _utc(datetime.fromisoformat(p["expires_at"])):
        raise RuleError("CONFIRMATION_EXPIRED", "This confirmation has expired.", {}, "Check out the group order again.")
    restaurant = session.get(Restaurant, group.restaurant_id)
    if not restaurant.is_open:
        raise RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                        {"restaurant_id": restaurant.id}, "The group order cannot continue.")
    rows = _recheck_members(session, group, "group_place")
    missing = [w for w in p["warnings"] if w not in (acknowledge_warnings or [])]
    if missing:
        raise RuleError("WARNING_ACK_REQUIRED", "The review had warnings that must be acknowledged.",
                        {"missing": missing}, "Ask the host again, then pass every warning code.")

    lines = _merged_lines(rows)
    total = sum(l["line_total"] for l in lines)
    if total != p["total"]:
        raise RuleError("GROUP_CHANGED", "The group order changed after the review.", {}, "Check out again.")
    max_prep = max(d.prep_minutes for _, d, _ in rows)
    travel = travel_minutes(haversine_km(host.lat, host.lng, restaurant.lat, restaurant.lng))
    order = Order(
        id=new_id(), user_id=host.id, restaurant_id=restaurant.id, total=total,
        address_snapshot=address_text(host), placed_at=now, travel_minutes=travel,
        stage_seconds=stage_durations(get_settings().simulator_mode, max_prep, travel),
    )
    session.add(order)
    session.flush()
    session.add_all(OrderItem(order_id=order.id, dish_id=l["dish_id"], name_snapshot=l["name"],
                              price_snapshot=l["price"], quantity=l["quantity"], veg_type=l["veg_type"])
                    for l in lines)
    group.status, group.order_id, group.preview = "ORDERED", order.id, None
    session.commit()
    return {
        "order_id": order.id, "status": "PLACED", "eta_minutes": max_prep + travel, "total": total,
        "restaurant": _restaurant_ref(restaurant), "address": order.address_snapshot, "placed_at": now.isoformat(),
    }


def group_view(session: Session, user: User, group: GroupOrder, clock: Clock | None = None) -> dict:
    now = _now(clock)
    me = _member_of(group, user)
    if me is None:
        raise _not_found()
    restaurant = session.get(Restaurant, group.restaurant_id)
    rows, _ = _review_lines(session, group)
    users = {u.id: u for u in session.scalars(select(User).where(User.id.in_([m.user_id for m in group.members])))}
    members = []
    for m in group.members:
        items = [{"dish_id": d.id, "name": clean_name(d.name), "price": d.price, "quantity": q,
                  "veg_type": d.veg_type, "line_total": d.price * q}
                 for owner, d, q in sorted(rows, key=lambda r: r[1].id) if owner.id == m.id]
        members.append({"member_id": m.id, "name": _display_name(users[m.user_id]), "is_host": m.user_id == group.host_id,
                        "is_you": m.id == me.id, "items": items, "subtotal": sum(i["line_total"] for i in items)})
    is_host = group.host_id == user.id
    return {
        "id": group.id, "status": _shown_status(group, now), "restaurant": _restaurant_ref(restaurant),
        "host": {"name": _display_name(users[group.host_id])},
        "invite_code": group.invite_code, "share_url": share_url(group),
        "expires_at": _utc(group.expires_at).isoformat(), "members": members,
        "total": sum(m["subtotal"] for m in members), "your_member_id": me.id, "is_host": is_host,
        "order_id": group.order_id,
        "review": review_view(session, user, group) if is_host and group.status == "LOCKED" else None,
    }


def get_group(session: Session, user: User, group_id: str, clock: Clock | None = None) -> dict:
    group, _ = _load(session, user, group_id)
    return group_view(session, user, group, clock)


def group_menu_dishes(session: Session, user: User, group_id: str) -> dict:
    """The restaurant menu marked safe or unsafe for THIS member (not for the host)."""
    group, _ = _load(session, user, group_id)
    return get_menu(session, user, group.restaurant_id)
