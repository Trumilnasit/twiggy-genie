"""ORM tables. Types are portable so the same models run on Postgres and SQLite (tests)."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, false, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, engine


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _id_col() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=new_id)


def _created_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = _id_col()
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(80), default="")
    address_line: Mapped[str] = mapped_column(String(200), default="")
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    city: Mapped[str] = mapped_column(String(64))
    neighbourhood: Mapped[str] = mapped_column(String(128))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    diet: Mapped[str] = mapped_column(String(16), default="veg")
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    default_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_eval: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created_col()


class Token(Base):
    __tablename__ = "tokens"

    id: Mapped[str] = _id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(16))  # session | personal | eval
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=utcnow)


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # dataset id, e.g. R001
    name: Mapped[str] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(64), index=True)
    cuisine: Mapped[str] = mapped_column(String(64))
    raw_description: Mapped[str] = mapped_column(Text)  # kept for audit only, never returned
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # dataset id, e.g. D0001
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    veg_type: Mapped[str] = mapped_column(String(16))  # veg | egg | nonveg
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    price: Mapped[int] = mapped_column(Integer)
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = _id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)  # one cart per user
    restaurant_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=0)
    lines: Mapped[list["CartLine"]] = relationship(cascade="all, delete-orphan")


class CartLine(Base):
    __tablename__ = "cart_lines"

    cart_id: Mapped[str] = mapped_column(ForeignKey("carts.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)


class Confirmation(Base):
    __tablename__ = "confirmations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # random secret, >= 128 bits
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    lines: Mapped[list] = mapped_column(JSON)
    cart_version: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    address_snapshot: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    order_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = _id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    total: Mapped[int] = mapped_column(Integer)
    address_snapshot: Mapped[str] = mapped_column(String(255))
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    stage_seconds: Mapped[dict] = mapped_column(JSON)  # per-stage durations, status is derived from these
    travel_minutes: Mapped[int] = mapped_column(Integer)
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name_snapshot: Mapped[str] = mapped_column(String(255))
    price_snapshot: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)
    veg_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # veg | egg | nonveg


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = _id_col()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    state: Mapped[str] = mapped_column(String(32), default="BROWSING")
    last_preview: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    pending_action: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    seen_dishes: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # dish id -> name shown to the model so far
    profile_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # profile at the previous turn
    title: Mapped[str] = mapped_column(String(80), default="")  # from the first user message, editable
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=True)  # last message; null on old rows


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = _id_col()
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[dict | list | str] = mapped_column(JSON)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = _created_col()


class Neighbourhood(Base):
    __tablename__ = "neighbourhoods"
    __table_args__ = (UniqueConstraint("city", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(128))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    is_central: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    tool: Mapped[str] = mapped_column(String(64))
    args: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    outcome: Mapped[str] = mapped_column(String(16))
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created_col()


class GuardrailLog(Base):
    __tablename__ = "guardrail_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    tool: Mapped[str] = mapped_column(String(64))
    dish_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = _created_col()


class InjectionFlag(Base):
    __tablename__ = "injection_flag"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    restaurant_id: Mapped[str] = mapped_column(String(16), index=True)
    pattern: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = _created_col()


class LlmCall(Base):
    __tablename__ = "llm_call"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(128))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    outcome: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = _created_col()


class GroupOrder(Base):
    """A shared order: friends join by invite code and each add their own dishes from one restaurant."""
    __tablename__ = "group_orders"

    id: Mapped[str] = _id_col()
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    invite_code: Mapped[str] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="OPEN")  # OPEN | LOCKED | ORDERED | CANCELLED
    created_at: Mapped[datetime] = _created_col()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    preview: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # the live confirmation while LOCKED
    order_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    members: Mapped[list["GroupMember"]] = relationship(cascade="all, delete-orphan", order_by="GroupMember.joined_at")


class GroupMember(Base):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[str] = _id_col()
    group_id: Mapped[str] = mapped_column(ForeignKey("group_orders.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    joined_at: Mapped[datetime] = _created_col()
    lines: Mapped[list["GroupLine"]] = relationship(cascade="all, delete-orphan")


class GroupLine(Base):
    __tablename__ = "group_lines"

    member_id: Mapped[str] = mapped_column(ForeignKey("group_members.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)


def create_tables(bind=None) -> None:
    Base.metadata.create_all(bind or engine)
