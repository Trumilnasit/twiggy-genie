"""Accounts and opaque bearer tokens. Tokens are random, stored only as SHA-256 hashes."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock, get_clock
from app.config import get_settings
from app.errors import RuleError
from app.models import Neighbourhood, Token, User

TOKEN_KINDS = {"session", "personal", "eval"}
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 256
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 80
DEFAULT_CITY = "Bengaluru"
DEFAULT_BUDGET = 500
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_hasher = PasswordHasher()  # argon2id, random salt per hash
_DUMMY_HASH = _hasher.hash("timing-equalizer")


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    # SQLite drops tzinfo; values are always stored as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _invalid(field: str, message: str) -> RuleError:
    return RuleError("VALIDATION_ERROR", message, details={"field": field})


def validate_password(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise _invalid("password", f"Password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters.")
    if not (any(c.isalpha() for c in password) and any(c.isdigit() for c in password)):
        raise _invalid("password", "Password must contain at least one letter and one digit.")


def signup(
    session: Session, name: str, email: str, password: str, confirm_password: str, clock: Clock | None = None
) -> tuple[User, str]:
    name = name.strip()
    email = email.strip().lower()
    if not MIN_NAME_LENGTH <= len(name) <= MAX_NAME_LENGTH:
        raise _invalid("name", f"Name must be {MIN_NAME_LENGTH} to {MAX_NAME_LENGTH} characters.")
    if len(email) > 255 or not EMAIL_RE.match(email):
        raise _invalid("email", "Email address is not valid.")
    validate_password(password)
    if password != confirm_password:
        raise _invalid("confirm_password", "Passwords do not match.")
    if session.scalar(select(User).where(User.email == email)):
        raise RuleError("EMAIL_TAKEN", "An account with this email already exists.", details={"field": "email"})

    home = session.scalar(
        select(Neighbourhood).where(Neighbourhood.city == DEFAULT_CITY, Neighbourhood.is_central.is_(True))
    )
    if home is None:
        raise RuleError("CITY_UNAVAILABLE", f"No delivery area is configured for {DEFAULT_CITY}.")

    user = User(
        name=name,
        email=email,
        password_hash=_hasher.hash(password),
        city=home.city,
        neighbourhood=home.name,
        lat=home.lat,
        lng=home.lng,
        diet="veg",
        allergens=[],
        default_budget=DEFAULT_BUDGET,
        is_eval=False,
        onboarded=False,
    )
    session.add(user)
    session.flush()
    token = issue_token(session, user, "session", clock=clock)
    session.commit()
    return user, token


def login(session: Session, email: str, password: str, clock: Clock | None = None) -> tuple[User, str]:
    user = session.scalar(select(User).where(User.email == email.strip().lower()))
    # Verify against a dummy hash for unknown emails so timing does not reveal which emails exist.
    stored = user.password_hash if user else _DUMMY_HASH
    try:
        _hasher.verify(stored, password)
        valid = user is not None
    except VerifyMismatchError:
        valid = False
    if not valid:
        raise RuleError("INVALID_CREDENTIALS", "Email or password is incorrect.")
    token = issue_token(session, user, "session", clock=clock)
    session.commit()
    return user, token


def issue_token(
    session: Session, user: User, kind: str, ttl_days: int | None = None, clock: Clock | None = None
) -> str:
    """Create a token and return the plain value. This is the only time it is available."""
    if kind not in TOKEN_KINDS:
        raise ValueError(f"unknown token kind: {kind}")
    now = (clock or get_clock()).now()
    days = ttl_days if ttl_days is not None else get_settings().token_ttl_days
    raw = secrets.token_urlsafe(32)  # 256 bits
    session.add(Token(user_id=user.id, token_hash=_hash_token(raw), kind=kind, expires_at=now + timedelta(days=days)))
    session.flush()
    return raw


def resolve_token(session: Session, raw_token: str | None, clock: Clock | None = None) -> User:
    unauthenticated = RuleError("UNAUTHENTICATED", "Missing, invalid or expired token.")
    if not raw_token:
        raise unauthenticated
    token = session.scalar(select(Token).where(Token.token_hash == _hash_token(raw_token)))
    if token is None or token.revoked_at is not None:
        raise unauthenticated
    if (clock or get_clock()).now() >= _aware(token.expires_at):
        raise unauthenticated
    user = session.get(User, token.user_id)
    if user is None:
        raise unauthenticated
    return user


def revoke_token(session: Session, user: User, token_id: str, clock: Clock | None = None) -> None:
    token = session.get(Token, token_id)
    if token is None or token.user_id != user.id or token.kind != "personal":
        raise RuleError("NOT_FOUND", "Token not found.")
    if token.revoked_at is None:
        token.revoked_at = (clock or get_clock()).now()
        session.commit()


def list_personal_tokens(session: Session, user: User) -> list[dict]:
    rows = session.scalars(
        select(Token).where(Token.user_id == user.id, Token.kind == "personal").order_by(Token.expires_at)
    )
    return [
        {"id": t.id, "created_at": t.created_at, "expires_at": t.expires_at, "revoked": t.revoked_at is not None}
        for t in rows
    ]
