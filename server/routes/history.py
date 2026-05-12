"""History API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query

from ..database import list_diagnoses
from ..helpers import api_error
from ..middleware.auth import get_current_user
from ..models import HistoryItem, HistoryResponse

router = APIRouter(prefix="/api/v1", tags=["history"])


@router.get("/history", response_model=HistoryResponse)
def get_history(
    user_token: str | None = Query(None, description="User token used to scope history records"),
    x_user_token: str | None = Header(None, alias="X-User-Token"),
    device_model: str | None = Query(None),
    category: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: dict | None = Depends(get_current_user),
) -> HistoryResponse:
    # Prefer authenticated user_id, fall back to X-User-Token
    if user:
        total, rows = list_diagnoses(
            "",
            device_model,
            category,
            limit,
            offset,
            user_id=user["id"],
            fallback_user_token=(x_user_token or user_token or "").strip() or None,
        )
    else:
        resolved_user_token = (x_user_token or user_token or "").strip()
        if not resolved_user_token:
            raise api_error(401, "AUTH_REQUIRED", "User token is required")
        total, rows = list_diagnoses(resolved_user_token, device_model, category, limit, offset)

    items = [
        HistoryItem(
            id=row["id"],
            created_at=row["created_at"],
            input_type=row["input_type"],
            device_model=row["device_model"],
            ios_version=row["ios_version"],
            category=row["category"] or "",
            primary_suspect=row["primary_suspect"] or "",
            confidence_score=row["confidence_score"] or 0,
            confidence_label=row["confidence_label"] or "",
            evidence_level=row["evidence_level"] or "",
        )
        for row in rows
    ]
    return HistoryResponse(total=total, limit=limit, offset=offset, items=items)
