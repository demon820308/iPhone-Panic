"""Runtime configuration for the FastAPI backend."""

from __future__ import annotations

import os
from pathlib import Path

from engine.diagnosis_engine import DiagnosisEngine
from engine.llm_service import DEFAULT_TIMEOUT_SECONDS, LLMService
from server.services.search_service import SearchService

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("IPANIC_DATA_DIR", ROOT / "data"))
DB_PATH = Path(os.getenv("IPANIC_DB_PATH", ROOT / "server" / "app.db"))
PADDLE_OCR_LANG = os.getenv("IPANIC_PADDLE_OCR_LANG", "en")
MAX_IMAGE_SIZE = int(os.getenv("IPANIC_MAX_IMAGE_SIZE", 10 * 1024 * 1024))
MAX_FILE_SIZE = int(os.getenv("IPANIC_MAX_FILE_SIZE", 5 * 1024 * 1024))
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

LLM_ENV_PREFIX = "IPANIC_LLM_"
TAVILY_ENV_PREFIX = "IPANIC_TAVILY_"

_engine: DiagnosisEngine | None = None
_engine_llm_signature: str | None = None


def _env(name: str, default: str = "") -> str:
    return os.getenv(f"{LLM_ENV_PREFIX}{name}", default)


def _tavily_env(name: str, default: str = "") -> str:
    return os.getenv(f"{TAVILY_ENV_PREFIX}{name}", default)


def _env_bool(name: str, default: bool = False) -> bool:
    value = _env(name, "true" if default else "false").strip().lower()
    return value in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    value = _env(name, str(default)).strip()
    try:
        return float(value)
    except ValueError:
        return default


def _db_or_env_setting(key: str, env_name: str, default: str = "", prefix: str = LLM_ENV_PREFIX) -> str:
    from server.database import get_setting

    value = get_setting(key)
    if value is not None and value != "":
        return value
    return os.getenv(f"{prefix}{env_name}", default)


def _llm_signature() -> str:
    """Build a signature string from current LLM and Search settings for cache invalidation."""
    enabled = _db_or_env_setting("llm_enabled", "ENABLED", "false")
    provider = _db_or_env_setting("llm_provider", "PROVIDER", "")
    model = _db_or_env_setting("llm_model", "MODEL", "")
    base_url = _db_or_env_setting("llm_base_url", "BASE_URL", "")
    api_key = _db_or_env_setting("llm_api_key", "API_KEY", "")
    timeout_seconds = _env_float("TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)

    tavily_enabled = _db_or_env_setting("tavily_enabled", "ENABLED", "false", prefix=TAVILY_ENV_PREFIX)
    tavily_key = _db_or_env_setting("tavily_api_key", "API_KEY", "", prefix=TAVILY_ENV_PREFIX)

    return f"{enabled}|{provider}|{model}|{base_url}|{api_key}|{timeout_seconds}|{tavily_enabled}|{tavily_key}"


def get_search_service() -> SearchService | None:
    """Load Search settings from DB/env and return a SearchService, or None if disabled."""
    enabled_setting = _db_or_env_setting("tavily_enabled", "ENABLED", "false", prefix=TAVILY_ENV_PREFIX)
    enabled = enabled_setting.strip().lower() == "true"
    api_key = _db_or_env_setting("tavily_api_key", "API_KEY", "", prefix=TAVILY_ENV_PREFIX).strip()
    
    if not enabled or not api_key:
        return None
        
    return SearchService(api_key=api_key, enabled=enabled)


def get_llm_service() -> LLMService | None:
    """Load LLM settings from DB/env and return an LLMService, or None if disabled."""
    enabled_setting = _db_or_env_setting("llm_enabled", "ENABLED", "false")
    enabled = enabled_setting.strip().lower() == "true"
    if not enabled:
        return None

    api_key = _db_or_env_setting("llm_api_key", "API_KEY", "").strip()
    if not api_key:
        return None

    provider = _db_or_env_setting("llm_provider", "PROVIDER", "deepseek").strip() or "deepseek"
    model = _db_or_env_setting("llm_model", "MODEL", "").strip()
    if not model:
        model = {
            "deepseek": "deepseek-chat",
            "openai": "gpt-4o-mini",
            "qwen": "qwen-plus",
        }.get(provider.lower(), "")
    base_url = _db_or_env_setting("llm_base_url", "BASE_URL", "").strip()
    timeout_seconds = _env_float("TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)

    return LLMService(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout_seconds=timeout_seconds,
        enabled=enabled,
    )


def get_diagnosis_engine() -> DiagnosisEngine:
    global _engine, _engine_llm_signature
    sig = _llm_signature()
    if _engine is not None and _engine_llm_signature == sig:
        return _engine
    llm = get_llm_service()
    search = get_search_service()
    _engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=llm, search_service=search)
    _engine_llm_signature = sig
    return _engine


def invalidate_engine_cache() -> None:
    """Force engine recreation on next call. Called when LLM settings change."""
    global _engine, _engine_llm_signature
    _engine = None
    _engine_llm_signature = None
