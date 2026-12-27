from contextlib import asynccontextmanager

import logging
from pathlib import Path
from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import error_body, register_error_handlers
from app.api.mcp_server import mcp, mount_mcp
from app.api.routes_accounts import router as accounts_router
from app.api.routes_chat import router as chat_router
from app.api.routes_events import router as events_router
from app.api.routes_commerce import router as commerce_router
from app.api.routes_group import router as group_router
from app.db import SessionLocal, ensure_schema, get_session
from app.config import get_settings
from app.llm.config import load_models
from app.llm.router import LLMRouter
from app.models import create_tables
from app.seed import SeedError, load_seed
from app.services.profile import delete_expired_eval_users


log = logging.getLogger(__name__)


def build_router() -> LLMRouter:
    """One shared router. A missing or invalid models file leaves it empty instead of stopping startup."""
    try:
        models = load_models()
    except Exception as exc:
        log.warning("No model chain loaded: %s", exc)
        models = []
    return LLMRouter(models)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.router = build_router()
    create_tables()
    ensure_schema()
    with SessionLocal() as session:
        try:
            load_seed(session)
        except SeedError as exc:
            raise RuntimeError(f"Startup stopped, seed data invalid: {exc}") from exc
        delete_expired_eval_users(session)
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
register_error_handlers(app)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'"
    ),
}


app.include_router(accounts_router)
app.include_router(events_router)
app.include_router(chat_router)
app.include_router(commerce_router)
app.include_router(group_router)
mount_mcp(app)
# Registered after mount_mcp on purpose: the last middleware added runs first, so the headers also reach the
# 401 that the /mcp bearer-auth middleware returns on its own.
HSTS = "max-age=31536000; includeSubDomains"


@app.middleware("http")
async def security_headers(request: Request, call_next):
    # Only adds response headers, so streaming bodies (SSE, /mcp) pass through untouched.
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.headers.get("x-forwarded-proto", request.url.scheme) == "https":  # behind Render's proxy
        response.headers.setdefault("Strict-Transport-Security", HSTS)
    return response




@app.get("/health")
def health(request: Request, session: Session = Depends(get_session)) -> dict:
    try:
        session.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "down"
    return {
        "status": "ok",
        "database": database,
        "simulator_mode": get_settings().simulator_mode,
        "app_env": get_settings().app_env,
        "expose_raw_descriptions": get_settings().expose_raw_descriptions,
        "models": request.app.state.router.status(),
    }


# The production image copies the built web app here; in development the folder is absent.
STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.is_dir():
    class Assets(StaticFiles):
        """Unknown files get the API's JSON error shape instead of the default plain-text 404."""
        async def get_response(self, path, scope):
            try:
                response = await super().get_response(path, scope)
            except StarletteHTTPException as exc:
                if exc.status_code != 404:
                    raise
                return JSONResponse(error_body("NOT_FOUND", "File not found."), status_code=404)
            if response.status_code == 404:
                return JSONResponse(error_body("NOT_FOUND", "File not found."), status_code=404)
            return response

    app.mount("/assets", Assets(directory=STATIC_DIR / "assets"), name="assets")

    # Registered last so /api, /mcp and /health always win. Unknown paths get the SPA shell.
    @app.get("/{path:path}", include_in_schema=False)
    def spa_fallback(path: str):
        if path == "api" or path.startswith("api/"):
            return JSONResponse(error_body("NOT_FOUND", "Unknown API path."), status_code=404)
        candidate = (STATIC_DIR / path).resolve()
        if path and candidate.is_file() and STATIC_DIR in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
