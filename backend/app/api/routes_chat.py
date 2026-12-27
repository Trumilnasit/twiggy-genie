"""POST /api/chat: one Genie turn as a Server-Sent Events stream, and GET /api/chat/history for reloads.
Events: trace, token, reset (clear the text streamed so far), preview, cart, group (invite link of a group order), model, order, state, suggestions, done, error.
Eval only: the header X-Eval-Model forces one configured model (ignored when APP_ENV=production)
and adds a usage event with the token counts of the turn.
"""
import logging
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.handler import handle_turn
from app.agent.mcp_client import AgentMCP
from app.agent.state import get_or_create_conversation
from app.api.deps import current_user, get_db
from app.api.routes_events import _sse
from app.db import SessionLocal
from app.config import get_settings
from app.errors import RuleError
from app.llm.router import LLMRouter
from app.models import Message, User
from app.services import conversations as convs
from app.services.suggestions import suggestions_for

router = APIRouter(prefix="/api")
log = logging.getLogger(__name__)


class ChatAction(BaseModel):
    type: Literal["confirm", "decline"]
    confirmation_id: str | None = None


class ChatRequest(BaseModel):
    message: str | None = Field(None, max_length=2000)
    conversation_id: str | None = None
    action: ChatAction | None = None


def _router_for(request: Request) -> tuple[LLMRouter, list[dict] | None]:
    """The shared router, or a one-model router with a usage log for the eval harness."""
    shared = request.app.state.router
    name = request.headers.get("x-eval-model")
    if not name or get_settings().app_env == "production":
        return shared, None
    spec = next((m for m in shared.models if m.name == name), None)
    if spec is None:
        raise RuleError("VALIDATION_ERROR", f"Unknown model: {name!r}", {"field": "X-Eval-Model"})
    usage: list[dict] = []
    return LLMRouter([spec], call_logger=usage.append), usage
@router.post("/chat")
async def chat(body: ChatRequest, request: Request, user: User = Depends(current_user)) -> StreamingResponse:
    message = (body.message or "").strip() or None
    if message is None and body.action is None:
        raise RuleError("VALIDATION_ERROR", "Send a message or an action.")
    token = request.headers["authorization"].partition(" ")[2].strip()  # reused as the MCP bearer token
    user_id = user.id
    router_, usage = _router_for(request)
    action = body.action.model_dump() if body.action else None

    async def stream():
        # The request's own DB session may be closed before streaming ends, so the turn opens its own.
        with SessionLocal() as db:
            conv = get_or_create_conversation(db, db.get(User, user_id), body.conversation_id)
            try:
                async with AgentMCP(token) as mcp:
                    async for name, data in handle_turn(db, conv, db.get(User, user_id), mcp, router_, message, action):
                        yield _sse(name, data)
            except Exception:
                log.exception("Chat turn failed")
                yield _sse("error", {"code": "INTERNAL_ERROR", "message": "Something went wrong. Please try again."})
            if usage is not None:
                yield _sse("usage", {"input_tokens": sum(u["input_tokens"] for u in usage),
                                     "output_tokens": sum(u["output_tokens"] for u in usage)})
            yield _sse("done", {"conversation_id": conv.id})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/chat/history")
def history(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    conv = convs.get_owned(db, user, conversation_id)  # same NOT_FOUND for unknown and other users' ids
    rows = db.scalars(select(Message).where(Message.conversation_id == conv.id, Message.role.in_(("user", "assistant")))
                      .order_by(Message.created_at)).all()
    return {"conversation_id": conv.id, "state": conv.state, "last_preview": conv.last_preview,
            "messages": [{"id": m.id, "role": m.role, "content": m.content, "model_name": m.model_name} for m in rows]}


class RenameRequest(BaseModel):
    title: str = Field(max_length=200)


@router.get("/chat/conversations")
def list_conversations(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    return convs.list_conversations(db, user)


@router.post("/chat/conversations", status_code=201)
def create_conversation(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return convs.create_conversation(db, user)


@router.patch("/chat/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, body: RenameRequest, user: User = Depends(current_user),
                        db: Session = Depends(get_db)) -> dict:
    return convs.rename_conversation(db, user, conversation_id, body.title)


@router.delete("/chat/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    convs.delete_conversation(db, user, conversation_id)


@router.get("/suggestions")
def suggestions(user: User = Depends(current_user)) -> dict:
    """Headline and three starter prompts for the chat's empty state, from the time of day, season and (optional) weather."""
    return suggestions_for(user.city)
