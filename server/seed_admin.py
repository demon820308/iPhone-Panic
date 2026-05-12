"""CLI helper to create or promote an admin user."""

from __future__ import annotations

import argparse

from .database import create_user, get_user_by_phone, init_database, update_user


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote an admin user")
    parser.add_argument("phone", help="Phone number to promote to admin")
    args = parser.parse_args()

    init_database()
    user = get_user_by_phone(args.phone)
    if user:
        user_id = user["id"]
        update_user(user_id, {"role": "admin", "vip_expires_at": None})
        print(f"Promoted existing user {args.phone} to admin")
    else:
        user_id = create_user(args.phone)
        update_user(user_id, {"role": "admin", "vip_expires_at": None})
        print(f"Created admin user {args.phone}")
    print(user_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
