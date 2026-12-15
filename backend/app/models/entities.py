from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    preferred_genres: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_languages: Mapped[list[str]] = mapped_column(JSON, default=list)
    exploration_default: Mapped[float] = mapped_column(Float, default=0.35)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=True
    )

    mood_sessions: Mapped[list[MoodSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    spotify_connection: Mapped[SpotifyConnection | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    taste_profile: Mapped[UserTasteProfileState | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    feedback_events: Mapped[list[Feedback]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class MoodSession(Base):
    __tablename__ = "mood_sessions"
    __table_args__ = (
        Index("ix_mood_sessions_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    text_input: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(String(40), index=True)
    transition_intent: Mapped[str] = mapped_column(String(40), index=True)
    source_valence: Mapped[float] = mapped_column(Float)
    source_arousal: Mapped[float] = mapped_column(Float)
    target_valence: Mapped[float] = mapped_column(Float)
    target_arousal: Mapped[float] = mapped_column(Float)
    emotions: Mapped[list[dict]] = mapped_column(JSON)
    model_version: Mapped[str] = mapped_column(String(80), default="dev-lexicon-v1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    user: Mapped[User] = relationship(back_populates="mood_sessions")
    recommendations: Mapped[list[RecommendationLog]] = relationship(
        back_populates="mood_session", cascade="all, delete-orphan"
    )


class RecommendationLog(Base):
    __tablename__ = "recommendation_logs"
    __table_args__ = (
        Index("ix_recommendation_logs_session_created", "mood_session_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    mood_session_id: Mapped[str] = mapped_column(
        ForeignKey("mood_sessions.id", ondelete="CASCADE"), index=True
    )
    exploration: Mapped[float] = mapped_column(Float)
    requested_count: Mapped[int] = mapped_column(Integer)
    algorithm_version: Mapped[str] = mapped_column(
        String(80), default="content-ranker-v1"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    mood_session: Mapped[MoodSession] = relationship(back_populates="recommendations")
    items: Mapped[list[RecommendationItem]] = relationship(
        back_populates="recommendation", cascade="all, delete-orphan"
    )


class RecommendationItem(Base):
    __tablename__ = "recommendation_items"
    __table_args__ = (
        Index("ix_recommendation_items_rec_rank", "recommendation_id", "rank"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    recommendation_id: Mapped[str] = mapped_column(
        ForeignKey("recommendation_logs.id", ondelete="CASCADE"), index=True
    )
    track_id: Mapped[str] = mapped_column(String(100), index=True)
    track_name: Mapped[str] = mapped_column(String(255))
    artist_name: Mapped[str] = mapped_column(String(255))
    rank: Mapped[int] = mapped_column(Integer)
    final_score: Mapped[float] = mapped_column(Float)
    score_breakdown: Mapped[dict] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text)

    recommendation: Mapped[RecommendationLog] = relationship(back_populates="items")
    spotify_resolution: Mapped[SpotifyTrackResolution | None] = relationship(
        back_populates="recommendation_item", cascade="all, delete-orphan", uselist=False
    )
    feedback_events: Mapped[list[Feedback]] = relationship(
        back_populates="recommendation_item", cascade="all, delete-orphan"
    )


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        Index("ix_feedback_user_created", "user_id", "created_at"),
        UniqueConstraint(
            "user_id",
            "recommendation_item_id",
            "action",
            name="uq_feedback_user_item_action",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    recommendation_item_id: Mapped[str] = mapped_column(
        ForeignKey("recommendation_items.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[str] = mapped_column(String(30), index=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="feedback_events")
    recommendation_item: Mapped[RecommendationItem] = relationship(
        back_populates="feedback_events"
    )


class UserTasteProfileState(Base):
    """Persisted behavioral preference summary for one user.

    The profile is rebuilt from first-party recommendation feedback. Raw Spotify
    credentials/listening data are never used for this model. Aggregates are
    stored so ranking does not need to rescan the entire feedback history on
    every request.
    """

    __tablename__ = "user_taste_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    profile_version: Mapped[str] = mapped_column(String(80), default="taste-profile-v2")
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    positive_count: Mapped[int] = mapped_column(Integer, default=0)
    negative_count: Mapped[int] = mapped_column(Integer, default=0)
    weighted_event_mass: Mapped[float] = mapped_column(Float, default=0.0)
    strength: Mapped[float] = mapped_column(Float, default=0.0)

    positive_centroid: Mapped[dict] = mapped_column(JSON, default=dict)
    negative_centroid: Mapped[dict] = mapped_column(JSON, default=dict)
    genre_affinity: Mapped[dict] = mapped_column(JSON, default=dict)
    language_affinity: Mapped[dict] = mapped_column(JSON, default=dict)
    artist_affinity: Mapped[dict] = mapped_column(JSON, default=dict)
    context_affinity: Mapped[dict] = mapped_column(JSON, default=dict)
    context_centroids: Mapped[dict] = mapped_column(JSON, default=dict)
    context_event_counts: Mapped[dict] = mapped_column(JSON, default=dict)

    last_feedback_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, index=True
    )

    user: Mapped[User] = relationship(back_populates="taste_profile")


class SpotifyConnection(Base):
    """Per-user Spotify OAuth credentials.

    Tokens are encrypted before persistence. The application never receives or
    stores a user's Spotify password; Spotify handles authentication directly.
    """

    __tablename__ = "spotify_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    spotify_account_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    access_token_ciphertext: Mapped[str] = mapped_column(Text)
    refresh_token_ciphertext: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(Text, default="")
    access_token_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    refresh_token_issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(back_populates="spotify_connection")


class SpotifyTrackResolution(Base):
    """Caches the Spotify identity resolved for one recommendation item."""

    __tablename__ = "spotify_track_resolutions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    recommendation_item_id: Mapped[str] = mapped_column(
        ForeignKey("recommendation_items.id", ondelete="CASCADE"), unique=True, index=True
    )
    spotify_track_id: Mapped[str] = mapped_column(String(120), index=True)
    spotify_uri: Mapped[str] = mapped_column(String(180))
    spotify_url: Mapped[str] = mapped_column(Text)
    resolved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    recommendation_item: Mapped[RecommendationItem] = relationship(
        back_populates="spotify_resolution"
    )


class TrackCatalog(Base):
    """Normalized music catalogue used by the recommendation engine.

    Rows can come from the bundled curated seed or from the notebook's public
    Kaggle Spotify-tracks dataset. Regional-language metadata is layered on top
    during catalogue import. `feature_source` makes proxy vs dataset-derived
    attributes explicit so the UI/README never misrepresents their provenance.
    """

    __tablename__ = "track_catalog"
    __table_args__ = (
        Index("ix_track_catalog_lang_val_eng", "language", "valence", "energy"),
        Index("ix_track_catalog_val_eng", "valence", "energy"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    track_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    spotify_track_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    track_name: Mapped[str] = mapped_column(String(255), index=True)
    artist_name: Mapped[str] = mapped_column(String(255), index=True)
    language: Mapped[str] = mapped_column(String(32), default="unknown", index=True)
    genre: Mapped[str] = mapped_column(String(100), default="general", index=True)

    valence: Mapped[float] = mapped_column(Float, index=True)
    energy: Mapped[float] = mapped_column(Float, index=True)
    danceability: Mapped[float] = mapped_column(Float)
    acousticness: Mapped[float] = mapped_column(Float, default=0.0)
    instrumentalness: Mapped[float] = mapped_column(Float, default=0.0)
    liveness: Mapped[float] = mapped_column(Float, default=0.0)
    speechiness: Mapped[float] = mapped_column(Float, default=0.0)
    tempo: Mapped[float] = mapped_column(Float, default=0.0)
    loudness: Mapped[float] = mapped_column(Float, default=0.0)
    popularity: Mapped[float] = mapped_column(Float, default=0.0)
    familiarity: Mapped[float] = mapped_column(Float, default=0.0)

    contexts: Mapped[list[str]] = mapped_column(JSON, default=list)
    feature_source: Mapped[str] = mapped_column(String(80), default="curated_proxy", index=True)
    source_name: Mapped[str] = mapped_column(String(180), default="bundled_seed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
