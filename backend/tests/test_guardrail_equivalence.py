import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from app.errors import RuleError
from app.rules.guardrails import ALLOWED_ALLERGENS, DIETS, check_dish
from app.services import cart as cart_service
from app.services.confirmations import preview_order
from app.services.profile import update_profile
from tests.conftest import make_user

PROPERTY = settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
diets = st.sampled_from(DIETS)
allergen_sets = st.sets(st.sampled_from(sorted(ALLOWED_ALLERGENS)))


def draw_dish(data, pool):
    return data.draw(st.sampled_from([d for dishes in pool.values() for d in dishes]))


# Feature: twiggy-genie, Property 18: Guardrail decision equivalence
# Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.11, 9.13, 9.9
@PROPERTY
@given(data=st.data(), diet=diets, allergens=allergen_sets, replace=st.booleans())
def test_add_succeeds_iff_check_dish_passes(session, deliverable_dishes, data, diet, allergens, replace):
    dish = draw_dish(data, deliverable_dishes)
    user = make_user(session, diet, allergens)
    before = cart_service.view_cart(session, user)
    violations = check_dish(user.diet, user.allergens, dish)
    try:
        after = cart_service.add_to_cart(session, user, [{"dish_id": dish.id, "quantity": 1}], replace_cart=replace)
    except RuleError as e:
        assert violations and e.code == violations[0].code
        assert cart_service.view_cart(session, user) == before
    else:
        assert not violations
        assert [l["dish_id"] for l in after["lines"]] == [dish.id]
        assert after["version"] == before["version"] + 1


# Feature: twiggy-genie, Property 18: Guardrail decision equivalence
# Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.11, 9.13, 9.9
@PROPERTY
@given(data=st.data(), allergens=st.sets(st.sampled_from(sorted(ALLOWED_ALLERGENS)), min_size=1))
def test_profile_change_after_add_is_caught_at_preview(session, deliverable_dishes, data, allergens):
    dish = data.draw(st.sampled_from([d for ds in deliverable_dishes.values() for d in ds if d.allergens]))
    user = make_user(session, "nonveg")
    cart_service.add_to_cart(session, user, [{"dish_id": dish.id, "quantity": 1}])
    conflicting = data.draw(st.sampled_from(sorted(dish.allergens)))
    update_profile(session, user, allergens=sorted(allergens | {conflicting}))
    with pytest.raises(RuleError) as e:
        preview_order(session, user)
    assert e.value.code == "ALLERGEN_CONFLICT"
