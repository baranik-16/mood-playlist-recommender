"""Database migration helper supporting fresh databases and pre-Alembic dev upgrades.

Usage (from backend/ or project root):
    python backend/scripts/migrate.py
    python backend/scripts/migrate.py --url postgresql+psycopg://...
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import normalize_database_url, settings  # noqa: E402


def run_migrations(database_url: str | None = None) -> str:
    url = normalize_database_url(database_url or settings.resolved_database_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", url)

    engine = create_engine(url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
    finally:
        engine.dispose()

    # If upgrading an existing pre-Alembic v0.4/v0.5 database that already has
    # core tables but no alembic_version table, stamp 0001 non-destructively
    # before applying 0002+ upgrades.
    if "alembic_version" not in tables and "users" in tables and "track_catalog" in tables:
        if "user_taste_profiles" in tables:
            command.stamp(alembic_cfg, "0001_initial_schema")
        else:
            # v0.4 database without user_taste_profiles: create missing table first
            from app.models.entities import UserTasteProfileState

            engine_v4 = create_engine(url, pool_pre_ping=True)
            try:
                UserTasteProfileState.__table__.create(bind=engine_v4, checkfirst=True)
            finally:
                engine_v4.dispose()
            command.stamp(alembic_cfg, "0001_initial_schema")

    command.upgrade(alembic_cfg, "head")
    return url


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Alembic database migrations safely.")
    parser.add_argument("--url", default=None, help="Optional database URL override")
    args = parser.parse_args()
    url = run_migrations(args.url)
    safe_url = url.split("@")[-1] if "@" in url else url
    print(f"Database migrations up to date ({safe_url}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
