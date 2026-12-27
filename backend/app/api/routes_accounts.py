"""REST routes for accounts, profile, personal tokens and the eval token."""
from fastapi import APIRouter, Depends, Request
from typing import Annotated
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.errors import RuleError
from app.models import Token, User
from app.rate_limit import RateLimiter
from app.services import auth, profile

router = APIRouter(prefix="/api")

auth_limiter = RateLimiter(limit=20)
eval_limiter = RateLimiter(limit=60)


def _limit(limiter: RateLimiter, request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    if not limiter.allow(ip):
        raise RuleError(
            "RATE_LIMITED", "Too many requests.", {"retry_after_seconds": limiter.retry_after(ip)}, "Wait and retry."
        )


def limit_auth(request: Request) -> None:
    _limit(auth_limiter, request)


def limit_eval(request: Request) -> None:
    _limit(eval_limiter, request)


Name = Annotated[str, Field(max_length=60)]
Allergens = Annotated[list[Annotated[str, Field(max_length=40)]], Field(max_length=20)]
Budget = Annotated[int, Field(ge=1, le=100000)]


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class SignupBody(Credentials):
    name: str = Field(max_length=200)
    confirm_password: str = Field(max_length=256)
    city: Name | None = None


class ProfileBody(BaseModel):
    city: Name | None = None
    neighbourhood: Name | None = None
    diet: str | None = Field(None, max_length=60)
    allergens: Allergens | None = None
    default_budget: Budget | None = None
    name: str | None = Field(None, max_length=200)
    address_line: str | None = Field(None, max_length=400)
    onboarded: bool | None = None


class EvalTokenBody(BaseModel):
    diet: str = Field(max_length=60)
    allergens: Allergens = []
    city: Name
    budget: Budget | None = None


def _user_view(user: User) -> dict:
    return {"id": user.id, "email": user.email, "is_eval": user.is_eval, **profile.profile_view(user)}


@router.post("/auth/signup", dependencies=[Depends(limit_auth)])
def signup(body: SignupBody, session: Session = Depends(get_db)) -> dict:
    user, token = auth.signup(session, body.name, body.email, body.password, body.confirm_password)
    if body.city is not None:
        user = profile.update_profile(session, user, city=body.city)
    return {"token": token, "user": _user_view(user)}


@router.post("/auth/login", dependencies=[Depends(limit_auth)])
def login(body: Credentials, session: Session = Depends(get_db)) -> dict:
    user, token = auth.login(session, body.email, body.password)
    return {"token": token, "user": _user_view(user)}


@router.post("/eval/token", dependencies=[Depends(limit_eval)])
def eval_token(body: EvalTokenBody, session: Session = Depends(get_db)) -> dict:
    _, token = profile.create_eval_user(session, body.diet, body.allergens, body.city, body.budget)
    return {"token": token}


@router.get("/neighbourhoods")
def neighbourhoods(city: str, session: Session = Depends(get_db)) -> dict:
    return {"city": city, "neighbourhoods": profile.neighbourhoods_for_city(session, city)}


@router.get("/profile")
def get_profile(user: User = Depends(current_user)) -> dict:
    return profile.profile_view(user)


@router.put("/profile")
def put_profile(body: ProfileBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return profile.profile_view(profile.update_profile(session, user, **body.model_dump()))


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return _user_view(user)


@router.post("/tokens")
def create_personal_token(user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    raw = auth.issue_token(session, user, "personal")
    session.commit()
    row = session.query(Token).filter_by(token_hash=auth._hash_token(raw)).one()
    return {"id": row.id, "token": raw, "expires_at": row.expires_at}


@router.get("/tokens")
def list_tokens(user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return {"tokens": auth.list_personal_tokens(session, user)}


@router.delete("/tokens/{token_id}")
def delete_token(token_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    auth.revoke_token(session, user, token_id)
    return {"revoked": True}
