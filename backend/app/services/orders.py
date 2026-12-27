"""Orders: track, list and cancel. Status is always derived from stored timestamps (rules.lifecycle)."""
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.clock import Clock, get_clock
from app.errors import RuleError
from app.models import Order, Restaurant, User
from app.rules import lifecycle
from app.rules.sanitizer import clean_name

TERMINAL = ("DELIVERED", "CANCELLED")


def _utc(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC so they compare with the clock."""
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


def _prepare(order: Order) -> Order:
    order.placed_at = _utc(order.placed_at)
    order.cancelled_at = _utc(order.cancelled_at)
    return order


def _restaurant(session: Session, order: Order) -> dict:
    restaurant = session.get(Restaurant, order.restaurant_id)
    return {"id": order.restaurant_id, "name": clean_name(restaurant.name) if restaurant else ""}


def _items(order: Order) -> list[dict]:
    return [
        {"dish_id": i.dish_id, "name": i.name_snapshot, "price": i.price_snapshot, "quantity": i.quantity,
         "veg_type": i.veg_type}
        for i in order.items
    ]


def order_status_view(order: Order, now: datetime, restaurant: dict | None = None) -> dict:
    _prepare(order)
    return {
        "order_id": order.id,
        "status": lifecycle.derive_status(order, now),
        "history": [{"status": s, "at": at.isoformat()} for s, at in lifecycle.history(order, now)],
        "remaining_eta_minutes": lifecycle.remaining_eta_minutes(order, now),
        "total": order.total,
        "restaurant": restaurant or {"id": order.restaurant_id, "name": ""},
        "address": order.address_snapshot,
        "placed_at": order.placed_at.isoformat(),
        "items": _items(order),
    }


def _user_orders(session: Session, user: User) -> list[Order]:
    orders = session.scalars(select(Order).where(Order.user_id == user.id)).all()
    return sorted(orders, key=lambda o: _utc(o.placed_at), reverse=True)


def _get_own_order(session: Session, user: User, order_id: str) -> Order:
    """Missing and foreign ids give the same error so ids of other users cannot be probed."""
    order = session.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise RuleError("NOT_FOUND", "Order not found.")
    return order


def track_order(session: Session, user: User, order_id: str | None = None, clock: Clock | None = None) -> dict:
    now = (clock or get_clock()).now()
    if order_id is not None:
        order = _get_own_order(session, user, order_id)
        return order_status_view(order, now, _restaurant(session, order))
    active = [
        order_status_view(o, now, _restaurant(session, o))
        for o in _user_orders(session, user)
        if lifecycle.derive_status(_prepare(o), now) not in TERMINAL
    ]
    return {"active_orders": active}


def list_orders(session: Session, user: User, clock: Clock | None = None) -> list[dict]:
    now = (clock or get_clock()).now()
    result = []
    for o in _user_orders(session, user):
        restaurant = _restaurant(session, o)
        result.append({
            "order_id": o.id,
            "status": lifecycle.derive_status(_prepare(o), now),
            "total": o.total,
            "restaurant_name": restaurant["name"],
            "restaurant": restaurant,
            "items": _items(o),
            "placed_at": o.placed_at.isoformat(),
            "eta_remaining": lifecycle.remaining_eta_minutes(o, now),
        })
    return result
def cancel_order(session: Session, user: User, order_id: str, clock: Clock | None = None) -> dict:
    now = (clock or get_clock()).now()
    order = _prepare(_get_own_order(session, user, order_id))
    status = lifecycle.derive_status(order, now)
    if not lifecycle.can_cancel(status):
        raise RuleError("CANNOT_CANCEL", f"This order is {status} and can no longer be cancelled.",
                        {"status": status}, "Orders can be cancelled until they are out for delivery.")
    order.cancelled_from_status = lifecycle.status_at_cancel(order, now)
    order.cancelled_at = now
    session.commit()
    return order_status_view(order, now, _restaurant(session, order))
