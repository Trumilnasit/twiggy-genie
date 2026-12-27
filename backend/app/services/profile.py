"""Profile reads and updates, neighbourhood lookup, and throwaway eval users."""
import secrets
from datetime import timedelta
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from app.clock import Clock, get_clock
from app.errors import RuleError
from app.models import Cart, Confirmation, Conversation, Message, Neighbourhood, Order, Token, User
from app.rules.guardrails import DIETS, normalize_allergens
from app.services.auth import DEFAULT_BUDGET, MAX_NAME_LENGTH, MIN_NAME_LENGTH, _aware, _hasher, issue_token

MAX_BUDGET = 100_000
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 80
MAX_ADDRESS_LINE = 200
EVAL_USER_DAYS = 14


def _validation_error(message: str, field: str) -> RuleError:
    return RuleError("VALIDATION_ERROR", message, details={"field": field})


def _city_rows(session: Session, city: str) -> list[Neighbourhood]:
    rows = session.scalars(
        select(Neighbourhood)
        .where(Neighbourhood.city == city)
        .order_by(Neighbourhood.is_central.desc(), Neighbourhood.name)
    ).all()
    if not rows:
        raise _validation_error(f"Unknown city: {city!r}", "city")
    return list(rows)


def neighbourhoods_for_city(session: Session, city: str) -> list[dict]:
    return [
        {"name": n.name, "lat": n.lat, "lng": n.lng, "is_central": n.is_central}
        for n in _city_rows(session, city)
    ]


def address_text(user: User) -> str:
    """The delivery address shown to the user and snapshotted on previews and orders."""
    parts = [user.address_line, user.neighbourhood, user.city]
    return ", ".join(p for p in parts if p)


def profile_view(user: User) -> dict:
    return {
        "name": user.name,
        "onboarded": user.onboarded,
        "address_line": user.address_line,
        "city": user.city,
        "neighbourhood": user.neighbourhood,
        "address": address_text(user),
        "lat": user.lat,
        "lng": user.lng,
        "diet": user.diet,
        "allergens": list(user.allergens),
        "default_budget": user.default_budget,
    }


def _check_diet(diet: str) -> str:
    if diet not in DIETS:
        raise _validation_error(f"Diet must be one of {', '.join(DIETS)}.", "diet")
    return diet


def _check_allergens(allergens) -> list[str]:
    try:
        return normalize_allergens(allergens)
    except ValueError as exc:
        raise _validation_error(str(exc), "allergens") from exc


def _check_budget(budget) -> int:
    # bool is an int subclass; reject it explicitly
    if isinstance(budget, bool) or not isinstance(budget, int) or not 0 < budget <= MAX_BUDGET:
        raise _validation_error(f"Budget must be a whole number between 1 and {MAX_BUDGET}.", "default_budget")
    return budget


def _check_name(name) -> str:
    name = name.strip() if isinstance(name, str) else ""
    if not MIN_NAME_LENGTH <= len(name) <= MAX_NAME_LENGTH:
        raise _validation_error(f"Name must be {MIN_NAME_LENGTH} to {MAX_NAME_LENGTH} characters.", "name")
    return name


def _check_address_line(line) -> str:
    line = line.strip() if isinstance(line, str) else None
    if line is None or len(line) > MAX_ADDRESS_LINE:
        raise _validation_error(f"Address must be at most {MAX_ADDRESS_LINE} characters.", "address_line")
    return line


def _pick_neighbourhood(session: Session, city: str, name: str | None) -> Neighbourhood:
    rows = _city_rows(session, city)
    if name is None:
        return rows[0]  # central first
    for row in rows:
        if row.name == name:
            return row
    raise _validation_error(f"{name!r} is not a neighbourhood of {city}.", "neighbourhood")


def update_profile(
    session: Session, user: User, *, city=None, neighbourhood=None, diet=None, allergens=None, default_budget=None,
    name=None, address_line=None, onboarded=None,
) -> User:
    # Validate everything first so a failure changes nothing.
    new_name = _check_name(name) if name is not None else None
    new_line = _check_address_line(address_line) if address_line is not None else None
    new_diet = _check_diet(diet) if diet is not None else None
    new_allergens = _check_allergens(allergens) if allergens is not None else None
    new_budget = _check_budget(default_budget) if default_budget is not None else None
    place = None
    if city is not None or neighbourhood is not None:
        target_city = city or user.city
        # Changing only the city moves the user to that city's central neighbourhood.
        place = _pick_neighbourhood(session, target_city, neighbourhood)

    if new_name is not None:
        user.name = new_name
    if new_line is not None:
        user.address_line = new_line
    if onboarded:  # one-way: never set back to False
        user.onboarded = True
    if new_diet is not None:
        user.diet = new_diet
    if new_allergens is not None:
        user.allergens = new_allergens
    if new_budget is not None:
        user.default_budget = new_budget
    if place is not None:
        user.city, user.neighbourhood, user.lat, user.lng = place.city, place.name, place.lat, place.lng
    session.commit()
    return user


def create_eval_user(
    session: Session, diet: str, allergens, city: str, budget: int | None = None, clock: Clock | None = None
) -> tuple[User, str]:
    clock = clock or get_clock()
    diet = _check_diet(diet)
    allergens = _check_allergens(allergens or [])
    budget = _check_budget(DEFAULT_BUDGET if budget is None else budget)
    home = _pick_neighbourhood(session, city, None)
    user = User(
        name="Eval user",
        onboarded=True,
        email=f"eval-{secrets.token_hex(8)}@eval.local",
        password_hash=_hasher.hash(secrets.token_urlsafe(32)),  # random, nobody knows it
        city=home.city,
        neighbourhood=home.name,
        lat=home.lat,
        lng=home.lng,
        diet=diet,
        allergens=allergens,
        default_budget=budget,
        is_eval=True,
        created_at=clock.now(),
    )
    session.add(user)
    session.flush()
    token = issue_token(session, user, "eval", clock=clock)
    session.commit()
    return user, token


def delete_expired_eval_users(session: Session, clock: Clock | None = None, days: int = EVAL_USER_DAYS) -> int:
    cutoff = (clock or get_clock()).now() - timedelta(days=days)
    # Compare in Python: SQLite returns naive datetimes.
    old = [u for u in session.scalars(select(User).where(User.is_eval.is_(True))) if _aware(u.created_at) < cutoff]
    for user in old:
        # Carts and orders cascade to their lines/items through the ORM.
        for model in (Cart, Order):
            for row in session.scalars(select(model).where(model.user_id == user.id)):
                session.delete(row)
        convo_ids = select(Conversation.id).where(Conversation.user_id == user.id)
        session.execute(delete(Message).where(Message.conversation_id.in_(convo_ids)))
        session.execute(delete(Conversation).where(Conversation.user_id == user.id))
        session.flush()
        session.execute(delete(Confirmation).where(Confirmation.user_id == user.id))
        session.execute(delete(Token).where(Token.user_id == user.id))
        session.delete(user)
    session.commit()
    return len(old)
