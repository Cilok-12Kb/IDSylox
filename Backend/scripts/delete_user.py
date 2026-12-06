"""Hapus user berdasarkan email.

  python scripts/delete_user.py --email a@b.co
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.models import User  # noqa: E402
from app.db.session import get_session_factory, init_db  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description="Hapus user IDSylox")
    p.add_argument("--email", required=True)
    args = p.parse_args()

    email = args.email.strip().lower()
    init_db()
    with get_session_factory()() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print(f"User {email} tidak ditemukan", file=sys.stderr)
            return 1
        db.delete(user)
        db.commit()
    print(f"User {email} dihapus")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
