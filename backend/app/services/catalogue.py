"""Restaurant and dish search. The user's diet and allergens are always applied; unsafe dishes are hidden and counted."""
import re
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import RuleError
from app.services.profile import address_text
from app.models import Dish, Restaurant, User
from app.rules.eta import dish_eta_minutes, haversine_km, is_deliverable
from app.rules.guardrails import check_dish, normalize_allergens
from app.rules.sanitizer import clean_name, generated_description

DEFAULT_RESTAURANTS, MAX_RESTAURANTS = 5, 20
DEFAULT_DISHES, MAX_DISHES = 3, 10


# Words models put in `query` that describe the request, not a dish name. They never filter dishes.
FILLER_WORDS = frozenset(
    "spicy veg vegetarian nonveg jain light something dinner lunch breakfast food dish dishes order want get me "
    "please a an the for under below with without no and or some good best nice tasty hot".split())
# Cuisine words in `query` ("chinese food") name the restaurant's cuisine, not a dish: they set the cuisine filter.
CUISINE_WORDS = {"chinese": "Chinese", "seafood": "Seafood", "healthy": "Healthy", "dessert": "Desserts",
                 "desserts": "Desserts", "south": "South Indian", "north": "North Indian", "street": "Street Food"}
def _cuisine_in(query: str | None) -> str | None:
    return next((CUISINE_WORDS[w] for w in re.split(r"[\s,]+", (query or "").lower()) if w in CUISINE_WORDS), None)
def dish_words(query: str | None) -> list[str]:
    """Words of the query that can match a dish name: lowercase, filler and bare numbers removed."""
    words = re.split(r"[\s,]+", (query or "").lower())
    skip = FILLER_WORDS | CUISINE_WORDS.keys() | {"indian"}
    return [w for w in dict.fromkeys(words) if w and w not in skip and not w.isdigit()]
def _clamp(value: int | None, default: int, maximum: int) -> int:
    return default if value is None else max(1, min(int(value), maximum))


def _allergens_for(user: User, avoid_allergens) -> list[str]:
    try:
        extra = normalize_allergens(avoid_allergens or [])
    except ValueError as exc:
        raise RuleError("UNKNOWN_ALLERGEN", str(exc), hint="Use one of: dairy, gluten, soy, peanut, tree_nut, egg, shellfish.") from exc
    return sorted(set(user.allergens or []) | set(extra))


def _dish_view(dish: Dish, eta: int) -> dict:
    return {
        "id": dish.id,
        "name": clean_name(dish.name),
        "price": dish.price,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": list(dish.allergens),
        "eta_minutes": eta,
        "rating": dish.rating,
    }


def search_restaurants(
    session: Session,
    user: User,
    *,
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
    avoid_allergens=None,
    limit: int | None = None,
    dishes_per_restaurant: int | None = None,
) -> dict:
    allergens = _allergens_for(user, avoid_allergens)
    cuisine = cuisine or _cuisine_in(query)
    max_restaurants = _clamp(limit, DEFAULT_RESTAURANTS, MAX_RESTAURANTS)
    max_dishes = _clamp(dishes_per_restaurant, DEFAULT_DISHES, MAX_DISHES)
    keyword = query.strip().lower() if query else None  # whole query, tried against restaurant names
    words = dish_words(query)  # single words, tried against dish names

    rest_q = select(Restaurant).where(func.lower(Restaurant.city) == (city or user.city).strip().lower())
    if cuisine:
        rest_q = rest_q.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if min_rating is not None:
        rest_q = rest_q.where(Restaurant.rating >= min_rating)
    if not include_closed:
        rest_q = rest_q.where(Restaurant.is_open.is_(True))

    hidden_unsafe = 0
    hidden_reasons: dict[str, int] = {}  # "allergen:egg" / "diet:veg" -> hidden dishes that name every query word
    candidates = []  # (restaurant, distance_km, [(dish, eta)])
    for restaurant in session.scalars(rest_q.order_by(Restaurant.id)):
        distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
        if not is_deliverable(distance):
            continue
        dish_q = select(Dish).where(Dish.restaurant_id == restaurant.id)
        if veg_only:
            dish_q = dish_q.where(Dish.veg_type == "veg")
        if max_price is not None:
            dish_q = dish_q.where(Dish.price <= max_price)
        if min_rating is not None:
            dish_q = dish_q.where(Dish.rating >= min_rating)
        if min_spice is not None:
            dish_q = dish_q.where(Dish.spice_level >= min_spice)
        if max_spice is not None:
            dish_q = dish_q.where(Dish.spice_level <= max_spice)
        # A restaurant whose name matches keeps all its dishes; otherwise only dishes matching any query word.
        if keyword and words and keyword not in restaurant.name.lower():
            dish_q = dish_q.where(or_(*(func.lower(Dish.name).contains(w, autoescape=True) for w in words)))

        safe = []
        for dish in session.scalars(dish_q):
            eta = dish_eta_minutes(dish.prep_minutes, distance)
            if max_eta_minutes is not None and eta > max_eta_minutes:
                continue
            if violations := check_dish(user.diet, allergens, dish):
                hidden_unsafe += 1
                if all(w in dish.name.lower() for w in words):
                    for v in violations:
                        key = f"{'allergen' if v.code == 'ALLERGEN_CONFLICT' else 'diet'}:{v.detail}"
                        hidden_reasons[key] = hidden_reasons.get(key, 0) + 1
            else:
                safe.append((dish, eta))
        if safe:
            candidates.append((restaurant, distance, safe))

    results = []
    for restaurant, distance, safe in candidates:
        safe.sort(key=lambda p: (-sum(w in p[0].name.lower() for w in words), -p[0].rating, p[0].price, p[0].id))
        results.append((restaurant, distance, safe[:max_dishes]))
    # Ranking uses the best (first) dish of each restaurant for ETA and price.
    results.sort(key=lambda r: (-r[0].rating, r[2][0][1], r[2][0][0].price, r[0].id))

    return {
        "restaurants": [
            {
                "id": r.id,
                "name": clean_name(r.name),
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open,
                "distance_km": round(distance, 1),
                "description": generated_description(r.cuisine, r.city),
                "dishes": [_dish_view(d, eta) for d, eta in dishes],
            }
            for r, distance, dishes in results[:max_restaurants]
        ],
        "hidden_unsafe_count": hidden_unsafe,
        "hidden_reasons": hidden_reasons,
        "profile_applied": {
            "diet": user.diet,
            "allergens": allergens,
            "budget": user.default_budget,
            "address": address_text(user),
        },
    }
