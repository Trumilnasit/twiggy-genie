"""Preview and place: a confirmation id proves a preview happened, and place_order re-checks everything."""
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.clock import Clock, get_clock
from app.config import get_settings
from app.errors import RuleError
from app.services.profile import address_text
from app.models import Confirmation, Dish, GuardrailLog, Order, OrderItem, Restaurant, User, new_id
from app.rules.eta import cart_eta_minutes, haversine_km, travel_minutes
from app.rules.guardrails import check_dish, over_budget_difference, violation_message, warnings
from app.rules.lifecycle import stage_durations
from app.rules.sanitizer import clean_name
from app.services.cart import clear_cart, get_cart

PAYMENT_NOTE = "Pay on delivery."


def _aware(value: datetime) -> datetime:
    # SQLite drops tzinfo; values are always stored as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _not_found() -> RuleError:
    # Same error for unknown ids and other users' ids, so ids cannot be probed.
    return RuleError("CONFIRMATION_NOT_FOUND", "No such confirmation.", {}, "Call preview_order to get a confirmation id.")


def _closed(restaurant: Restaurant) -> RuleError:
    return RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                     {"restaurant_id": restaurant.id}, "Pick a dish from an open restaurant.")


def _recheck_dishes(session: Session, user: User, tool: str, dishes: list[Dish]) -> None:
    """The profile can change after a preview, so every line is checked against the current diet and allergens."""
    for dish in dishes:
        violations = check_dish(user.diet, user.allergens, dish)
        if violations:
            v = violations[0]
            session.add(GuardrailLog(rule=v.code, user_id=user.id, tool=tool, dish_id=dish.id))
            session.commit()  # kept even though the call is rejected
            raise RuleError(v.code, f"{clean_name(dish.name)}: {violation_message(v)}",
                            {"dish_id": dish.id, "dish_name": clean_name(dish.name), "violation": v.detail},
                            "Change the cart; allergens and diet can only be changed on the profile page.")


def preview_order(session: Session, user: User, max_total: int | None = None, clock: Clock | None = None) -> dict:
    now = (clock or get_clock()).now()
    cart = get_cart(session, user)
    if not cart.lines:
        raise RuleError("CART_EMPTY", "Your cart is empty.", {}, "Add dishes before previewing.")
    restaurant = session.get(Restaurant, cart.restaurant_id)
    if not restaurant.is_open:
        raise _closed(restaurant)
    cart_lines = sorted(cart.lines, key=lambda l: l.dish_id)
    dishes = {d.id: d for d in session.scalars(select(Dish).where(Dish.id.in_([l.dish_id for l in cart_lines])))}
    _recheck_dishes(session, user, "preview_order", [dishes[l.dish_id] for l in cart_lines])

    lines = [{"dish_id": l.dish_id, "name": clean_name(dishes[l.dish_id].name),
              "price": dishes[l.dish_id].price, "quantity": l.quantity,
              "line_total": dishes[l.dish_id].price * l.quantity, "veg_type": dishes[l.dish_id].veg_type} for l in cart_lines]
    total = sum(l["price"] * l["quantity"] for l in lines)
    distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    eta = cart_eta_minutes([d.prep_minutes for d in dishes.values()], distance)
    codes = warnings(total, user.default_budget, max_total)
    over_by = over_budget_difference(total, user.default_budget, max_total) if "OVER_BUDGET" in codes else 0
    address = address_text(user)

    # One live id per user: a new preview invalidates the previous unused one.
    for old in session.scalars(select(Confirmation).where(
            Confirmation.user_id == user.id, Confirmation.used_at.is_(None), Confirmation.superseded_at.is_(None))):
        old.superseded_at = now
    expires_at = now + timedelta(seconds=get_settings().confirmation_ttl_seconds)
    confirmation = Confirmation(
        id="conf_" + secrets.token_urlsafe(24), user_id=user.id, lines=lines, cart_version=cart.version,
        total=total, warnings=codes, address_snapshot=address, expires_at=expires_at,
    )
    session.add(confirmation)
    session.commit()

    count = sum(l["quantity"] for l in lines)
    return {
        "confirmation_id": confirmation.id,
        "expires_at": expires_at.isoformat(),
        "restaurant": {"id": restaurant.id, "name": clean_name(restaurant.name)},
        "lines": lines,
        "total": total,
        "eta_minutes": eta,
        "address": address,
        "warnings": codes,
        "over_budget_by": over_by,
        "payment_note": PAYMENT_NOTE,
        "summary": f"{count} item(s) from {clean_name(restaurant.name)} for Rs {total}, arriving in about {eta} minutes.",
        "profile_applied": {"diet": user.diet, "allergens": list(user.allergens),
                            "budget": user.default_budget, "address": address},
    }


