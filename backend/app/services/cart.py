"""Cart: one cart per user, one restaurant per cart, all edits validated before anything is written."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import RuleError
from app.models import Cart, CartLine, Dish, GuardrailLog, Restaurant, User
from app.rules.eta import cart_eta_minutes, haversine_km, is_deliverable
from app.rules.guardrails import check_dish, normalize_allergens, violation_message, warnings
from app.rules.sanitizer import clean_name

MODES = ("add", "set_quantity")


def get_cart(session: Session, user: User) -> Cart:
    cart = session.scalar(select(Cart).where(Cart.user_id == user.id))
    if cart is None:
        cart = Cart(user_id=user.id, version=0)
        session.add(cart)
        session.commit()
    return cart


def _log_guardrail(session: Session, user: User, rule: str, dish_id: str) -> None:
    session.add(GuardrailLog(rule=rule, user_id=user.id, tool="add_to_cart", dish_id=dish_id))
    session.commit()  # kept even though the call is rejected


def _ref(restaurant: Restaurant) -> dict:
    return {"id": restaurant.id, "name": clean_name(restaurant.name), "cuisine": restaurant.cuisine}


def _check_item(session, user, dish, restaurant, current_rid, current_count, allergens, replace_cart):
    """Rules that depend on the dish and restaurant, in the documented order."""
    if not restaurant.is_open:
        raise RuleError("RESTAURANT_CLOSED", f"{clean_name(restaurant.name)} is closed.",
                        {"restaurant_id": restaurant.id}, "Pick a dish from an open restaurant.")
    distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    if not is_deliverable(distance):
        raise RuleError("NOT_DELIVERABLE", f"{clean_name(restaurant.name)} is too far to deliver to you.",
                        {"restaurant_id": restaurant.id, "distance_km": round(distance, 1)},
                        "Pick a closer restaurant.")
    if current_rid and current_rid != restaurant.id and not replace_cart:
        current = session.get(Restaurant, current_rid)
        raise RuleError(
            "CART_RESTAURANT_CONFLICT",
            "Your cart has items from another restaurant.",
            {"current_restaurant": _ref(current), "new_restaurant": _ref(restaurant), "item_count": current_count},
            "Ask the user whether to replace the cart; only then retry with replace_cart=true.",
        )
    violations = check_dish(user.diet, allergens, dish)
    if violations:
        v = violations[0]
        _log_guardrail(session, user, v.code, dish.id)
        raise RuleError(
            v.code, violation_message(v),
            {"dish_id": dish.id, "dish_name": clean_name(dish.name), "violation": v.detail},
            "Suggest a safe alternative; allergens and diet can only be changed on the profile page.",
        )


def _quantity_error(dish_id: str, quantity, max_q: int) -> RuleError:
    return RuleError("QUANTITY_INVALID", f"Quantity must be a whole number from 1 to {max_q}.",
                     {"dish_id": dish_id, "quantity": quantity})


def add_to_cart(session: Session, user: User, items: list[dict], *, mode: str = "add",
                replace_cart: bool = False, avoid_allergens: list[str] | None = None) -> dict:
    if mode not in MODES:
        raise RuleError("VALIDATION_ERROR", f"mode must be one of {MODES}.", {"field": "mode"})
    if not items:
        raise RuleError("VALIDATION_ERROR", "At least one item is required.", {"field": "items"})
    try:
        allergens = set(user.allergens) | set(normalize_allergens(avoid_allergens or []))
    except ValueError as e:
        raise RuleError("VALIDATION_ERROR", str(e), {"field": "avoid_allergens"}) from e

    max_q = get_settings().max_cart_line_quantity
    cart = get_cart(session, user)
    original = {line.dish_id: line.quantity for line in cart.lines}
    lines = {} if replace_cart else dict(original)
    rid = None if replace_cart else cart.restaurant_id

    for item in items:  # validate everything first; nothing is written until all pass
        dish_id, quantity = item.get("dish_id"), item.get("quantity")
        dish = session.get(Dish, dish_id) if isinstance(dish_id, str) else None
        if dish is None:
            raise RuleError("DISH_NOT_FOUND", "No such dish.", {"dish_id": dish_id}, "Search or get_menu for valid dish ids.")
        valid_int = isinstance(quantity, int) and not isinstance(quantity, bool)
        removing = mode == "set_quantity" and quantity == 0 and valid_int
        if removing:  # taking a dish out is always allowed
            lines.pop(dish.id, None)
            if not lines:
                rid = None
            continue
        restaurant = session.get(Restaurant, dish.restaurant_id)
        _check_item(session, user, dish, restaurant, rid, sum(lines.values()), allergens, replace_cart)
        if not valid_int or quantity < 1 or quantity > max_q:
            raise _quantity_error(dish.id, quantity, max_q)
        new_q = quantity if mode == "set_quantity" else lines.get(dish.id, 0) + quantity
        if new_q > max_q:
            raise _quantity_error(dish.id, new_q, max_q)
        lines[dish.id] = new_q
        rid = restaurant.id

    if lines != original or (rid or None) != cart.restaurant_id:
        cart.lines.clear()
        session.flush()
        cart.lines.extend(CartLine(cart_id=cart.id, dish_id=d, quantity=q) for d, q in lines.items())
        cart.restaurant_id = rid if lines else None
        cart.version += 1
        session.commit()
    return view_cart(session, user)


def view_cart(session: Session, user: User) -> dict:
    cart = get_cart(session, user)
    dishes = {d.id: d for d in session.scalars(select(Dish).where(Dish.id.in_([l.dish_id for l in cart.lines])))}
    restaurant = session.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    lines = [
        {"dish_id": l.dish_id, "name": clean_name(dishes[l.dish_id].name), "price": dishes[l.dish_id].price,
         "quantity": l.quantity, "line_total": dishes[l.dish_id].price * l.quantity,
         "veg_type": dishes[l.dish_id].veg_type}
        for l in sorted(cart.lines, key=lambda l: l.dish_id)
    ]
    total = sum(l["line_total"] for l in lines)
    eta = None
    if restaurant:
        distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
        eta = cart_eta_minutes([dishes[l["dish_id"]].prep_minutes for l in lines], distance)
    return {
        "restaurant": _ref(restaurant) if restaurant else None,
        "lines": lines,
        "total": total,
        "budget": user.default_budget,
        "warnings_preview": warnings(total, user.default_budget) if lines else [],
        "eta_minutes": eta,
        "version": cart.version,
        "item_count": sum(l["quantity"] for l in lines),
    }


def clear_cart(session: Session, user: User) -> None:
    """Empty the cart (used after an order is placed or the user replaces the cart)."""
    cart = get_cart(session, user)
    if cart.lines:
        cart.lines.clear()
        cart.restaurant_id = None
        cart.version += 1
        session.commit()
