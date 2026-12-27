from hypothesis import HealthCheck, given, settings, strategies as st

from app.errors import RuleError
from app.services import cart as cart_service, confirmations, orders
from tests.conftest import make_user

PROPERTY = settings(max_examples=50, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


def error_of(fn, *args):
    try:
        fn(*args)
    except RuleError as e:
        return e.code, e.message
    raise AssertionError("expected a RuleError")


# Feature: twiggy-genie, Property 4: Per-user isolation
# Validates: Requirements 2.7, 2.8, 3.4, 6.15, 8.9, 8.12
@PROPERTY
@given(restaurant_index=st.integers(0, 50), dish_index=st.integers(0, 24), quantity=st.integers(1, 3),
       stage=st.sampled_from(["cart", "preview", "place"]))
def test_other_users_cannot_see_or_change_data(session, deliverable_dishes, restaurant_index, dish_index, quantity, stage):
    restaurant_id = sorted(deliverable_dishes)[restaurant_index % len(deliverable_dishes)]
    dish = deliverable_dishes[restaurant_id][dish_index]
    a, b = make_user(session, "nonveg"), make_user(session, "nonveg")
    cart_service.add_to_cart(session, a, [{"dish_id": dish.id, "quantity": quantity}])
    conf = order = None
    if stage != "cart":
        conf = confirmations.preview_order(session, a)
        if stage == "place":
            order = confirmations.place_order(session, a, conf["confirmation_id"], conf["warnings"])
    a_view = cart_service.view_cart(session, a) if order is None else None

    assert cart_service.view_cart(session, b)["lines"] == []
    assert orders.list_orders(session, b) == []
    assert orders.track_order(session, b) == {"active_orders": []}

    if conf is not None:
        before = error_of(confirmations.place_order, session, b, "conf_random_unknown", [])
        assert error_of(confirmations.place_order, session, b, conf["confirmation_id"], conf["warnings"]) == before
        assert before[0] == "CONFIRMATION_NOT_FOUND"
    if order is not None:
        unknown = error_of(orders.track_order, session, b, "ORD_unknown")
        assert error_of(orders.track_order, session, b, order["order_id"]) == unknown
        assert error_of(orders.cancel_order, session, b, order["order_id"]) == error_of(orders.cancel_order, session, b, "ORD_unknown")
        assert [o["order_id"] for o in orders.list_orders(session, a)] == [order["order_id"]]
        assert orders.track_order(session, a, order["order_id"])["status"] == "PLACED"
    if a_view is not None:
        assert cart_service.view_cart(session, a) == a_view
    if stage == "preview":  # B's failed attempt must not consume A's confirmation
        assert confirmations.place_order(session, a, conf["confirmation_id"], conf["warnings"])["order_id"]


# Feature: twiggy-genie, Property 4: Per-user isolation
# Validates: Requirements 2.7, 2.8, 3.4, 6.15, 8.9, 8.12
@PROPERTY
@given(diet=st.sampled_from(["veg", "jain", "eggetarian", "nonveg"]), budget=st.integers(100, 3000))
def test_identical_eval_bodies_make_distinct_users(session, diet, budget):
    from app.services.profile import create_eval_user
    (u1, t1), (u2, t2) = (create_eval_user(session, diet, [], "Bengaluru", budget) for _ in range(2))
    assert u1.id != u2.id and t1 != t2
