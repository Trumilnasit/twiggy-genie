"""Order status is derived from stored timestamps, never from in-memory timers."""

import math
from datetime import datetime, timedelta
from itertools import accumulate

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE = {"PLACED", "ACCEPTED", "PREPARING"}
DEMO_SECONDS = [15, 30, 60, 75]


def stage_durations(mode: str, max_prep_minutes: int, travel_minutes: int) -> list[int]:
    """Seconds spent in PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY."""
    if mode == "demo":
        return list(DEMO_SECONDS)
    return [30, 60, max_prep_minutes * 60, travel_minutes * 60]


def _boundaries(order) -> list[int]:
    """Cumulative end second of each stage; the last one is when DELIVERED starts."""
    return list(accumulate(order.stage_seconds))


def _stage_index(order, at: datetime) -> int:
    elapsed = (at - order.placed_at).total_seconds()
    return sum(1 for b in _boundaries(order) if b <= elapsed)


def status_at_cancel(order, at: datetime) -> str:
    """Stage active at `at`, ignoring cancellation."""
    return STAGES[_stage_index(order, at)]


def derive_status(order, now: datetime) -> str:
    if order.cancelled_at and order.cancelled_at <= now:
        return "CANCELLED"
    return status_at_cancel(order, now)


def history(order, now: datetime) -> list[tuple[str, datetime]]:
    cancelled = bool(order.cancelled_at and order.cancelled_at <= now)
    limit = order.cancelled_at if cancelled else now
    starts = [0] + _boundaries(order)
    result = [
        (stage, order.placed_at + timedelta(seconds=start))
        for stage, start in zip(STAGES, starts)
        if order.placed_at + timedelta(seconds=start) <= limit
    ]
    if not result:
        result = [(STAGES[0], order.placed_at)]
    if cancelled:
        result.append(("CANCELLED", order.cancelled_at))
    return result


def can_cancel(status: str) -> bool:
    return status in CANCELLABLE


def remaining_eta_minutes(order, now: datetime) -> int:
    if derive_status(order, now) in ("DELIVERED", "CANCELLED"):
        return 0
    elapsed = (now - order.placed_at).total_seconds()
    return math.ceil(max(_boundaries(order)[-1] - elapsed, 0) / 60)
