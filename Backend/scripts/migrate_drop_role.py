"""Buang kolom users.role dari database yang ada (idempoten). Data user & password hash tetap.

  python scripts/migrate_drop_role.py

Backup dibuat otomatis (<db>.bak-before-drop-role) bila database berupa file SQLite.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect

from app.core.config import get_settings
from app.db.migrate import drop_user_role
from app.db.session import get_engine


def main() -> int:
    engine = get_engine()
    insp = inspect(engine)
    if "users" not in insp.get_table_names() or "role" not in {
        c["name"] for c in insp.get_columns("users")
    }:
        print("Tidak ada kolom users.role; tidak ada yang perlu dimigrasi")
        return 0
    url = get_settings().sqlalchemy_url
    if url.startswith("sqlite:///") and ":memory:" not in url:
        src = Path(url[len("sqlite:///") :])
        backup = src.with_name(src.name + ".bak-before-drop-role")
        shutil.copy2(src, backup)
        print(f"Backup: {backup}")
    drop_user_role(engine)
    print("Kolom users.role dibuang")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
