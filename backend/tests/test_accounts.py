import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.deps import register_error_handlers
from app.api.routes_accounts import auth_limiter, router
from app.db import ensure_schema, get_session
from app.services import cart as cart_service
from app.services.confirmations import preview_order
from app.models import User

GOOD = {"name": "Asha Rao", "email": "asha@example.com", "password": "secret123", "confirm_password": "secret123"}


@pytest.fixture
def client(engine, session):
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_session] = lambda: session
    auth_limiter._hits.clear()
    return TestClient(app)


def signup(client, **changes):
    return client.post("/api/auth/signup", json={**GOOD, **changes})


def error_field(response, status, code):
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    return response.json()["error"]["details"]["field"]


def test_signup_success_starts_not_onboarded(client):
    r = signup(client)
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["name"] == "Asha Rao" and user["onboarded"] is False and user["address_line"] == ""
    me = client.get("/api/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()
    assert me["onboarded"] is False and me["is_eval"] is False


def test_mismatched_confirm_password(client):
    assert error_field(signup(client, confirm_password="secret124"), 422, "VALIDATION_ERROR") == "confirm_password"


@pytest.mark.parametrize("password", ["short1", "onlyletters", "12345678"])
def test_weak_password(client, password):
    assert error_field(signup(client, password=password, confirm_password=password), 422, "VALIDATION_ERROR") == "password"


def test_bad_name_and_email(client):
    assert error_field(signup(client, name="A"), 422, "VALIDATION_ERROR") == "name"
    assert error_field(signup(client, email="nope"), 422, "VALIDATION_ERROR") == "email"


def test_duplicate_email(client):
    assert signup(client).status_code == 200
    assert error_field(signup(client, email="ASHA@example.com"), 409, "EMAIL_TAKEN") == "email"


def test_onboarding_via_profile_and_address_in_preview(client, session, deliverable_dishes):
    token = signup(client).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    body = {"name": "Asha R", "city": "Bengaluru", "diet": "nonveg", "allergens": [], "address_line": "Flat 4B, MG Road",
            "onboarded": True}
    r = client.put("/api/profile", json=body, headers=headers)
    assert r.status_code == 200
    view = r.json()
    assert view["onboarded"] is True and view["name"] == "Asha R"
    assert view["address"] == f"Flat 4B, MG Road, {view['neighbourhood']}, Bengaluru"
    # onboarded never goes back to false
    assert client.put("/api/profile", json={"onboarded": False}, headers=headers).json()["onboarded"] is True
    assert error_field(client.put("/api/profile", json={"name": "A"}, headers=headers), 422, "VALIDATION_ERROR") == "name"
    assert error_field(client.put("/api/profile", json={"address_line": "x" * 201}, headers=headers), 422, "VALIDATION_ERROR") == "address_line"

    user = session.get(User, client.get("/api/me", headers=headers).json()["id"])
    dish = next(d for ds in deliverable_dishes.values() for d in ds if not d.allergens)
    cart_service.add_to_cart(session, user, [{"dish_id": dish.id, "quantity": 1}])
    assert preview_order(session, user)["address"].startswith("Flat 4B, MG Road, ")


def test_eval_users_are_onboarded(client):
    token = client.post("/api/eval/token", json={"diet": "veg", "city": "Bengaluru"}).json()["token"]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["onboarded"] is True and me["name"] == "Eval user" and me["address_line"] == ""


def test_ensure_schema_upgrades_old_users_table():
    old = create_engine("sqlite://")
    with old.begin() as c:
        c.execute(text("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255))"))
        c.execute(text("INSERT INTO users VALUES ('u1', 'a@b.co')"))
    ensure_schema(old)
    ensure_schema(old)  # idempotent
    with old.connect() as c:
        assert c.execute(text("SELECT name, address_line, onboarded FROM users")).one() == ("", "", 1)
