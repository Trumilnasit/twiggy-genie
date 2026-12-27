"""Full menu of one restaurant. Every dish is returned and marked safe or unsafe for the user's profile."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import RuleError
from app.services.profile import address_text
from app.models import Dish, Restaurant, User
from app.rules.serving import serving_temp
from app.rules.eta import dish_eta_minutes, haversine_km, is_deliverable
from app.rules.guardrails import check_dish, violation_message
from app.rules.sanitizer import clean_name
from app.services.catalogue import known_for


def get_menu(session: Session, user: User, restaurant_id: str) -> dict:
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise RuleError("NOT_FOUND", f"Restaurant {restaurant_id!r} was not found.")
    distance = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)

    dishes = []
    for dish in session.scalars(select(Dish).where(Dish.restaurant_id == restaurant.id).order_by(Dish.id)):
        violations = check_dish(user.diet, user.allergens or [], dish)
        dishes.append({
            "id": dish.id,
            "name": clean_name(dish.name),
            "price": dish.price,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": list(dish.allergens),
            "serving": serving_temp(dish.name, restaurant.cuisine),
            "prep_minutes": dish.prep_minutes,
            "eta_minutes": dish_eta_minutes(dish.prep_minutes, distance),
            "rating": dish.rating,
            "safe": not violations,
            "reasons": [violation_message(v) for v in violations],
        })

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": clean_name(restaurant.name),
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "distance_km": round(distance, 1),
            "deliverable": is_deliverable(distance),
            "description": known_for(session, restaurant),
        },
        "dishes": dishes,
        "profile_applied": {
            "diet": user.diet,
            "allergens": sorted(user.allergens or []),
            "budget": user.default_budget,
            "address": address_text(user),
        },
    }
