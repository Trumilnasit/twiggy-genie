"""Conversation state machine and its persistence. Code owns the state; the model only proposes tool calls."""
import re
from enum import Enum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Message, User, utcnow


class State(str, Enum):
    BROWSING = "BROWSING"
    CART_BUILDING = "CART_BUILDING"
    PREVIEW_SHOWN = "PREVIEW_SHOWN"
    WARNINGS_PENDING = "WARNINGS_PENDING"
    PLACED = "PLACED"


# Exactly the edges of the design's state diagram. Any state may also go back to BROWSING
# (the user starts over), so BROWSING is added to every entry below.
_EDGES = {
    State.BROWSING: {State.CART_BUILDING},
    State.CART_BUILDING: {State.CART_BUILDING, State.PREVIEW_SHOWN},
    State.PREVIEW_SHOWN: {State.CART_BUILDING, State.PLACED, State.WARNINGS_PENDING},
    State.WARNINGS_PENDING: {State.PLACED, State.CART_BUILDING},
    State.PLACED: set(),
}
ALLOWED_TRANSITIONS = {s: targets | {State.BROWSING} for s, targets in _EDGES.items()}


def transition(current: State, new: State) -> State:
    if new not in ALLOWED_TRANSITIONS[current]:
        raise ValueError(f"Illegal state transition {current.value} -> {new.value}")
    return new


def can_place(state: State) -> bool:
    """place_order is reachable only after a preview has been shown."""
    return state in (State.PREVIEW_SHOWN, State.WARNINGS_PENDING)


TITLE_WORDS = 7


def make_title(text: str) -> str:
    """First few words of a message, without markup or trailing punctuation, at most 80 characters."""
    words = re.sub(r"[^\w\s₹.,'&-]", " ", text).split()[:TITLE_WORDS]
    return " ".join(words).strip(" .,-")[:80]


def get_or_create_conversation(session: Session, user: User, conversation_id: str | None = None) -> Conversation:
    """Return the user's conversation, or a new one. An id owned by someone else counts as unknown."""
    if conversation_id:
        conv = session.get(Conversation, conversation_id)
        if conv and conv.user_id == user.id:
            return conv
    conv = Conversation(user_id=user.id, state=State.BROWSING.value, last_preview=None, pending_action=None)
    session.add(conv)
    session.commit()
    return conv


def save_state(session: Session, conv: Conversation, state: State, last_preview: dict | None = None,
               pending_action: dict | None = None) -> None:
    """Store state, preview and pending action together; omitted values are cleared."""
    conv.state = State(state).value
    conv.last_preview = last_preview
    conv.pending_action = pending_action
    session.commit()


def add_message(session: Session, conv: Conversation, role: str, content: str | dict | list,
                model_name: str | None = None) -> Message:
    """content is plain text, or a dict {"content", "tool_calls"?, "tool_call_id"?} for tool traffic."""
    msg = Message(conversation_id=conv.id, role=role, content=content, model_name=model_name)
    session.add(msg)
    conv.updated_at = utcnow()
    if role == "user" and not conv.title and isinstance(content, str):
        conv.title = make_title(content)
    session.commit()
    return msg


def load_history(session: Session, conv: Conversation, limit: int = 30) -> list[dict]:
    """Last `limit` messages, oldest first, in OpenAI chat format."""
    rows = session.scalars(
        select(Message).where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc()).limit(limit)
    ).all()
    history = []
    for row in reversed(rows):
        if isinstance(row.content, dict):
            msg = {"role": row.role, "content": row.content.get("content")}
            for key in ("tool_calls", "tool_call_id"):
                if row.content.get(key):
                    msg[key] = row.content[key]
        else:
            msg = {"role": row.role, "content": row.content}
        history.append(msg)
    # A window that starts with a tool reply would be rejected by providers; drop orphaned leading ones.
    while history and history[0]["role"] == "tool":
        history.pop(0)
    return history
