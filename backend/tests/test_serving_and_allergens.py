from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.deps import register_error_handlers
from app.api.routes_commerce import router
from app.db import get_session
from app.rules.serving import drop_wrong_temp, serving_temp, wanted_temp
from app.services.catalogue import allergens_for_diet, search_restaurants
from tests.conftest import make_user
def test_serving_temp_by_name():
    assert serving_temp("Rasmalai (Regular)") == "cold"
    assert serving_temp("Cold Coffee") == "cold"
    assert serving_temp("Filter Coffee") == "hot"
    assert serving_temp("Gulab Jamun") == "hot"
    assert serving_temp("Paneer Tikka Masala") == "hot"
    assert serving_temp("Fruit Bowl") == "any"
def test_wanted_temp_from_message():
    assert wanted_temp("Something warm for lunch") == "hot"
    assert wanted_temp("Suggest something warm for this cold weather") == "hot"
    assert wanted_temp("kuchh thanda chahiye") == "cold"
    assert wanted_temp("order paneer") is None
def _names(data):
    return [d["name"].lower() for r in data["restaurants"] for d in r["dishes"]]
def test_warm_request_never_lists_cold_desserts(session):
    user = make_user(session, diet="veg")
    data = search_restaurants(session, user, limit=20, dishes_per_restaurant=10)
    assert any("rasmalai" in n or "kulfi" in n for n in _names(data))
    drop_wrong_temp(data, wanted_temp("suggest something warm"))
    assert not any("rasmalai" in n or "kulfi" in n for n in _names(data))
def test_cold_request_never_lists_soups_or_curries(session):
    user = make_user(session, diet="veg")
    data = search_restaurants(session, user, limit=20, dishes_per_restaurant=10)
    drop_wrong_temp(data, wanted_temp("kuchh thanda"))
    assert not any("soup" in n or "curry" in n for n in _names(data))
def test_allergens_for_diet_comes_from_dishes(session):
    veg, nonveg = allergens_for_diet(session, "veg"), allergens_for_diet(session, "nonveg")
    assert "shellfish" not in veg and "shellfish" in nonveg
    assert set(veg) <= set(allergens_for_diet(session, "eggetarian")) <= set(nonveg)
def test_allergens_endpoint(session):
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_session] = lambda: session
    client = TestClient(app)
    assert "shellfish" not in client.get("/api/allergens", params={"diet": "jain"}).json()["allergens"]
    assert client.get("/api/allergens", params={"diet": "x"}).status_code == 409
