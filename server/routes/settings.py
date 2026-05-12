"""LLM settings management endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ..config import invalidate_engine_cache
from ..database import get_setting, set_setting
from ..helpers import api_error
from ..models import (
    LLMSettingsRequest,
    LLMSettingsResponse,
    TavilySettingsRequest,
    TavilySettingsResponse,
)

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])

VALID_PROVIDERS = {"deepseek", "openai", "qwen", "custom"}


@router.get("/llm", response_model=LLMSettingsResponse)
def get_llm_settings() -> LLMSettingsResponse:
    provider = get_setting("llm_provider") or "deepseek"
    model = get_setting("llm_model") or ""
    base_url = get_setting("llm_base_url") or ""
    enabled = get_setting("llm_enabled") == "true"
    api_key = get_setting("llm_api_key") or ""

    if api_key:
        masked = api_key[:4] + "****" + api_key[-4:] if len(api_key) > 8 else "****"
    else:
        masked = ""

    return LLMSettingsResponse(
        provider=provider,
        model=model,
        base_url=base_url,
        enabled=enabled,
        api_key_masked=masked,
    )


@router.put("/llm", response_model=LLMSettingsResponse)
def update_llm_settings(req: LLMSettingsRequest) -> LLMSettingsResponse:
    if req.provider not in VALID_PROVIDERS:
        raise api_error(400, "INVALID_PROVIDER", f"Provider must be one of: {', '.join(VALID_PROVIDERS)}")

    set_setting("llm_provider", req.provider)
    set_setting("llm_api_key", req.api_key)
    set_setting("llm_model", req.model)
    set_setting("llm_base_url", req.base_url)
    set_setting("llm_enabled", "true" if req.enabled else "false")
    invalidate_engine_cache()

    masked = req.api_key[:4] + "****" + req.api_key[-4:] if len(req.api_key) > 8 else "****"
    return LLMSettingsResponse(
        provider=req.provider,
        model=req.model,
        base_url=req.base_url,
        enabled=req.enabled,
        api_key_masked=masked,
    )


@router.delete("/llm")
def disable_llm() -> dict[str, str]:
    set_setting("llm_enabled", "false")
    invalidate_engine_cache()
    return {"status": "ok", "message": "LLM disabled"}


@router.get("/tavily", response_model=TavilySettingsResponse)
def get_tavily_settings() -> TavilySettingsResponse:
    enabled = get_setting("tavily_enabled") == "true"
    api_key = get_setting("tavily_api_key") or ""

    if api_key:
        masked = api_key[:4] + "****" + api_key[-4:] if len(api_key) > 8 else "****"
    else:
        masked = ""

    return TavilySettingsResponse(
        enabled=enabled,
        api_key_masked=masked,
    )


@router.put("/tavily", response_model=TavilySettingsResponse)
def update_tavily_settings(req: TavilySettingsRequest) -> TavilySettingsResponse:
    set_setting("tavily_api_key", req.api_key)
    set_setting("tavily_enabled", "true" if req.enabled else "false")
    invalidate_engine_cache()

    masked = req.api_key[:4] + "****" + req.api_key[-4:] if len(req.api_key) > 8 else "****"
    return TavilySettingsResponse(
        enabled=req.enabled,
        api_key_masked=masked,
    )
