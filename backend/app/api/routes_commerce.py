"""REST routes for browsing, cart and orders. Thin wrappers: all rules live in the services."""
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.errors import RuleError
from app.models import User
from app.rules.guardrails import DIETS
from app.services import cart, catalogue, confirmations, menu, orders, preferences

router = APIRouter(prefix="/api")


class CartItem(BaseModel):
    dish_id: str | None = None
    id: str | None = None  # alias for dish_id
    quantity: int | None = None
    qty: int | None = None  # alias for quantity

    def as_dict(self) -> dict:
        quantity = self.quantity if self.quantity is not None else self.qty
        return {"dish_id": self.dish_id or self.id, "quantity": 1 if quantity is None else quantity}


class AddToCartBody(CartItem):
    items: list[CartItem] | None = Field(None, max_length=20)
    mode: str = "add"
    replace_cart: bool = False
    avoid_allergens: list[str] = Field([], max_length=20)


class PreviewBody(BaseModel):
    max_total: int | None = None


class PlaceBody(BaseModel):
    confirmation_id: str | None = None
    acknowledge_warnings: list[Annotated[str, Field(max_length=30)]] = Field([], max_length=5)


@router.get("/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta_minutes: int | None = None,
    include_closed: bool = False,
    avoid_allergens: str | None = Query(None, max_length=400),
    limit: int | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_db),
) -> dict:
    avoid = [a for a in (avoid_allergens or "").split(",") if a.strip()]
    return catalogue.search_restaurants(
        session, user, city=city, cuisine=cuisine, query=query, veg_only=veg_only, max_price=max_price,
        min_rating=min_rating, min_spice=min_spice, max_spice=max_spice, max_eta_minutes=max_eta_minutes,
        include_closed=include_closed, avoid_allergens=avoid, limit=limit,
    )


@router.get("/allergens")
def allergens_for_diet(diet: str, session: Session = Depends(get_db)) -> dict:
    """Public, static-looking data: allergens found in dishes allowed for a diet. Writes still accept all 7."""
    if diet not in DIETS:
        raise RuleError("INVALID_DIET", f"Diet must be one of: {', '.join(DIETS)}.")
    return {"diet": diet, "allergens": catalogue.allergens_for_diet(session, diet)}


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return menu.get_menu(session, user, restaurant_id)


@router.get("/cart")
def view_cart(user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return cart.view_cart(session, user)


@router.post("/cart/items")
def add_to_cart(body: AddToCartBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    if body.items is not None:
        items = [item.as_dict() for item in body.items]
    elif body.dish_id or body.id:
        items = [body.as_dict()]
    else:
        raise RuleError("VALIDATION_ERROR", "Provide items, or dish_id and quantity.", {"field": "items"})
    return cart.add_to_cart(
        session, user, items, mode=body.mode, replace_cart=body.replace_cart, avoid_allergens=body.avoid_allergens
    )


@router.post("/orders/preview")
def preview_order(body: PreviewBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return confirmations.preview_order(session, user, body.max_total)


@router.post("/orders")
def place_order(body: PlaceBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return confirmations.place_order(session, user, body.confirmation_id, body.acknowledge_warnings)


@router.get("/orders")
def list_orders(user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return {"orders": orders.list_orders(session, user)}


# Registered before /orders/{order_id} so "active" is not read as an order id.
@router.get("/orders/active")
def active_orders(user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return orders.track_order(session, user)


@router.get("/orders/{order_id}")
def track_order(order_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return orders.track_order(session, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return orders.cancel_order(session, user, order_id)


@router.get("/preferences")
def get_preferences(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    """The user's usual dish (from their delivered orders), if it is still safe and orderable."""
    return {"suggestion": preferences.usual_suggestion(db, user)}
