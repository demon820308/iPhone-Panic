"""Authentication middleware for FastAPI dependency injection."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request

from ..database import get_user_by_token, is_future_datetime


async def _extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None


async def get_current_user(request: Request) -> dict | None:
    """Return user dict if a valid auth token is present, else None."""
    token = await _extract_token(request)
    if not token:
        return None
    row = get_user_by_token(token)
    if not row:
        return None
    return _row_to_user(row)


async def require_user(request: Request) -> dict:
    """Require a logged-in user; raise 401 otherwise."""
    user = await get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "AUTH_REQUIRED", "message": "Login required"}},
        )
    return user


async def require_vip(request: Request) -> dict:
    """Require VIP or admin role; raise 403 otherwise."""
    user = await require_user(request)
    if user["role"] not in ("vip", "admin"):
        raise HTTPException(
            status_code=403,
            detail={"error": {"code": "VIP_REQUIRED", "message": "VIP membership required"}},
        )
    return user


async def require_admin(request: Request) -> dict:
    """Require admin role; raise 403 otherwise."""
    user = await require_user(request)
    if user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={"error": {"code": "ADMIN_REQUIRED", "message": "Admin access required"}},
        )
    return user


def _row_to_user(row) -> dict:
    role = row["role"]
    vip_expires_at = row["vip_expires_at"]
    if role == "vip" and vip_expires_at and not is_future_datetime(vip_expires_at):
        role = "user"
    return {
        "id": row["id"],
        "phone": row["phone"],
        "nickname": row["nickname"],
        "avatar_url": row["avatar_url"],
        "role": role,
        "vip_expires_at": vip_expires_at,
        "daily_usage_count": row["daily_usage_count"],
        "last_usage_date": row["last_usage_date"],
    }
