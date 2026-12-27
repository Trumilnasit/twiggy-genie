"""Per-user Server-Sent Events: pushes order status changes to the web app."""
import asyncio
import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from app.api.deps import current_user
from app.clock import get_clock
from app.db import SessionLocal
from app.models import User
from app.services import orders

router = APIRouter(prefix="/api")
POLL_SECONDS = 2
KEEPALIVE_SECONDS = 15


def diff_statuses(previous: dict, current: list) -> list:
    """Order views whose status is new or different from `previous` ({order_id: status})."""
    return [view for view in current if previous.get(view["order_id"]) != view["status"]]


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _poll(user_id: str, previous: dict) -> list:
    """Changed order views since `previous`, which is updated in place. Uses a short-lived session."""
    with SessionLocal() as session:
        user = session.get(User, user_id)
        if user is None:
            return []
        clock = get_clock()
        views = orders.track_order(session, user, clock=clock)["active_orders"]
        active_ids = {v["order_id"] for v in views}
        # An order that left the active list has just finished (delivered or cancelled): report its final status.
        for order_id, status in list(previous.items()):
            if order_id not in active_ids and status not in orders.TERMINAL:
                views.append(orders.track_order(session, user, order_id, clock))
    changed = diff_statuses(previous, views)
    previous.update({v["order_id"]: v["status"] for v in changed})
    return changed


@router.get("/events")
async def events(request: Request, user: User = Depends(current_user)) -> StreamingResponse:
    user_id = user.id  # the auth session may close before streaming ends, so only keep the id

    async def stream():
        previous: dict = {}
        idle = 0.0
        while not await request.is_disconnected():
            for view in _poll(user_id, previous):
                yield _sse("order_status", view)
                idle = 0.0
            if idle >= KEEPALIVE_SECONDS:
                yield ": keepalive\n\n"
                idle = 0.0
            await asyncio.sleep(POLL_SECONDS)
            idle += POLL_SECONDS

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(stream(), media_type="text/event-stream", headers=headers)
