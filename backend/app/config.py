import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All runtime configuration, read from environment variables (or .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./twiggy.db"
    app_env: str = "development"
    app_base_url: str = "http://localhost:8000"
    mcp_internal_url: str = ""  # where the agent reaches this app's own /mcp; empty = http://127.0.0.1:$PORT
    simulator_mode: Literal["demo", "realistic"] = "demo"

    token_ttl_days: int = 7
    confirmation_ttl_seconds: int = 600
    rate_limit_per_minute: int = 60

    # ETA = prep + haversine_km * road_factor / speed_kmph * 60 + handoff_minutes
    road_factor: float = 1.3
    speed_kmph: float = 25
    handoff_minutes: int = 5
    delivery_radius_km: float = 15

    max_cart_line_quantity: int = 20
    high_value_threshold: int = 2000

    models_config: str = "models.yaml"
    data_dir: Path = REPO_ROOT / "data"
    expose_raw_descriptions: bool = False
    weather_enabled: bool = False  # live Open-Meteo lookup for suggestions; off means season only

    @model_validator(mode="after")
    def _normalize_deployment(self) -> "Settings":
        # Neon and Render give postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg driver name.
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                self.database_url = "postgresql+psycopg://" + self.database_url[len(prefix):]
        if not self.mcp_internal_url:
            self.mcp_internal_url = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
        return self

    @model_validator(mode="after")
    def _no_raw_descriptions_in_production(self) -> "Settings":
        if self.app_env == "production" and self.expose_raw_descriptions:
            raise ValueError("EXPOSE_RAW_DESCRIPTIONS must be false when APP_ENV=production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
