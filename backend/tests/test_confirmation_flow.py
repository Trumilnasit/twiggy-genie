from datetime import datetime, timedelta, timezone
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from sqlalchemy import func, select
from app.clock import FixedClock, get_clock, set_clock
from app.errors import RuleError
from app.models import Order
from app.services import cart as cart_service
from app.services.confirmations import place_order, preview_order
from tests.conftest import make_user

PROPERTY = settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
START = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
TTL = 600
ALL_WARNINGS = ["OVER_BUDGET", "HIGH_VALUE"]


@pytest.fixture
def clock():
    previous = get_clock()
    fixed = FixedClock(START)
    set_clock(fixed)
    yield fixed
    set_clock(previous)


def order_count(session, user):
    return session.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id))


class Model:
    """Reference model of the confirmation rules, independent of the service code."""

    def __init__(self):
        self.now = 0
        self.cart_version = 0
        self.cart_items = 0
        self.confirmations: list[dict] = []

    def add(self):
        self.cart_version += 1
        self.cart_items += 1

    def preview(self):
        for c in self.confirmations:
            if not c["used"]:
                c["superseded"] = True
        conf = {"issued": self.now, "version": self.cart_version, "used": False, "superseded": False}
        self.confirmations.append(conf)
        return conf

    def place_outcome(self, conf):
        if conf is None:
            return "CONFIRMATION_NOT_FOUND"
        if conf["used"]:
            return "CONFIRMATION_ALREADY_USED"
        if conf["superseded"]:
            return "CONFIRMATION_SUPERSEDED"
        if self.now - conf["issued"] >= TTL:
            return "CONFIRMATION_EXPIRED"
        if conf["version"] != self.cart_version:
            return "CART_CHANGED"
        return None

    def placed(self, conf):
        conf["used"] = True
        self.cart_version += 1
        self.cart_items = 0


actions = st.one_of(
    st.tuples(st.just("add"), st.integers(0, 24)),
    st.tuples(st.just("preview")),
    st.tuples(st.just("place"), st.sampled_from(["latest", "older", "random"]), st.text(max_size=12)),
    st.tuples(st.just("advance"), st.integers(0, 700)),
    st.tuples(st.just("other")),
)


# Feature: twiggy-genie, Property 16: Confirmation state machine
# Validates: Requirements 7.4, 7.5, 7.6, 7.7, 7.10, 7.11, 7.15, 10.3, 19.4
@PROPERTY
@given(data=st.data(), steps=st.lists(actions, min_size=1, max_size=15))
def test_confirmation_state_machine(session, clock, deliverable_dishes, data, steps):
    clock.set(START)
    restaurant_id = data.draw(st.sampled_from(sorted(deliverable_dishes)))
    dishes = deliverable_dishes[restaurant_id]
    user, other = make_user(session, "nonveg", budget=5000), make_user(session, "nonveg")
    model, ids = Model(), []  # ids: (confirmation_id, model entry)

    for step in steps:
        kind = step[0]
        if kind == "add":
            cart_service.add_to_cart(session, user, [{"dish_id": dishes[step[1]].id, "quantity": 1}])
            model.add()
        elif kind == "advance":
            clock.advance(seconds=step[1])
            model.now += step[1]
        elif kind == "preview":
            if model.cart_items == 0:
                with pytest.raises(RuleError) as e:
                    preview_order(session, user)
                assert e.value.code == "CART_EMPTY"
            else:
                ids.append((preview_order(session, user)["confirmation_id"], model.preview()))
        elif kind == "other":
            if ids:
                before = order_count(session, other)
                with pytest.raises(RuleError) as e:
                    place_order(session, other, ids[-1][0], ALL_WARNINGS)
                assert e.value.code == "CONFIRMATION_NOT_FOUND"
                assert order_count(session, other) == before == 0
        else:
            which = step[1]
            if which == "random" or not ids:
                conf_id, conf = "conf_" + step[2], None
            elif which == "older" and len(ids) > 1:
                conf_id, conf = data.draw(st.sampled_from(ids[:-1]))
            else:
                conf_id, conf = ids[-1]
            expected, before = model.place_outcome(conf), order_count(session, user)
            if expected:
                with pytest.raises(RuleError) as e:
                    place_order(session, user, conf_id, ALL_WARNINGS)
                assert e.value.code == expected
                assert order_count(session, user) == before
                if expected == "CONFIRMATION_ALREADY_USED":
                    assert e.value.details["order_id"] is not None
            else:
                result = place_order(session, user, conf_id, ALL_WARNINGS)
                model.placed(conf)
                assert order_count(session, user) == before + 1
                assert result["status"] == "PLACED"

    used = sum(1 for _, c in ids if c["used"])
    assert order_count(session, user) == used  # at most one order per confirmation id


# Requirements 7.11, 7.15: items can be added after an id expires, and a new preview can be placed.
def test_new_preview_works_after_expiry(session, clock, deliverable_dishes):
    dishes = next(iter(deliverable_dishes.values()))
    user = make_user(session, "nonveg", budget=5000)
    cart_service.add_to_cart(session, user, [{"dish_id": dishes[0].id, "quantity": 1}])
    old = preview_order(session, user)["confirmation_id"]
    clock.advance(seconds=TTL)
    cart_service.add_to_cart(session, user, [{"dish_id": dishes[1].id, "quantity": 1}])
    with pytest.raises(RuleError) as e:
        place_order(session, user, old, ALL_WARNINGS)
    assert e.value.code == "CONFIRMATION_EXPIRED"
    new = preview_order(session, user)["confirmation_id"]
    assert place_order(session, user, new, ALL_WARNINGS)["status"] == "PLACED"
