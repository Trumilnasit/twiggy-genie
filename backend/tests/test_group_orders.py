from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from sqlalchemy import func, select

from app.clock import FixedClock, get_clock, set_clock
from app.errors import RuleError
from app.models import Dish, Order, OrderItem
from app.rules.guardrails import ALLOWED_ALLERGENS, DIETS, check_dish
from app.services import group_orders as groups, orders
from tests.conftest import make_user

PROPERTY = settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
START = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def clock():
    previous = get_clock()
    fixed = FixedClock(START)
    set_clock(fixed)
    yield fixed
    set_clock(previous)


def code_of(fn, *args, **kwargs) -> str:
    with pytest.raises(RuleError) as caught:
        fn(*args, **kwargs)
    return caught.value.code


def find_dishes(deliverable_dishes):
    """One restaurant with a peanut dish, a safe veg dish and a non-veg dish; plus a dish from another restaurant."""
    for rid, dishes in sorted(deliverable_dishes.items()):
        peanut = next((d for d in dishes if "peanut" in d.allergens and d.veg_type == "veg"), None)
        veg = next((d for d in dishes if d.veg_type == "veg" and not d.allergens), None)
        nonveg = next((d for d in dishes if d.veg_type == "nonveg" and not d.allergens), None)
        if peanut and veg and nonveg:
            other = next(ds[0] for r, ds in sorted(deliverable_dishes.items()) if r != rid)
            return rid, peanut, veg, nonveg, other
    raise AssertionError("seed has no suitable restaurant")


@pytest.fixture
def setup(session, deliverable_dishes):
    rid, peanut, veg, nonveg, other = find_dishes(deliverable_dishes)
    host = make_user(session, "veg")
    friend = make_user(session, "nonveg", ["peanut"])
    group = groups.start_group(session, host, rid)
    groups.join_group(session, friend, group["invite_code"])
    return {"host": host, "friend": friend, "group": group, "rid": rid,
            "peanut": peanut, "veg": veg, "nonveg": nonveg, "other": other}


def test_start_returns_unguessable_link_and_reuses_same_restaurant(session, setup):
    group = setup["group"]
    assert len(group["invite_code"]) >= 10 and group["share_url"] == f"/join/{group['invite_code']}"
    assert group["status"] == "OPEN" and group["is_host"]
    assert groups.start_group(session, setup["host"], setup["rid"])["id"] == group["id"]


def test_starting_another_restaurant_replaces_the_old_group(session, setup, deliverable_dishes):
    other_rid = next(r for r in sorted(deliverable_dishes) if r != setup["rid"])
    new = groups.start_group(session, setup["host"], other_rid)
    assert new["id"] != setup["group"]["id"]
    assert code_of(groups.set_item, session, setup["host"], setup["group"]["id"], setup["veg"].id, 1) == "GROUP_CLOSED"


def test_friend_with_peanut_allergy_is_blocked_where_host_is_not(session, setup):
    host, friend, gid = setup["host"], setup["friend"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["peanut"].id, 1)
    assert code_of(groups.set_item, session, friend, gid, setup["peanut"].id, 1) == "ALLERGEN_CONFLICT"


def test_host_with_veg_diet_does_not_limit_friend(session, setup):
    view = groups.set_item(session, setup["friend"], setup["group"]["id"], setup["nonveg"].id, 2)
    friend_row = next(m for m in view["members"] if m["is_you"])
    assert friend_row["subtotal"] == setup["nonveg"].price * 2
    assert code_of(groups.set_item, session, setup["host"], setup["group"]["id"], setup["nonveg"].id, 1) == "DIET_CONFLICT"


def test_wrong_restaurant_unknown_dish_and_quantity(session, setup):
    gid, friend = setup["group"]["id"], setup["friend"]
    assert code_of(groups.set_item, session, friend, gid, setup["other"].id, 1) == "WRONG_RESTAURANT"
    assert code_of(groups.set_item, session, friend, gid, "D-nope", 1) == "DISH_NOT_FOUND"
    for quantity in (0, 21, -1):
        assert code_of(groups.set_item, session, friend, gid, setup["nonveg"].id, quantity) == "QUANTITY_INVALID"


