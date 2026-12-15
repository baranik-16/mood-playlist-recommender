"""Initial schema covering users, mood sessions, recommendations, feedback, taste profiles, Spotify OAuth, and track catalog.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-09-17 00:00:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("preferred_genres", sa.JSON(), nullable=False),
        sa.Column("preferred_languages", sa.JSON(), nullable=False),
        sa.Column("exploration_default", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "mood_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("text_input", sa.Text(), nullable=False),
        sa.Column("context", sa.String(length=40), nullable=False),
        sa.Column("transition_intent", sa.String(length=40), nullable=False),
        sa.Column("source_valence", sa.Float(), nullable=False),
        sa.Column("source_arousal", sa.Float(), nullable=False),
        sa.Column("target_valence", sa.Float(), nullable=False),
        sa.Column("target_arousal", sa.Float(), nullable=False),
        sa.Column("emotions", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mood_sessions_user_id", "mood_sessions", ["user_id"], unique=False)
    op.create_index("ix_mood_sessions_context", "mood_sessions", ["context"], unique=False)
    op.create_index("ix_mood_sessions_transition_intent", "mood_sessions", ["transition_intent"], unique=False)
    op.create_index("ix_mood_sessions_created_at", "mood_sessions", ["created_at"], unique=False)

    op.create_table(
        "recommendation_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("mood_session_id", sa.String(length=36), nullable=False),
        sa.Column("exploration", sa.Float(), nullable=False),
        sa.Column("requested_count", sa.Integer(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["mood_session_id"], ["mood_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recommendation_logs_mood_session_id", "recommendation_logs", ["mood_session_id"], unique=False)

    op.create_table(
        "recommendation_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recommendation_id", sa.String(length=36), nullable=False),
        sa.Column("track_id", sa.String(length=100), nullable=False),
        sa.Column("track_name", sa.String(length=255), nullable=False),
        sa.Column("artist_name", sa.String(length=255), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("final_score", sa.Float(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["recommendation_logs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recommendation_items_recommendation_id", "recommendation_items", ["recommendation_id"], unique=False)
    op.create_index("ix_recommendation_items_track_id", "recommendation_items", ["track_id"], unique=False)

    op.create_table(
        "feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("recommendation_item_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_item_id"], ["recommendation_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedback_user_id", "feedback", ["user_id"], unique=False)
    op.create_index("ix_feedback_recommendation_item_id", "feedback", ["recommendation_item_id"], unique=False)
    op.create_index("ix_feedback_action", "feedback", ["action"], unique=False)

    op.create_table(
        "user_taste_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("profile_version", sa.String(length=80), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("positive_count", sa.Integer(), nullable=False),
        sa.Column("negative_count", sa.Integer(), nullable=False),
        sa.Column("weighted_event_mass", sa.Float(), nullable=False),
        sa.Column("strength", sa.Float(), nullable=False),
        sa.Column("positive_centroid", sa.JSON(), nullable=False),
        sa.Column("negative_centroid", sa.JSON(), nullable=False),
        sa.Column("genre_affinity", sa.JSON(), nullable=False),
        sa.Column("language_affinity", sa.JSON(), nullable=False),
        sa.Column("artist_affinity", sa.JSON(), nullable=False),
        sa.Column("context_affinity", sa.JSON(), nullable=False),
        sa.Column("context_centroids", sa.JSON(), nullable=False),
        sa.Column("context_event_counts", sa.JSON(), nullable=False),
        sa.Column("last_feedback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_user_taste_profiles_user_id", "user_taste_profiles", ["user_id"], unique=True)
    op.create_index("ix_user_taste_profiles_updated_at", "user_taste_profiles", ["updated_at"], unique=False)

    op.create_table(
        "spotify_connections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("spotify_account_id", sa.String(length=120), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("access_token_ciphertext", sa.Text(), nullable=False),
        sa.Column("refresh_token_ciphertext", sa.Text(), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refresh_token_issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_spotify_connections_user_id", "spotify_connections", ["user_id"], unique=True)
    op.create_index("ix_spotify_connections_spotify_account_id", "spotify_connections", ["spotify_account_id"], unique=False)

    op.create_table(
        "spotify_track_resolutions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("recommendation_item_id", sa.String(length=36), nullable=False),
        sa.Column("spotify_track_id", sa.String(length=120), nullable=False),
        sa.Column("spotify_uri", sa.String(length=180), nullable=False),
        sa.Column("spotify_url", sa.Text(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_item_id"], ["recommendation_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_spotify_track_resolutions_recommendation_item_id", "spotify_track_resolutions", ["recommendation_item_id"], unique=True)
    op.create_index("ix_spotify_track_resolutions_spotify_track_id", "spotify_track_resolutions", ["spotify_track_id"], unique=False)

    op.create_table(
        "track_catalog",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("track_id", sa.String(length=120), nullable=False),
        sa.Column("spotify_track_id", sa.String(length=120), nullable=True),
        sa.Column("track_name", sa.String(length=255), nullable=False),
        sa.Column("artist_name", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("genre", sa.String(length=100), nullable=False),
        sa.Column("valence", sa.Float(), nullable=False),
        sa.Column("energy", sa.Float(), nullable=False),
        sa.Column("danceability", sa.Float(), nullable=False),
        sa.Column("acousticness", sa.Float(), nullable=False),
        sa.Column("instrumentalness", sa.Float(), nullable=False),
        sa.Column("liveness", sa.Float(), nullable=False),
        sa.Column("speechiness", sa.Float(), nullable=False),
        sa.Column("tempo", sa.Float(), nullable=False),
        sa.Column("loudness", sa.Float(), nullable=False),
        sa.Column("popularity", sa.Float(), nullable=False),
        sa.Column("familiarity", sa.Float(), nullable=False),
        sa.Column("contexts", sa.JSON(), nullable=False),
        sa.Column("feature_source", sa.String(length=80), nullable=False),
        sa.Column("source_name", sa.String(length=180), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_track_catalog_track_id", "track_catalog", ["track_id"], unique=True)
    op.create_index("ix_track_catalog_spotify_track_id", "track_catalog", ["spotify_track_id"], unique=False)
    op.create_index("ix_track_catalog_track_name", "track_catalog", ["track_name"], unique=False)
    op.create_index("ix_track_catalog_artist_name", "track_catalog", ["artist_name"], unique=False)
    op.create_index("ix_track_catalog_language", "track_catalog", ["language"], unique=False)
    op.create_index("ix_track_catalog_genre", "track_catalog", ["genre"], unique=False)
    op.create_index("ix_track_catalog_valence", "track_catalog", ["valence"], unique=False)
    op.create_index("ix_track_catalog_energy", "track_catalog", ["energy"], unique=False)
    op.create_index("ix_track_catalog_feature_source", "track_catalog", ["feature_source"], unique=False)


def downgrade() -> None:
    op.drop_table("track_catalog")
    op.drop_table("spotify_track_resolutions")
    op.drop_table("spotify_connections")
    op.drop_table("user_taste_profiles")
    op.drop_table("feedback")
    op.drop_table("recommendation_items")
    op.drop_table("recommendation_logs")
    op.drop_table("mood_sessions")
    op.drop_table("users")
