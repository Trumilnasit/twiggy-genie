"""Load the dataset (restaurants, dishes, neighbourhoods) into the database once."""
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Dish, InjectionFlag, Neighbourhood, Restaurant, create_tables
from app.rules.sanitizer import scan_injection

RESTAURANT_FIELDS = ("id", "name", "city", "cuisine", "description", "lat", "lng", "rating", "is_open", "price_band")
DISH_FIELDS = ("id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
               "allergens", "price", "prep_minutes", "rating")
NEIGHBOURHOOD_FIELDS = ("city", "name", "lat", "lng", "is_central")


class SeedError(Exception):
    """The seed data is incomplete or unreadable. Nothing has been written."""


def _read(data_dir: Path, filename: str, required: tuple[str, ...]) -> list[dict]:
    path = data_dir / filename
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SeedError(f"Cannot read {path}: {exc}") from exc
    for record in records:
        for field in required:
            if field not in record:
                label = record.get("id") or record.get("name") or "?"
                raise SeedError(f"{filename}: record {label} is missing field '{field}'")
    return records


def _counts(session: Session) -> dict:
    return {
        "restaurants": session.scalar(select(func.count()).select_from(Restaurant)),
        "dishes": session.scalar(select(func.count()).select_from(Dish)),
        "neighbourhoods": session.scalar(select(func.count()).select_from(Neighbourhood)),
        "flagged_restaurants": session.scalar(select(func.count(func.distinct(InjectionFlag.restaurant_id)))),
    }


def load_seed(session: Session, data_dir: Path | None = None) -> dict:
    """Seed an empty database in one transaction. Does nothing if restaurants already exist."""
    create_tables(session.get_bind())
    if session.scalar(select(func.count()).select_from(Restaurant)):
        return _counts(session)

    data_dir = Path(data_dir or get_settings().data_dir)
    # Validate everything before the first write.
    restaurants = _read(data_dir, "restaurants.json", RESTAURANT_FIELDS)
    dishes = _read(data_dir, "dishes.json", DISH_FIELDS)
    neighbourhoods = _read(data_dir, "neighbourhoods.json", NEIGHBOURHOOD_FIELDS)

    try:
        for r in restaurants:
            fields = {k: r[k] for k in RESTAURANT_FIELDS if k != "description"}
            session.add(Restaurant(**fields, raw_description=r["description"]))
            for pattern in scan_injection(r["description"]):
                session.add(InjectionFlag(restaurant_id=r["id"], pattern=pattern))
        session.flush()  # no ORM relationships, so insert restaurants before dishes (Postgres enforces the FK)
        session.add_all(Dish(**{k: d[k] for k in DISH_FIELDS}) for d in dishes)
        session.add_all(Neighbourhood(**{k: n[k] for k in NEIGHBOURHOOD_FIELDS}) for n in neighbourhoods)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return _counts(session)