def test_set_quantity_and_remove(session, setup):
    friend, gid = setup["friend"], setup["group"]["id"]
    groups.set_item(session, friend, gid, setup["nonveg"].id, 3)
    view = groups.set_item(session, friend, gid, setup["nonveg"].id, 1, "set_quantity")
    assert next(m for m in view["members"] if m["is_you"])["items"][0]["quantity"] == 1
    view = groups.set_item(session, friend, gid, setup["nonveg"].id, 0, "set_quantity")
    assert next(m for m in view["members"] if m["is_you"])["items"] == []


def test_only_members_can_see_or_change(session, setup):
    outsider, gid = make_user(session, "nonveg"), setup["group"]["id"]
    assert code_of(groups.get_group, session, outsider, gid) == "NOT_FOUND"
    assert code_of(groups.set_item, session, outsider, gid, setup["veg"].id, 1) == "NOT_FOUND"
    assert code_of(groups.checkout, session, outsider, gid) == "NOT_FOUND"


def test_member_edits_only_own_items_and_host_edits_any(session, setup):
    host, friend, gid = setup["host"], setup["friend"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["veg"].id, 1)
    view = groups.set_item(session, friend, gid, setup["nonveg"].id, 1)
    host_id = next(m["member_id"] for m in view["members"] if m["is_host"])
    friend_id = next(m["member_id"] for m in view["members"] if m["is_you"])
    assert code_of(groups.remove_item, session, friend, gid, host_id, setup["veg"].id) == "NOT_GROUP_HOST"
    view = groups.remove_item(session, host, gid, friend_id, setup["nonveg"].id)
    assert next(m for m in view["members"] if not m["is_host"])["items"] == []
    assert code_of(groups.remove_member, session, friend, gid, host_id) == "NOT_GROUP_HOST"
    groups.remove_member(session, host, gid, friend_id)
    assert code_of(groups.get_group, session, friend, gid) == "NOT_FOUND"


def test_expired_group_cannot_be_joined_or_edited(session, setup, clock):
    late = make_user(session, "veg")
    clock.set(datetime.fromisoformat(setup["group"]["expires_at"]) + timedelta(seconds=1))
    assert groups.get_group(session, setup["host"], setup["group"]["id"])["status"] == "EXPIRED"
    assert code_of(groups.join_group, session, late, setup["group"]["invite_code"]) == "GROUP_CLOSED"
    assert code_of(groups.set_item, session, setup["host"], setup["group"]["id"], setup["veg"].id, 1) == "GROUP_CLOSED"
    assert code_of(groups.checkout, session, setup["host"], setup["group"]["id"]) == "GROUP_CLOSED"


def test_checkout_is_host_only_and_needs_items(session, setup):
    gid = setup["group"]["id"]
    assert code_of(groups.checkout, session, setup["friend"], gid) == "NOT_GROUP_HOST"
    assert code_of(groups.checkout, session, setup["host"], gid) == "GROUP_EMPTY"


def test_checkout_locks_and_places_one_order_with_all_lines(session, setup):
    host, friend, gid = setup["host"], setup["friend"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["veg"].id, 2)
    groups.set_item(session, friend, gid, setup["nonveg"].id, 1)
    groups.set_item(session, friend, gid, setup["veg"].id, 1)  # same dish as the host: merged into one line
    review = groups.checkout(session, host, gid)
    expected = setup["veg"].price * 3 + setup["nonveg"].price
    assert review["review"]["total"] == expected and review["status"] == "LOCKED"
    assert code_of(groups.set_item, session, friend, gid, setup["nonveg"].id, 1) == "GROUP_CLOSED"

    conf = review["review"]
    placed = groups.place(session, host, gid, conf["confirmation_id"], conf["warnings"])
    assert placed["total"] == expected
    assert session.scalar(select(func.count()).select_from(Order).where(Order.user_id == host.id)) == 1
    items = {i.dish_id: i.quantity for i in session.scalars(select(OrderItem).where(OrderItem.order_id == placed["order_id"]))}
    assert items == {setup["veg"].id: 3, setup["nonveg"].id: 1}
    assert orders.track_order(session, host, placed["order_id"])["status"] == "PLACED"
    assert groups.get_group(session, friend, gid)["status"] == "ORDERED"
    assert code_of(groups.place, session, host, gid, conf["confirmation_id"], []) == "CONFIRMATION_ALREADY_USED"


