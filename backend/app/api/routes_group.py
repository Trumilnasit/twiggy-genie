"""REST routes for group orders. Thin wrappers: all rules live in services.group_orders."""
from typing import Annotated
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.api.deps import current_user, get_db
from app.models import User
from app.services import group_orders

router = APIRouter(prefix="/api/groups")


class StartBody(BaseModel):
    restaurant_id: str | None = Field(None, max_length=16)


class JoinBody(BaseModel):
    invite_code: str = Field(max_length=64)


class ItemBody(BaseModel):
    dish_id: str = Field(max_length=16)
    quantity: int = 1
    mode: str = "add"


class PlaceBody(BaseModel):
    confirmation_id: str | None = Field(None, max_length=64)
    acknowledge_warnings: list[Annotated[str, Field(max_length=30)]] = Field([], max_length=5)


@router.post("")
def start_group(body: StartBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.start_group(session, user, body.restaurant_id)


# Public on purpose: the join page shows who invited you before you sign in. Only a first name and restaurant.
@router.get("/invite/{code}")
def invite_info(code: str, session: Session = Depends(get_db)) -> dict:
    return group_orders.invite_info(session, code)


@router.post("/join")
def join_group(body: JoinBody, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.join_group(session, user, body.invite_code)


@router.get("/{group_id}")
def get_group(group_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.get_group(session, user, group_id)


@router.get("/{group_id}/menu")
def group_menu(group_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.group_menu_dishes(session, user, group_id)


@router.post("/{group_id}/items")
def set_item(group_id: str, body: ItemBody, user: User = Depends(current_user),
             session: Session = Depends(get_db)) -> dict:
    return group_orders.set_item(session, user, group_id, body.dish_id, body.quantity, body.mode)


@router.delete("/{group_id}/members/{member_id}/items/{dish_id}")
def remove_item(group_id: str, member_id: str, dish_id: str, user: User = Depends(current_user),
                session: Session = Depends(get_db)) -> dict:
    return group_orders.remove_item(session, user, group_id, member_id, dish_id)


@router.delete("/{group_id}/members/{member_id}")
def remove_member(group_id: str, member_id: str, user: User = Depends(current_user),
                  session: Session = Depends(get_db)) -> dict:
    return group_orders.remove_member(session, user, group_id, member_id)


@router.post("/{group_id}/checkout")
def checkout(group_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.checkout(session, user, group_id)


@router.post("/{group_id}/reopen")
def reopen(group_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.reopen(session, user, group_id)


@router.post("/{group_id}/place")
def place(group_id: str, body: PlaceBody, user: User = Depends(current_user),
          session: Session = Depends(get_db)) -> dict:
    return group_orders.place(session, user, group_id, body.confirmation_id, body.acknowledge_warnings)


@router.post("/{group_id}/cancel")
def cancel(group_id: str, user: User = Depends(current_user), session: Session = Depends(get_db)) -> dict:
    return group_orders.cancel(session, user, group_id)
