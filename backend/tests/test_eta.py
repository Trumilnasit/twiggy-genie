from hypothesis import given, settings, strategies as st

from app.config import get_settings
from app.rules.eta import cart_eta_minutes, dish_eta_minutes, haversine_km, is_deliverable, travel_minutes

lat = st.floats(-90, 90)
lng = st.floats(-180, 180)
point = st.tuples(lat, lng)
prep = st.integers(0, 60)
distance = st.floats(0, 20_000, allow_nan=False)


# Feature: twiggy-genie, Property 8: ETA calculation
# Validates: Requirements 4.6, 4.7
@settings(max_examples=200)
@given(preps=st.lists(prep, min_size=1, max_size=8), a=point, b=point)
def test_eta_is_prep_plus_travel(preps, a, b):
    d = haversine_km(*a, *b)
    assert dish_eta_minutes(preps[0], d) == preps[0] + travel_minutes(d)
    assert cart_eta_minutes(preps, d) == max(preps) + travel_minutes(d)


# Feature: twiggy-genie, Property 8: ETA calculation
# Validates: Requirements 4.6, 4.7
@settings(max_examples=200)
@given(d1=distance, d2=distance)
def test_travel_minutes_non_decreasing(d1, d2):
    lo, hi = sorted((d1, d2))
    assert travel_minutes(lo) <= travel_minutes(hi)


# Feature: twiggy-genie, Property 8: ETA calculation
# Validates: Requirements 4.6, 4.7
@settings(max_examples=200)
@given(a=point, b=point)
def test_haversine_symmetric_and_zero_for_same_point(a, b):
    assert haversine_km(*a, *a) == 0
    assert abs(haversine_km(*a, *b) - haversine_km(*b, *a)) < 1e-6


# Feature: twiggy-genie, Property 8: ETA calculation
# Validates: Requirements 4.6, 4.7
def test_zero_distance_costs_only_the_handoff():
    assert travel_minutes(0) == get_settings().handoff_minutes


# Feature: twiggy-genie, Property 8: ETA calculation
# Validates: Requirements 4.6, 4.7
@settings(max_examples=200)
@given(d=distance)
def test_deliverable_exactly_within_radius(d):
    assert is_deliverable(d) == (d <= 15)
