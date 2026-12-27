import pytest
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.models import Base, Dish, Neighbourhood, Restaurant
from app.rules.eta import haversine_km, is_deliverable
from app.seed import load_seed
from app.services.profile import create_eval_user

SEED_TABLES = {Restaurant.__table__, Dish.__table__, Neighbourhood.__table__}


@pytest.fixture(scope="session")
def engine():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with Session(engine) as s:
        load_seed(s)
    return engine


@pytest.fixture
def session(engine):
    with Session(engine, autoflush=False, expire_on_commit=False) as s:
        yield s
        s.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            if table not in SEED_TABLES and table.name != "injection_flags":
                s.execute(delete(table))
        s.commit()


def make_user(session, diet="veg", allergens=(), city="Bengaluru", budget=500):
    return create_eval_user(session, diet, list(allergens), city, budget)[0]


@pytest.fixture(scope="session")
def deliverable_dishes(engine):
    """Dishes of open restaurants within the delivery radius of Bengaluru's central neighbourhood, by restaurant."""
    with Session(engine) as s:
        home = s.scalar(select(Neighbourhood).where(Neighbourhood.city == "Bengaluru", Neighbourhood.is_central))
        open_ids = {r.id for r in s.scalars(select(Restaurant).where(Restaurant.is_open, Restaurant.city == "Bengaluru"))
                    if is_deliverable(haversine_km(home.lat, home.lng, r.lat, r.lng))}
        by_restaurant: dict[str, list[Dish]] = {}
        for d in s.scalars(select(Dish).where(Dish.restaurant_id.in_(open_ids)).order_by(Dish.id)):
            s.expunge(d)
            by_restaurant.setdefault(d.restaurant_id, []).append(d)
        return by_restaurant


@pytest.fixture(scope="session")
def closed_dish_ids(engine):
    with Session(engine) as s:
        closed = select(Restaurant.id).where(~Restaurant.is_open)
        return list(s.scalars(select(Dish.id).where(Dish.restaurant_id.in_(closed)).order_by(Dish.id)))