def place_order(session: Session, user: User, confirmation_id: str | None,
                acknowledge_warnings: list[str] | None = None, clock: Clock | None = None) -> dict:
    now = (clock or get_clock()).now()
    if not confirmation_id or not isinstance(confirmation_id, str):
        raise _not_found()
    # Row lock: a concurrent double submit waits here, then sees used_at set and is rejected.
    conf = session.scalar(select(Confirmation).where(Confirmation.id == confirmation_id).with_for_update())
    if conf is None or conf.user_id != user.id:
        raise _not_found()
    if conf.used_at is not None:
        raise RuleError("CONFIRMATION_ALREADY_USED", "This confirmation was already used.",
                        {"order_id": conf.order_id}, "Use track_order with the existing order id.")
    if conf.superseded_at is not None:
        raise RuleError("CONFIRMATION_SUPERSEDED", "A newer preview replaced this confirmation.", {},
                        "Call preview_order again.")
    if now >= _aware(conf.expires_at):
        raise RuleError("CONFIRMATION_EXPIRED", "This confirmation has expired.", {}, "Call preview_order again.")
    cart = get_cart(session, user)
    if cart.version != conf.cart_version:
        raise RuleError("CART_CHANGED", "Your cart changed after the preview.", {}, "Call preview_order again.")
    restaurant = session.get(Restaurant, cart.restaurant_id)
    if not restaurant.is_open:
        raise _closed(restaurant)
    dishes = {d.id: d for d in session.scalars(select(Dish).where(Dish.id.in_([l["dish_id"] for l in conf.lines])))}
    _recheck_dishes(session, user, "place_order", [dishes[l["dish_id"]] for l in conf.lines])
    missing = [w for w in conf.warnings if w not in (acknowledge_warnings or [])]
    if missing:
        raise RuleError("WARNING_ACK_REQUIRED", "The preview had warnings that must be acknowledged.",
                        {"missing": missing}, "Ask the user again, then pass every warning code in acknowledge_warnings.")

    distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    max_prep = max(d.prep_minutes for d in dishes.values())
    travel = travel_minutes(distance)
    order = Order(
        id=new_id(), user_id=user.id, restaurant_id=restaurant.id, total=conf.total,
        address_snapshot=conf.address_snapshot, placed_at=now, travel_minutes=travel,
        stage_seconds=stage_durations(get_settings().simulator_mode, max_prep, travel),
    )
    session.add(order)
    session.flush()
    session.add_all(OrderItem(order_id=order.id, dish_id=l["dish_id"], name_snapshot=l["name"],
                              price_snapshot=l["price"], quantity=l["quantity"],
                              veg_type=l.get("veg_type")) for l in conf.lines)
    conf.used_at, conf.order_id = now, order.id
    clear_cart(session, user)  # commits the whole transaction
    session.commit()
    return {
        "order_id": order.id, "status": "PLACED", "eta_minutes": max_prep + travel, "total": order.total,
        "restaurant": {"id": restaurant.id, "name": clean_name(restaurant.name)},
        "address": order.address_snapshot, "placed_at": now.isoformat(),
    }
