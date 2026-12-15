"""Add composite query indexes, user updated_at timestamp, and feedback uniqueness constraint.

Revision ID: 0002_indexes_and_constraints
Revises: 0001_initial_schema
Create Date: 2026-12-15 15:00:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_indexes_and_constraints"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector: sa.Inspector, table: str, column: str) -> bool:
    return any(col["name"] == column for col in inspector.get_columns(table))


def _has_index(inspector: sa.Inspector, table: str, index_name: str) -> bool:
    return any(idx["name"] == index_name for idx in inspector.get_indexes(table))


def _has_unique_constraint(inspector: sa.Inspector, table: str, name: str) -> bool:
    return any(uc["name"] == name for uc in inspector.get_unique_constraints(table))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_column(inspector, "users", "updated_at"):
        with op.batch_alter_table("users") as batch_op:
            batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    # Deduplicate any pre-existing duplicate feedback rows before enforcing uniqueness.
    bind.execute(
        sa.text(
            """
            DELETE FROM feedback
            WHERE id NOT IN (
                SELECT MAX(id)
                FROM feedback
                GROUP BY user_id, recommendation_item_id, action
            )
            """
        )
    )

    if not _has_unique_constraint(inspector, "feedback", "uq_feedback_user_item_action"):
        with op.batch_alter_table("feedback") as batch_op:
            batch_op.create_unique_constraint(
                "uq_feedback_user_item_action",
                ["user_id", "recommendation_item_id", "action"],
            )

    indexes = [
        ("ix_mood_sessions_user_created", "mood_sessions", ["user_id", "created_at"]),
        ("ix_recommendation_logs_session_created", "recommendation_logs", ["mood_session_id", "created_at"]),
        ("ix_recommendation_items_rec_rank", "recommendation_items", ["recommendation_id", "rank"]),
        ("ix_feedback_user_created", "feedback", ["user_id", "created_at"]),
        ("ix_track_catalog_lang_val_eng", "track_catalog", ["language", "valence", "energy"]),
        ("ix_track_catalog_val_eng", "track_catalog", ["valence", "energy"]),
    ]
    for index_name, table_name, columns in indexes:
        if not _has_index(inspector, table_name, index_name):
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for index_name, table_name in [
        ("ix_track_catalog_val_eng", "track_catalog"),
        ("ix_track_catalog_lang_val_eng", "track_catalog"),
        ("ix_feedback_user_created", "feedback"),
        ("ix_recommendation_items_rec_rank", "recommendation_items"),
        ("ix_recommendation_logs_session_created", "recommendation_logs"),
        ("ix_mood_sessions_user_created", "mood_sessions"),
    ]:
        if _has_index(inspector, table_name, index_name):
            op.drop_index(index_name, table_name=table_name)

    if _has_unique_constraint(inspector, "feedback", "uq_feedback_user_item_action"):
        with op.batch_alter_table("feedback") as batch_op:
            batch_op.drop_constraint("uq_feedback_user_item_action", type_="unique")

    if _has_column(inspector, "users", "updated_at"):
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_column("updated_at")
