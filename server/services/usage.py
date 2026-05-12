"""Usage limit control for diagnosis endpoints."""

from __future__ import annotations

from datetime import date

from ..database import get_usage_info, increment_daily_usage, is_future_datetime

USAGE_LIMITS: dict[str | None, int] = {
    None: 3,        # guest (no auth token)
    "user": 10,     # registered user
    "vip": 999999,  # VIP (effectively unlimited)
    "admin": 999999,
}


def get_user_role(user: dict | None) -> str | None:
    if not user:
        return None
    try:
        return user["role"]
    except (KeyError, TypeError, IndexError):
        return None


def get_limit(user: dict | None) -> int:
    role = get_user_role(user)
    vip_expires_at = None
    if user:
        try:
            vip_expires_at = user["vip_expires_at"]
        except (KeyError, TypeError, IndexError):
            vip_expires_at = None
    if role == "vip" and vip_expires_at and not is_future_datetime(vip_expires_at):
        role = "user"
    return USAGE_LIMITS.get(role, USAGE_LIMITS[None])


def check_usage(user: dict | None) -> tuple[bool, int, int]:
    """Check if user can make another diagnosis.

    Returns (allowed, used_count, daily_limit).
    Guests always allowed up to 3 (no DB tracking).
    """
    limit = get_limit(user)
    if user is None:
        # Guest: we can't track server-side without a user record.
        # The frontend tracks guest usage in localStorage.
        return True, 0, limit

    today = date.today().isoformat()
    used, _ = get_usage_info(user["id"], today)
    return used < limit, used, limit


def record_usage(user: dict | None) -> None:
    """Increment usage counter after a successful diagnosis."""
    if user is None:
        return
    today = date.today().isoformat()
    increment_daily_usage(user["id"], today)
