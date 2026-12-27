"""Fields the web app relies on: veg_type on lines, order history summary, token creation date."""
from sqlalchemy import create_engine, text
from app.db import ensure_schema
from app.services import auth, cart as cart_service, confirmations, orders
from tests.conftest import make_user


def _place(session, deliverable_dishes):
    user = make_user(session, "nonveg")
    dish = next(d for ds in deliverable_dishes.values() for d in ds)
    cart = cart_service.add_to_cart(session, user, [{"dish_id": dish.id, "quantity": 2}])
    conf = confirmations.preview_order(session, user)
    order = confirmations.place_order(session, user, conf["confirmation_id"], conf["warnings"])
    return user, dish, cart, conf, order


def test_veg_type_flows_from_cart_to_order(session, deliverable_dishes):
    user, dish, cart, conf, order = _place(session, deliverable_dishes)
    assert cart["lines"][0]["veg_type"] == dish.veg_type
    assert conf["lines"][0]["veg_type"] == dish.veg_type
    assert conf["lines"][0]["line_total"] == dish.price * 2
    tracked = orders.track_order(session, user, order["order_id"])
    assert tracked["items"][0]["veg_type"] == dish.veg_type


def tracked_items(session, user, order):
    return orders.track_order(session, user, order["order_id"])["items"]


def test_order_list_has_restaurant_and_item_summary(session, deliverable_dishes):
    user, dish, _, _, order = _place(session, deliverable_dishes)
    entry = orders.list_orders(session, user)[0]
    assert entry["restaurant"] == {"id": dish.restaurant_id, "name": entry["restaurant_name"]}
    assert entry["items"] == tracked_items(session, user, order)
    assert (entry["items"][0]["name"], entry["items"][0]["quantity"]) == (dish.name, 2)


def test_personal_tokens_have_creation_date(session):
    user = make_user(session)
    auth.issue_token(session, user, "personal")
    session.commit()
    assert auth.list_personal_tokens(session, user)[0]["created_at"] is not None


def test_ensure_schema_adds_new_columns_to_existing_tables():
    old = create_engine("sqlite://")
    with old.begin() as c:
        c.execute(text("CREATE TABLE order_items (order_id VARCHAR(36), dish_id VARCHAR(16))"))
        c.execute(text("CREATE TABLE tokens (id VARCHAR(36))"))
    ensure_schema(old)
    ensure_schema(old)
    with old.connect() as c:
        c.execute(text("SELECT veg_type FROM order_items"))
        c.execute(text("SELECT created_at FROM tokens"))