def test_place_needs_valid_unexpired_confirmation(session, clock, setup):
    host, gid = setup["host"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["veg"].id, 1)
    assert code_of(groups.place, session, host, gid, "gconf_made_up", []) == "CONFIRMATION_NOT_FOUND"
    conf = groups.checkout(session, host, gid)["review"]
    clock.advance(minutes=11)
    assert code_of(groups.place, session, host, gid, conf["confirmation_id"], []) == "CONFIRMATION_EXPIRED"
    fresh = groups.checkout(session, host, gid)["review"]
    assert fresh["confirmation_id"] != conf["confirmation_id"]
    assert code_of(groups.place, session, host, gid, conf["confirmation_id"], []) == "CONFIRMATION_NOT_FOUND"


def test_high_value_group_needs_acknowledgement(session, setup):
    host, gid = setup["host"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["veg"].id, 20)
    groups.set_item(session, setup["friend"], gid, setup["nonveg"].id, 20)
    conf = groups.checkout(session, host, gid)["review"]
    assert conf["total"] > 2000 and conf["warnings"] == ["HIGH_VALUE"]
    assert code_of(groups.place, session, host, gid, conf["confirmation_id"], []) == "WARNING_ACK_REQUIRED"
    groups.place(session, host, gid, conf["confirmation_id"], ["HIGH_VALUE"])


def test_profile_change_after_adding_blocks_checkout(session, setup):
    friend, gid = setup["friend"], setup["group"]["id"]
    groups.set_item(session, friend, gid, setup["nonveg"].id, 1)
    friend.diet = "veg"
    session.commit()
    assert code_of(groups.checkout, session, setup["host"], gid) == "DIET_CONFLICT"


def test_reopen_and_cancel(session, setup):
    host, gid = setup["host"], setup["group"]["id"]
    groups.set_item(session, host, gid, setup["veg"].id, 1)
    groups.checkout(session, host, gid)
    assert groups.reopen(session, host, gid)["status"] == "OPEN"
    assert groups.cancel(session, host, gid)["status"] == "CANCELLED"
    assert code_of(groups.set_item, session, host, gid, setup["veg"].id, 1) == "GROUP_CLOSED"


def test_invite_info_is_public_and_minimal(session, setup):
    info = groups.invite_info(session, setup["group"]["invite_code"])
    assert set(info) == {"host_name", "restaurant", "status", "expires_at"}
    assert code_of(groups.invite_info, session, "nope") == "NOT_FOUND"


# Feature: twiggy-genie, Property 35: Group order safety
# Validates: Requirements 20.2
@PROPERTY
@given(diet=st.sampled_from(DIETS), allergens=st.sets(st.sampled_from(sorted(ALLOWED_ALLERGENS)), max_size=3),
       dish_index=st.integers(0, 24))
def test_group_add_succeeds_iff_dish_passes_the_friends_profile(session, setup, diet, allergens, dish_index):
    friend = setup["friend"]
    friend.diet, friend.allergens = diet, sorted(allergens)
    session.commit()
    dish = session.scalars(select(Dish).where(Dish.restaurant_id == setup["rid"]).order_by(Dish.id)).all()[dish_index]
    gid = setup["group"]["id"]
    allowed = not check_dish(diet, friend.allergens, dish)
    try:
        groups.set_item(session, friend, gid, dish.id, 1, "set_quantity")
        added = True
    except RuleError as e:
        assert e.code in ("ALLERGEN_CONFLICT", "DIET_CONFLICT")
        added = False
    assert added == allowed
