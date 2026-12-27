import pytest
from app.errors import RuleError
from app.services import cart as cart_service
from app.services.confirmations import place_order, preview_order
from tests.conftest import make_user
from tests.test_confirmation_flow import TTL, clock, order_count  # noqa: F401  (clock is a fixture)


@pytest.fixture
def ready(session, deliverable_dishes):
    dishes = next(iter(deliverable_dishes.values()))
    user = make_user(session, "nonveg", budget=5000)
    cart_service.add_to_cart(session, user, [{"dish_id": dishes[0].id, "quantity": 1}])
    return user, dishes


def assert_rejected(session, user, conf_id, code):
    with pytest.raises(RuleError) as e:
        place_order(session, user, conf_id, [])
    assert e.value.code == code
    assert order_count(session, user) == 0
    return e.value


@pytest.mark.parametrize("bad_id", [None, ""])
def test_place_without_id(session, ready, bad_id):
    assert_rejected(session, ready[0], bad_id, "CONFIRMATION_NOT_FOUND")


def test_place_unknown_id(session, ready):
    assert_rejected(session, ready[0], "conf_unknown", "CONFIRMATION_NOT_FOUND")


def test_place_expired_id_at_exactly_ttl(session, ready, clock):
    user, _ = ready
    conf_id = preview_order(session, user)["confirmation_id"]
    clock.advance(seconds=TTL)
    assert_rejected(session, user, conf_id, "CONFIRMATION_EXPIRED")


def test_place_used_id(session, ready):
    user, _ = ready
    conf_id = preview_order(session, user)["confirmation_id"]
    order_id = place_order(session, user, conf_id, [])["order_id"]
    with pytest.raises(RuleError) as e:
        place_order(session, user, conf_id, [])
    assert e.value.code == "CONFIRMATION_ALREADY_USED"
    assert e.value.details["order_id"] == order_id
    assert order_count(session, user) == 1


def test_place_other_users_id(session, ready):
    user, _ = ready
    conf_id = preview_order(session, user)["confirmation_id"]
    other = make_user(session, "nonveg")
    assert_rejected(session, other, conf_id, "CONFIRMATION_NOT_FOUND")
    assert order_count(session, user) == 0


def test_preview_empty_cart(session):
    with pytest.raises(RuleError) as e:
        preview_order(session, make_user(session))
    assert e.value.code == "CART_EMPTY"


def test_high_value_needs_acknowledgement(session, ready):
    user, dishes = ready
    pricey = max(dishes, key=lambda d: d.price)
    cart_service.add_to_cart(session, user, [{"dish_id": pricey.id, "quantity": 20}], mode="set_quantity")
    preview = preview_order(session, user)
    assert preview["total"] > 2000 and "HIGH_VALUE" in preview["warnings"]
    with pytest.raises(RuleError) as e:
        place_order(session, user, preview["confirmation_id"], [])
    assert e.value.code == "WARNING_ACK_REQUIRED"
    assert order_count(session, user) == 0
    assert place_order(session, user, preview["confirmation_id"], preview["warnings"])["status"] == "PLACED"
