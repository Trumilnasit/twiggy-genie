import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from app.errors import RuleError
from app.rules.guardrails import check_dish
from app.services import cart as cart_service
from tests.conftest import make_user

PROPERTY = settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


def all_dishes(pool):
    return [d for dishes in pool.values() for d in dishes]


# Feature: twiggy-genie, Property 11: Single-restaurant cart
# Validates: Requirements 5.4, 5.8, 5.10
@PROPERTY
@given(data=st.data(), picks=st.lists(st.tuples(st.integers(0, 1), st.integers(0, 24), st.integers(1, 2)), min_size=1, max_size=8))
def test_cart_never_mixes_restaurants(session, deliverable_dishes, data, picks):
    two = data.draw(st.lists(st.sampled_from(sorted(deliverable_dishes)), min_size=2, max_size=2, unique=True))
    user = make_user(session, "nonveg")
    for which, index, quantity in picks:
        dish = deliverable_dishes[two[which]][index]
        before = cart_service.view_cart(session, user)
        try:
            after = cart_service.add_to_cart(session, user, [{"dish_id": dish.id, "quantity": quantity}])
        except RuleError as e:
            assert e.code == "CART_RESTAURANT_CONFLICT"
            assert before["restaurant"]["id"] != dish.restaurant_id
            assert cart_service.view_cart(session, user) == before
        else:
            assert after["restaurant"]["id"] == dish.restaurant_id
        view = cart_service.view_cart(session, user)
        owners = {next(d.restaurant_id for d in all_dishes(deliverable_dishes) if d.id == l["dish_id"]) for l in view["lines"]}
        assert len(owners) <= 1


# Feature: twiggy-genie, Property 11: Single-restaurant cart
# Validates: Requirements 5.4, 5.8, 5.10
@PROPERTY
@given(data=st.data(), diet=st.sampled_from(["veg", "jain", "eggetarian", "nonveg"]))
def test_replace_cart_swaps_only_when_all_checks_pass(session, deliverable_dishes, data, diet):
    first = data.draw(st.sampled_from([d for d in all_dishes(deliverable_dishes) if not check_dish(diet, [], d)]))
    second_id = data.draw(st.sampled_from(sorted(set(deliverable_dishes) - {first.restaurant_id})))
    new = data.draw(st.sampled_from(deliverable_dishes[second_id]))
    user = make_user(session, diet)
    cart_service.add_to_cart(session, user, [{"dish_id": first.id, "quantity": 1}])
    before = cart_service.view_cart(session, user)
    try:
        after = cart_service.add_to_cart(session, user, [{"dish_id": new.id, "quantity": 2}], replace_cart=True)
    except RuleError as e:
        assert check_dish(diet, [], new) and e.code == "DIET_CONFLICT"
        assert cart_service.view_cart(session, user) == before
    else:
        assert not check_dish(diet, [], new)
        assert [(l["dish_id"], l["quantity"]) for l in after["lines"]] == [(new.id, 2)]
        assert after["restaurant"]["id"] == second_id


# Feature: twiggy-genie, Property 11: Single-restaurant cart
# Validates: Requirements 5.4, 5.8, 5.10
@PROPERTY
@given(data=st.data(), replace=st.booleans())
def test_closed_restaurant_dishes_are_never_added(session, closed_dish_ids, data, replace):
    user = make_user(session, "nonveg")
    before = cart_service.view_cart(session, user)
    with pytest.raises(RuleError) as e:
        cart_service.add_to_cart(session, user, [{"dish_id": data.draw(st.sampled_from(closed_dish_ids)), "quantity": 1}],
                                 replace_cart=replace)
    assert e.value.code == "RESTAURANT_CLOSED"
    assert cart_service.view_cart(session, user) == before
