"""Distance, travel time and ETA. Pure functions; constants come from settings but can be overridden per call."""
import math

from app.config import get_settings

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def travel_minutes(
    distance_km: float,
    *,
    road_factor: float | None = None,
    speed_kmph: float | None = None,
    handoff_minutes: float | None = None,
) -> int:
    """Straight-line distance is scaled by road_factor, driven at speed_kmph, plus a fixed handoff; rounded up."""
    s = get_settings()
    road_factor = s.road_factor if road_factor is None else road_factor
    speed_kmph = s.speed_kmph if speed_kmph is None else speed_kmph
    handoff_minutes = s.handoff_minutes if handoff_minutes is None else handoff_minutes
    return math.ceil(distance_km * road_factor / speed_kmph * 60 + handoff_minutes)


def dish_eta_minutes(prep_minutes: int, distance_km: float, **constants) -> int:
    return prep_minutes + travel_minutes(distance_km, **constants)


def cart_eta_minutes(prep_minutes_list: list[int], distance_km: float, **constants) -> int:
    """Lines are prepared in parallel, so the slowest dish decides."""
    return max(prep_minutes_list) + travel_minutes(distance_km, **constants)


def is_deliverable(distance_km: float, *, radius_km: float | None = None) -> bool:
    radius_km = get_settings().delivery_radius_km if radius_km is None else radius_km
    return distance_km <= radius_km
