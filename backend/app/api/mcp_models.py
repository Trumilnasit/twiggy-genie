"""Typed inputs and outputs of the eight MCP tools. The SDK publishes these as the tool schemas."""
from typing import Annotated, Literal
from pydantic import BaseModel, Field


class ProfileApplied(BaseModel):
    diet: str
    allergens: list[str]
    budget: int | None
    address: str


class Ref(BaseModel):
    id: str
    name: str
    cuisine: str | None = None  # restaurant names can mislead, so the cuisine travels with them


# --- inputs ---
Text = Annotated[str, Field(max_length=200)]
TextList = Annotated[list[Text], Field(max_length=20)]


class CartItem(BaseModel):
    dish_id: Text | None = Field(None, description="Dish id, e.g. D0001.")
    quantity: int | None = Field(None, description="Whole number from 1 to 20. Defaults to 1 in add mode.")
    id: Text | None = Field(None, description="Alias of dish_id.")
    qty: int | None = Field(None, description="Alias of quantity.")


# --- search_restaurants / get_menu ---
class Dish(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    eta_minutes: int
    rating: float
    serving: str | None = None  # 'hot', 'cold' or 'any': a hint for matching the weather


class SearchRestaurant(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    distance_km: float
    description: str
    dishes: list[Dish]


class SearchResult(BaseModel):
    restaurants: list[SearchRestaurant]
    hidden_unsafe_count: int
    hidden_reasons: dict[str, int] = {}  # optional: why dishes were hidden, e.g. {"allergen:egg": 3}
    profile_applied: ProfileApplied


class MenuRestaurant(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    distance_km: float
    deliverable: bool
    description: str


class MenuDish(Dish):
    prep_minutes: int
    safe: bool
    reasons: list[str]


class MenuResult(BaseModel):
    restaurant: MenuRestaurant
    dishes: list[MenuDish]
    profile_applied: ProfileApplied


# --- cart ---
class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int


class Cart(BaseModel):
    restaurant: Ref | None
    lines: list[CartLine]
    total: int
    budget: int | None
    warnings_preview: list[str]
    eta_minutes: int | None
    version: int
    item_count: int


class CartResult(BaseModel):
    cart: Cart


# --- preview / place ---
class PreviewLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int


class Preview(BaseModel):
    confirmation_id: str
    expires_at: str
    restaurant: Ref
    lines: list[PreviewLine]
    total: int
    eta_minutes: int
    address: str
    warnings: list[str]
    over_budget_by: int
    payment_note: str
    summary: str
    profile_applied: ProfileApplied


class PreviewResult(BaseModel):
    preview: Preview


class PlacedOrder(BaseModel):
    order_id: str
    status: str
    eta_minutes: int
    total: int
    restaurant: Ref
    address: str
    placed_at: str


class PlaceResult(BaseModel):
    order: PlacedOrder


# --- track / cancel ---
class HistoryEntry(BaseModel):
    status: str
    at: str


class OrderItem(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int


class OrderStatus(BaseModel):
    order_id: str
    status: str
    history: list[HistoryEntry]
    remaining_eta_minutes: int | None
    total: int
    restaurant: Ref
    address: str
    placed_at: str
    items: list[OrderItem]


class TrackResult(BaseModel):
    order_status: OrderStatus | None = Field(None, description="Set when an order_id was given.")
    active_orders: list[OrderStatus] | None = Field(None, description="Set when no order_id was given.")


class CancelResult(BaseModel):
    order_status: OrderStatus


AddMode = Literal["add", "set_quantity"]
CartItemList = Annotated[list[CartItem], Field(max_length=20)]
