"""Buat user (admin|analyst), atau reset password user yang sudah ada.

Password selalu diminta lewat getpass (min. 12 karakter); tidak ada akun default.

  python scripts/create_user.py --email a@b.co --name "Nama" --role analyst
  python scripts/create_user.py --email a@b.co --reset-password
"""
from __future__ import annotations

import argparse
import getpass
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import get_session_factory, init_db  # noqa: E402

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MIN_LEN = 12


def ask_password() -> str | None:
    password = getpass.getpass(f"Password (min. {MIN_LEN} karakter): ")
    if len(password) < MIN_LEN:
        print(f"Password minimal {MIN_LEN} karakter", file=sys.stderr)
        return None
    if getpass.getpass("Ulangi password: ") != password:
        print("Password tidak sama", file=sys.stderr)
        return None
    return password


def main() -> int:
    p = argparse.ArgumentParser(description="Buat user IDSylox atau reset password")
    p.add_argument("--email", required=True)
    p.add_argument("--name", help="Wajib saat membuat user baru")
    p.add_argument("--role", choices=["admin", "analyst"], help="Wajib saat membuat user baru")
    p.add_argument("--reset-password", action="store_true", help="Ubah password user yang sudah ada")
    args = p.parse_args()

    email = args.email.strip().lower()
    if not EMAIL_RE.match(email):
        print("Email tidak valid", file=sys.stderr)
        return 2
    if not args.reset_password and not (args.name and args.role):
        p.error("--name dan --role wajib saat membuat user baru")

    init_db()
    with get_session_factory()() as db:
        user = db.scalar(select(User).where(User.email == email))
        if args.reset_password:
            if user is None:
                print(f"User {email} tidak ditemukan", file=sys.stderr)
                return 1
            password = ask_password()
            if password is None:
                return 2
            user.password_hash = hash_password(password)
            db.commit()
            print(f"Password {email} diperbarui")
            return 0

        if user is not None:
            print(f"User {email} sudah ada (pakai --reset-password untuk mengganti password)", file=sys.stderr)
            return 1
        password = ask_password()
        if password is None:
            return 2
        db.add(User(email=email, name=args.name.strip(), role=args.role, password_hash=hash_password(password)))
        db.commit()
    print(f"User {email} ({args.role}) dibuat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
