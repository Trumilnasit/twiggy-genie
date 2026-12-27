"""Shared REST plumbing: DB session, bearer-token auth, and error-to-JSON mapping."""
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db import get_session
from app.errors import RuleError
from app.models import User
from app.services.auth import resolve_token

log = logging.getLogger(__name__)

STATUS_BY_CODE = {
    "UNAUTHENTICATED": 401,
    "INVALID_CREDENTIALS": 401,
    "NOT_FOUND": 404,
    "VALIDATION_ERROR": 422,
    "UNKNOWN_ALLERGEN": 422,
    "QUANTITY_INVALID": 422,
    "EMAIL_TAKEN": 409,
    "RATE_LIMITED": 429,
}
DEFAULT_STATUS = 409  # any other rule error is a state conflict


def get_db(session: Session = Depends(get_session)) -> Session:
    return session


def current_user(request: Request, session: Session = Depends(get_db)) -> User:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    return resolve_token(session, token.strip() if scheme.lower() == "bearer" else None)


def error_body(code: str, message: str, details: dict | None = None, hint: str = "") -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}, "hint": hint}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RuleError)
    async def rule_error(_: Request, exc: RuleError) -> JSONResponse:
        status = STATUS_BY_CODE.get(exc.code, DEFAULT_STATUS)
        headers = {"WWW-Authenticate": "Bearer"} if status == 401 and exc.code == "UNAUTHENTICATED" else None
        return JSONResponse(error_body(exc.code, exc.message, exc.details, exc.hint), status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [{"field": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]} for e in exc.errors()]
        return JSONResponse(
            error_body("VALIDATION_ERROR", "Request is not valid.", {"errors": fields, "field": fields[0]["field"]}), 422
        )

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error", exc_info=exc)  # details stay in the log, never in the response
        return JSONResponse(error_body("INTERNAL_ERROR", "Something went wrong."), 500)
