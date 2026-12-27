"""Loads the ordered model chain from models.yaml. API keys come from the environment only."""
import os
import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from app.config import REPO_ROOT, get_settings


class ModelSpec(BaseModel):
    name: str
    provider: str = "openai_compatible"
    base_url: str
    model: str
    api_key_env: str | None = None
    timeout_s: float = 30
    native_tools: bool = False
    price_input_per_mtok: float = 0
    price_output_per_mtok: float = 0
    stream_usage: bool = True  # send stream_options.include_usage; off for servers that may reject it
    extra: dict = Field(default_factory=dict)  # extra request params, e.g. to switch thinking off


def load_models(path: str | Path | None = None) -> list[ModelSpec]:
    """File order is priority order. Every model must support native tool calling."""
    path = Path(path or get_settings().models_config)
    if not path.is_absolute():
        path = REPO_ROOT / path
    # ${NAME:-default} in the file is replaced by the environment variable NAME, or by the default.
    text = re.sub(r"\$\{(\w+):-([^}]*)\}", lambda m: os.environ.get(m[1], m[2]), path.read_text())
    entries = (yaml.safe_load(text) or {}).get("models") or []
    specs = [ModelSpec(**entry) for entry in entries]
    for spec in specs:
        if spec.provider != "openai_compatible":
            raise ValueError(f"Model '{spec.name}': unsupported provider '{spec.provider}'")
        if not spec.native_tools:
            raise ValueError(f"Model '{spec.name}' must set native_tools: true (no prompted-JSON fallback)")
    return specs


def api_key(spec: ModelSpec) -> str | None:
    return os.environ.get(spec.api_key_env) if spec.api_key_env else None


def available(spec: ModelSpec) -> bool:
    """A model needing a key is skipped (not an error) when the variable is unset or empty."""
    return spec.api_key_env is None or bool(api_key(spec))
