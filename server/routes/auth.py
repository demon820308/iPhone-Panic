"""Authentication API endpoints - phone + verification code login."""

from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request

from ..database import (
    create_user,
    delete_user_token,
    delete_verify_code,
    get_usage_info,
    get_user_by_id,
    get_user_by_phone,
    get_verify_code,
    increment_verify_attempts,
    is_future_datetime,
    save_user_token,
    save_verify_code,
    update_user,
    update_user_login,
)
from ..helpers import api_error
from ..middleware.auth import get_current_user, require_user
from ..models import (
    LoginRequest,
    LoginResponse,
    SendCodeRequest,
    UpdateProfileRequest,
    UserResponse,
)
from ..services.usage import get_limit

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

TOKEN_TTL_DAYS = 7
MAX_VERIFY_ATTEMPTS = 5


def _mask_phone(phone: str) -> str:
    if len(phone) >= 7:
        return phone[:3] + "****" + phone[-4:]
    return "****"


def _is_expired(expires_at: str | None) -> bool:
    return not is_future_datetime(expires_at)


def _is_vip_active(vip_expires_at: str | None) -> bool:
    return is_future_datetime(vip_expires_at)


def _build_user_response(user_row, daily_remaining: int) -> UserResponse:
    role = user_row["role"]
    vip_expires = user_row["vip_expires_at"]
    if role == "vip" and vip_expires and not _is_vip_active(vip_expires):
        role = "user"
    return UserResponse(
        id=user_row["id"],
        phone=_mask_phone(user_row["phone"]),
        nickname=user_row["nickname"] or "",
        avatar_url=user_row["avatar_url"] or "",
        role=role,
        vip_expires_at=vip_expires,
        daily_remaining=daily_remaining,
    )


@router.post("/send-code")
def send_code(req: SendCodeRequest) -> dict:
    phone = req.phone
    existing = get_verify_code(phone)
    if existing and not _is_expired(existing["expires_at"]):
        if existing["attempts"] >= MAX_VERIFY_ATTEMPTS:
            raise api_error(429, "TOO_MANY_ATTEMPTS", "Too many attempts, please try again later")
        code = existing["code"]
    else:
        code = f"{random.randint(0, 999999):06d}"
        expires_at = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
        save_verify_code(phone, code, expires_at)

    print(f"[MOCK SMS] {phone}: {code}")
    return {"status": "ok", "message": "验证码已发送"}


@router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest) -> LoginResponse:
    phone = req.phone
    code = req.code

    verify = get_verify_code(phone)
    if not verify:
        raise api_error(400, "CODE_NOT_SENT", "请先获取验证码")

    if _is_expired(verify["expires_at"]):
        delete_verify_code(phone)
        raise api_error(400, "CODE_EXPIRED", "验证码已过期，请重新获取")

    if verify["attempts"] >= MAX_VERIFY_ATTEMPTS:
        delete_verify_code(phone)
        raise api_error(429, "TOO_MANY_ATTEMPTS", "尝试次数过多")

    increment_verify_attempts(phone)

    if verify["code"] != code:
        raise api_error(400, "INVALID_CODE", "验证码错误")

    delete_verify_code(phone)

    user_row = get_user_by_phone(phone)
    if not user_row:
        user_id = create_user(phone)
        user_row = get_user_by_id(user_id)

    update_user_login(user_row["id"])

    token = uuid.uuid4().hex
    expires_at = (datetime.now(UTC) + timedelta(days=TOKEN_TTL_DAYS)).isoformat()
    save_user_token(token, user_row["id"], expires_at)

    today = datetime.now(UTC).date().isoformat()
    used, _ = get_usage_info(user_row["id"], today)
    limit = get_limit(user_row)
    remaining = max(0, limit - used)

    return LoginResponse(
        token=token,
        user=_build_user_response(user_row, remaining),
    )


@router.post("/logout")
async def logout(request: Request, user: dict = Depends(require_user)) -> dict:
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        delete_user_token(auth_header[7:].strip())
    return {"status": "ok"}


@router.get("/logout")
async def logout_get(token: str | None = None, user: dict = Depends(require_user)) -> dict:
    if token:
        delete_user_token(token)
    return {"status": "ok"}


@router.get("/me", response_model=UserResponse)
async def get_me(user: dict = Depends(require_user)) -> UserResponse:
    today = datetime.now(UTC).date().isoformat()
    used, _ = get_usage_info(user["id"], today)
    limit = get_limit(user)
    remaining = max(0, limit - used)
    return _build_user_response(
        {
            **user,
            "nickname": user["nickname"],
            "avatar_url": user["avatar_url"],
        },
        remaining,
    )


@router.put("/me", response_model=UserResponse)
async def update_me(
    req: UpdateProfileRequest,
    user: dict = Depends(require_user),
) -> UserResponse:
    payload: dict = {}
    if req.nickname is not None:
        payload["nickname"] = req.nickname
    if req.avatar_url is not None:
        payload["avatar_url"] = req.avatar_url
    if payload:
        update_user(user["id"], payload)

    updated = get_user_by_id(user["id"])
    today = datetime.now(UTC).date().isoformat()
    used, _ = get_usage_info(updated["id"], today)
    limit = get_limit(updated)
    remaining = max(0, limit - used)
    return _build_user_response(updated, remaining)
