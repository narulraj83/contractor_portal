"""Initialise the database: run Alembic migrations, seed reference data and (optionally)
sample development data.

    python scripts/init_db.py              # migrations + reference data
    python scripts/init_db.py --sample     # ... plus fictional sample data
    python scripts/init_db.py --reset --sample   # delete the SQLite file first (development only)
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", action="store_true", help="load fictional sample data")
    parser.add_argument("--reset", action="store_true", help="delete the SQLite database first")
    args = parser.parse_args()

    from alembic import command
    from alembic.config import Config

    from app.core.config import get_settings

    settings = get_settings()
    settings.validate_runtime()
    url = settings.database_url
    if args.reset:
        if settings.is_production or not url.startswith("sqlite:///"):
            print("--reset is only allowed for a development SQLite database.")
            return 1
        db_file = Path(url.replace("sqlite:///", "", 1))
        for f in (db_file, Path(f"{db_file}-wal"), Path(f"{db_file}-shm")):
            f.unlink(missing_ok=True)
        print(f"Deleted {db_file}")
    if url.startswith("sqlite:///"):
        Path(url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)

    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    print("Database schema is up to date.")

    from app.db.seed_reference import seed_reference
    from app.db.session import SessionLocal, get_engine

    get_engine()
    db = SessionLocal()
    try:
        seed_reference(db)
        print("Reference data (roles, permissions, document categories, lookups) seeded.")
        if args.sample:
            from app.db.seed_sample import seed_sample

            password = os.environ.get("SEED_USER_PASSWORD") or _env_file_value("SEED_USER_PASSWORD")
            generated = not password
            password = password or secrets.token_urlsafe(9) + "7a"
            result = seed_sample(db, password)
            print(f"Sample data: {result}")
            if "skipped" not in result:
                print("\nSample users (all share one password):")
                for u in ("clms.admin", "clms.approver", "compliance", "clms.viewer", "lakshmi.admin", "lakshmi.hr",
                          "lakshmi.docs", "metro.admin", "greenleaf.admin", "apex.admin", "coastal.admin"):
                    print(f"  {u}")
                if generated:
                    print(f"\nGenerated password (shown once, not stored): {password}")
                else:
                    print("\nPassword: the SEED_USER_PASSWORD value from your environment / .env")
    finally:
        db.close()
    return 0


def _env_file_value(key: str) -> str | None:
    env = ROOT / ".env"
    if not env.exists():
        return None
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip() or None
    return None


if __name__ == "__main__":
    sys.exit(main())
