"""The user's chat conversations: list, create, rename, delete. Another user's id is always NOT_FOUND."""
from datetime import timezone
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from app.agent.state import make_title
from app.errors import RuleError
from app.models import Conversation, Message, User

LIST_LIMIT = 50
PREVIEW_CHARS = 80
SHOWN_ROLES = ("user", "assistant")


def get_owned(db: Session, user: User, conversation_id: str) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise RuleError("NOT_FOUND", "Conversation not found.")
    return conv


def _stamp(conv: Conversation, last_message_at) -> str | None:
    value = conv.updated_at or last_message_at  # old rows have no updated_at yet
    if value is None:
        return None
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def summary(db: Session, conv: Conversation) -> dict:
    rows = db.scalars(select(Message).where(Message.conversation_id == conv.id, Message.role.in_(SHOWN_ROLES))
                      .order_by(Message.created_at)).all()
    first_user = next((m.content for m in rows if m.role == "user" and isinstance(m.content, str)), "")
    last_reply = next((m.content for m in reversed(rows) if m.role == "assistant" and isinstance(m.content, str)), "")
    return {"id": conv.id, "title": conv.title or make_title(first_user) or "New chat",
            "updated_at": _stamp(conv, rows[-1].created_at if rows else None),
            "preview": " ".join(last_reply.split())[:PREVIEW_CHARS], "message_count": len(rows)}


def list_conversations(db: Session, user: User) -> list[dict]:
    """Newest first. Conversations without any message yet are left out."""
    has_messages = select(Message.conversation_id).where(Message.role.in_(SHOWN_ROLES))
    convs = db.scalars(select(Conversation).where(Conversation.user_id == user.id, Conversation.id.in_(has_messages))).all()
    items = [summary(db, c) for c in convs]
    return sorted(items, key=lambda i: i["updated_at"] or "", reverse=True)[:LIST_LIMIT]


def create_conversation(db: Session, user: User) -> dict:
    """A fresh conversation in BROWSING. An existing empty one is reused, so repeated clicks do not pile up."""
    empty = db.scalars(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())).all()
    for conv in empty:
        if db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == conv.id)) == 0:
            return summary(db, conv)
    conv = Conversation(user_id=user.id, state="BROWSING", last_preview=None, pending_action=None)
    db.add(conv)
    db.commit()
    return summary(db, conv)


def rename_conversation(db: Session, user: User, conversation_id: str, title: str) -> dict:
    conv = get_owned(db, user, conversation_id)
    clean = " ".join(title.split())[:80]
    if not clean:
        raise RuleError("VALIDATION_ERROR", "The title cannot be empty.", {"field": "title"})
    conv.title = clean
    db.commit()
    return summary(db, conv)


def delete_conversation(db: Session, user: User, conversation_id: str) -> None:
    conv = get_owned(db, user, conversation_id)
    db.execute(delete(Message).where(Message.conversation_id == conv.id))
    db.delete(conv)
    db.commit()
