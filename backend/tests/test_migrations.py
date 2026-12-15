from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _load_run_migrations():
    spec = importlib.util.spec_from_file_location("backend_migrate", BACKEND_DIR / "scripts" / "migrate.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_migrations


run_migrations = _load_run_migrations()


def _alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_alembic_upgrade_and_downgrade_on_fresh_database(tmp_path):
    db_file = tmp_path / "fresh_alembic.db"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_config(url)

    command.upgrade(cfg, "head")

    engine = create_engine(url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        expected_tables = {
            "users",
            "mood_sessions",
            "recommendation_logs",
            "recommendation_items",
            "feedback",
            "user_taste_profiles",
            "spotify_connections",
            "spotify_track_resolutions",
            "track_catalog",
            "alembic_version",
        }
        assert expected_tables.issubset(tables)

        catalog_indexes = {idx["name"] for idx in inspector.get_indexes("track_catalog")}
        assert "ix_track_catalog_lang_val_eng" in catalog_indexes
        assert "ix_track_catalog_val_eng" in catalog_indexes

        feedback_uqs = {uc["name"] for uc in inspector.get_unique_constraints("feedback")}
        assert "uq_feedback_user_item_action" in feedback_uqs

        user_cols = {col["name"] for col in inspector.get_columns("users")}
        assert "updated_at" in user_cols
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_engine(url)
    try:
        remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert remaining == set()
    finally:
        engine.dispose()

    command.upgrade(cfg, "head")


def test_migrate_helper_upgrades_legacy_v05_database_without_data_loss(tmp_path):
    db_file = tmp_path / "legacy_v05.db"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_config(url)

    # Simulate pre-Alembic v0.5 schema: apply 0001 then drop alembic_version.
    command.upgrade(cfg, "0001_initial_schema")
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE alembic_version"))
            conn.execute(
                text(
                    """
                    INSERT INTO users (id, email, display_name, password_hash, preferred_genres, preferred_languages, exploration_default, is_active, created_at)
                    VALUES ('u1', 'legacy@example.com', 'Legacy', 'hash', '[]', '["tamil"]', 0.35, 1, '2026-09-17 00:00:00')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO mood_sessions (id, user_id, text_input, context, transition_intent, source_valence, source_arousal, target_valence, target_arousal, emotions, model_version, created_at)
                    VALUES ('s1', 'u1', 'calm', 'relaxing', 'calm', 0.5, 0.3, 0.6, 0.2, '[]', 'v05', '2026-09-17 00:00:00')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO recommendation_logs (id, mood_session_id, exploration, requested_count, algorithm_version, created_at)
                    VALUES ('r1', 's1', 0.4, 12, 'v05', '2026-09-17 00:00:00')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO recommendation_items (id, recommendation_id, track_id, track_name, artist_name, rank, final_score, score_breakdown, explanation)
                    VALUES ('i1', 'r1', 't1', 'Song', 'Artist', 1, 0.9, '{}', 'test')
                    """
                )
            )
            # Duplicate feedback rows that must be deduplicated cleanly on upgrade
            conn.execute(
                text(
                    """
                    INSERT INTO feedback (id, user_id, recommendation_item_id, action, value, created_at)
                    VALUES
                        ('f1', 'u1', 'i1', 'like', NULL, '2026-09-17 00:00:00'),
                        ('f2', 'u1', 'i1', 'like', NULL, '2026-09-17 00:01:00')
                    """
                )
            )
    finally:
        engine.dispose()

    run_migrations(url)

    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            user_count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar_one()
            feedback_count = conn.execute(text("SELECT COUNT(*) FROM feedback")).scalar_one()
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert user_count == 1
        assert feedback_count == 1
        assert rev == "0002_indexes_and_constraints"
    finally:
        engine.dispose()
