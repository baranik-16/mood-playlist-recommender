from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Feedback,
    MoodSession,
    RecommendationItem,
    RecommendationLog,
    TrackCatalog,
    UserTasteProfileState,
)
from app.services.ranking_config import PERSONALIZATION_CONFIG


PROFILE_VERSION = PERSONALIZATION_CONFIG.profile_version
ACTION_WEIGHTS = dict(PERSONALIZATION_CONFIG.action_weights)
POSITIVE_ACTIONS = {"like", "save", "open"}
NEGATIVE_ACTIONS = {"dislike", "skip", "replace"}
FEATURES = (
    "valence",
    "energy",
    "danceability",
    "acousticness",
    "instrumentalness",
    "speechiness",
)


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _bounded_affinities(raw: dict[str, float], scale: float = 2.8) -> dict[str, float]:
    return {
        key: round(math.tanh(value / scale), 6)
        for key, value in raw.items()
        if key and abs(value) > 1e-9
    }


@dataclass
class UserTasteProfile:
    profile_version: str = PROFILE_VERSION
    event_count: int = 0
    positive_count: int = 0
    negative_count: int = 0
    weighted_event_mass: float = 0.0
    strength_value: float | None = None
    positive_centroid: dict[str, float] | None = None
    negative_centroid: dict[str, float] | None = None
    genre_affinity: dict[str, float] = field(default_factory=dict)
    language_affinity: dict[str, float] = field(default_factory=dict)
    artist_affinity: dict[str, float] = field(default_factory=dict)
    context_affinity: dict[str, float] = field(default_factory=dict)
    context_centroids: dict[str, dict[str, float]] = field(default_factory=dict)
    context_event_counts: dict[str, int] = field(default_factory=dict)
    last_feedback_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def strength(self) -> float:
        if self.strength_value is not None:
            return min(1.0, max(0.0, float(self.strength_value)))
        # Smooth confidence curve: early feedback matters, but a single click
        # never dominates ranking. Around 12-15 meaningful weighted events the
        # profile becomes strongly trusted.
        mass = self.weighted_event_mass if self.weighted_event_mass > 0 else float(self.event_count)
        return min(1.0, 1.0 - math.exp(-mass / PERSONALIZATION_CONFIG.strength_tau))


@dataclass
class ExposureProfile:
    track_exposure: dict[str, float] = field(default_factory=dict)
    artist_exposure: dict[str, float] = field(default_factory=dict)
    recent_items: int = 0

    def freshness(self, track: TrackCatalog, exploration: float) -> float:
        """1.0 means fresh; lower scores mean recently over-exposed.

        Repeat suppression intentionally scales with exploration. A user on the
        Familiar end can still receive known music, while Discover mode more
        aggressively avoids recently shown tracks/artists.
        """

        track_pressure = self.track_exposure.get(track.track_id, 0.0)
        artist_pressure = self.artist_exposure.get(track.artist_name.lower(), 0.0)
        repeat_pressure = min(1.0, 0.78 * track_pressure + 0.22 * artist_pressure)
        sensitivity = 0.40 + 0.60 * min(1.0, max(0.0, exploration))
        return min(1.0, max(0.0, 1.0 - repeat_pressure * sensitivity))


class PreferenceProfileService:
    feedback_limit = PERSONALIZATION_CONFIG.feedback_limit
    recency_half_life_days = PERSONALIZATION_CONFIG.recency_half_life_days
    exposure_half_life_days = PERSONALIZATION_CONFIG.exposure_half_life_days

    def _feedback_rows(self, db: Session, user_id: str, limit: int | None = None):
        return db.execute(
            select(Feedback, TrackCatalog, MoodSession)
            .join(
                RecommendationItem,
                Feedback.recommendation_item_id == RecommendationItem.id,
            )
            .join(
                RecommendationLog,
                RecommendationItem.recommendation_id == RecommendationLog.id,
            )
            .join(MoodSession, RecommendationLog.mood_session_id == MoodSession.id)
            .join(TrackCatalog, RecommendationItem.track_id == TrackCatalog.track_id)
            .where(Feedback.user_id == user_id)
            .order_by(Feedback.created_at.desc())
            .limit(limit or self.feedback_limit)
        ).all()

    @staticmethod
    def _dedupe_rows(rows):
        # Repeated button clicks should not manufacture preference strength.
        # Keep only the newest copy of each action for a recommendation item.
        seen: set[tuple[str, str]] = set()
        output = []
        for feedback, track, session in rows:
            key = (feedback.recommendation_item_id, feedback.action)
            if key in seen:
                continue
            seen.add(key)
            output.append((feedback, track, session))
        return output

    def build(self, db: Session, user_id: str, limit: int | None = None) -> UserTasteProfile:
        rows = self._dedupe_rows(self._feedback_rows(db, user_id, limit))
        profile = UserTasteProfile()
        if not rows:
            return profile

        now = datetime.now(timezone.utc)
        positive_sum = {feature: 0.0 for feature in FEATURES}
        positive_weight = 0.0
        negative_sum = {feature: 0.0 for feature in FEATURES}
        negative_weight = 0.0

        genre_raw: dict[str, float] = {}
        language_raw: dict[str, float] = {}
        artist_raw: dict[str, float] = {}
        context_raw: dict[str, float] = {}
        context_feature_sums: dict[str, dict[str, float]] = {}
        context_positive_weight: dict[str, float] = {}

        newest_feedback: datetime | None = None

        for feedback, track, mood_session in rows:
            base_weight = ACTION_WEIGHTS.get(feedback.action, 0.0)
            if feedback.value is not None:
                clamped_value = max(
                    -PERSONALIZATION_CONFIG.max_feedback_value_abs,
                    min(PERSONALIZATION_CONFIG.max_feedback_value_abs, float(feedback.value)),
                )
                base_weight += clamped_value * 0.5
            if abs(base_weight) < 1e-8:
                continue

            created_at = _utc(feedback.created_at) or now
            newest_feedback = max(newest_feedback or created_at, created_at)
            age_days = max(0.0, (now - created_at).total_seconds() / 86400.0)
            recency = 0.5 ** (age_days / self.recency_half_life_days)
            weight = base_weight * recency
            if abs(weight) < 1e-6:
                continue

            profile.event_count += 1
            profile.weighted_event_mass += abs(weight)
            context = (mood_session.context or "general").lower()
            genre = (track.genre or "general").lower()
            language = (track.language or "unknown").lower()
            artist = (track.artist_name or "unknown").strip().lower()

            if weight > 0:
                profile.positive_count += 1
                positive_weight += weight
                for feature in FEATURES:
                    positive_sum[feature] += float(getattr(track, feature)) * weight

                # Positive context-specific centroids let the ranker learn, for
                # example, that a user likes energetic songs at the gym but calm
                # acoustic music while studying.
                context_positive_weight[context] = context_positive_weight.get(context, 0.0) + weight
                context_feature_sums.setdefault(
                    context, {feature: 0.0 for feature in FEATURES}
                )
                for feature in FEATURES:
                    context_feature_sums[context][feature] += float(getattr(track, feature)) * weight
            else:
                profile.negative_count += 1
                magnitude = abs(weight)
                negative_weight += magnitude
                for feature in FEATURES:
                    negative_sum[feature] += float(getattr(track, feature)) * magnitude

            profile.context_event_counts[context] = profile.context_event_counts.get(context, 0) + 1
            genre_raw[genre] = genre_raw.get(genre, 0.0) + weight
            language_raw[language] = language_raw.get(language, 0.0) + weight
            artist_raw[artist] = artist_raw.get(artist, 0.0) + weight
            context_raw[context] = context_raw.get(context, 0.0) + weight

        if positive_weight > 0:
            profile.positive_centroid = {
                feature: round(positive_sum[feature] / positive_weight, 6)
                for feature in FEATURES
            }
        if negative_weight > 0:
            profile.negative_centroid = {
                feature: round(negative_sum[feature] / negative_weight, 6)
                for feature in FEATURES
            }

        for context, weight in context_positive_weight.items():
            if weight <= 0:
                continue
            profile.context_centroids[context] = {
                feature: round(context_feature_sums[context][feature] / weight, 6)
                for feature in FEATURES
            }

        profile.genre_affinity = _bounded_affinities(
            genre_raw, scale=PERSONALIZATION_CONFIG.affinity_scale
        )
        profile.language_affinity = _bounded_affinities(
            language_raw, scale=PERSONALIZATION_CONFIG.affinity_scale
        )
        profile.artist_affinity = _bounded_affinities(
            artist_raw, scale=PERSONALIZATION_CONFIG.artist_affinity_scale
        )
        profile.context_affinity = _bounded_affinities(
            context_raw, scale=PERSONALIZATION_CONFIG.affinity_scale
        )
        profile.weighted_event_mass = round(profile.weighted_event_mass, 6)
        profile.last_feedback_at = newest_feedback
        return profile

    @staticmethod
    def _from_state(state: UserTasteProfileState) -> UserTasteProfile:
        return UserTasteProfile(
            profile_version=state.profile_version,
            event_count=state.event_count,
            positive_count=state.positive_count,
            negative_count=state.negative_count,
            weighted_event_mass=state.weighted_event_mass,
            strength_value=state.strength,
            positive_centroid=dict(state.positive_centroid or {}) or None,
            negative_centroid=dict(state.negative_centroid or {}) or None,
            genre_affinity=dict(state.genre_affinity or {}),
            language_affinity=dict(state.language_affinity or {}),
            artist_affinity=dict(state.artist_affinity or {}),
            context_affinity=dict(state.context_affinity or {}),
            context_centroids=dict(state.context_centroids or {}),
            context_event_counts=dict(state.context_event_counts or {}),
            last_feedback_at=_utc(state.last_feedback_at),
            updated_at=_utc(state.updated_at),
        )

    def _persist(self, db: Session, user_id: str, profile: UserTasteProfile) -> UserTasteProfile:
        state = db.scalar(
            select(UserTasteProfileState).where(UserTasteProfileState.user_id == user_id)
        )
        if state is None:
            state = UserTasteProfileState(user_id=user_id)
            db.add(state)

        state.profile_version = PROFILE_VERSION
        state.event_count = profile.event_count
        state.positive_count = profile.positive_count
        state.negative_count = profile.negative_count
        state.weighted_event_mass = profile.weighted_event_mass
        state.strength = profile.strength
        state.positive_centroid = profile.positive_centroid or {}
        state.negative_centroid = profile.negative_centroid or {}
        state.genre_affinity = profile.genre_affinity
        state.language_affinity = profile.language_affinity
        state.artist_affinity = profile.artist_affinity
        state.context_affinity = profile.context_affinity
        state.context_centroids = profile.context_centroids
        state.context_event_counts = profile.context_event_counts
        state.last_feedback_at = profile.last_feedback_at
        state.updated_at = datetime.now(timezone.utc)
        db.flush()

        persisted = self._from_state(state)
        persisted.updated_at = _utc(state.updated_at)
        return persisted

    def rebuild_and_persist(self, db: Session, user_id: str) -> UserTasteProfile:
        profile = self.build(db, user_id)
        return self._persist(db, user_id, profile)

    def get_or_build(self, db: Session, user_id: str) -> UserTasteProfile:
        state = db.scalar(
            select(UserTasteProfileState).where(UserTasteProfileState.user_id == user_id)
        )
        if state is not None and state.profile_version == PROFILE_VERSION:
            return self._from_state(state)
        return self.rebuild_and_persist(db, user_id)

    def reset_for_user(self, db: Session, user_id: str) -> None:
        db.execute(
            delete(UserTasteProfileState).where(UserTasteProfileState.user_id == user_id)
        )
        db.flush()

    def recent_exposure(
        self,
        db: Session,
        user_id: str,
        *,
        limit: int = 700,
        lookback_days: float = 60.0,
    ) -> ExposureProfile:
        rows = db.execute(
            select(RecommendationItem, RecommendationLog)
            .join(
                RecommendationLog,
                RecommendationItem.recommendation_id == RecommendationLog.id,
            )
            .join(MoodSession, RecommendationLog.mood_session_id == MoodSession.id)
            .where(MoodSession.user_id == user_id)
            .order_by(RecommendationLog.created_at.desc())
            .limit(limit)
        ).all()

        now = datetime.now(timezone.utc)
        track_raw: dict[str, float] = {}
        artist_raw: dict[str, float] = {}
        recent_items = 0

        for item, recommendation in rows:
            created_at = _utc(recommendation.created_at) or now
            age_days = max(0.0, (now - created_at).total_seconds() / 86400.0)
            if age_days > lookback_days:
                continue
            recent_items += 1
            recency = 0.5 ** (age_days / self.exposure_half_life_days)
            track_raw[item.track_id] = track_raw.get(item.track_id, 0.0) + recency
            artist = item.artist_name.strip().lower()
            artist_raw[artist] = artist_raw.get(artist, 0.0) + recency

        # Saturating transforms keep a heavy user's history bounded.
        track_exposure = {key: 1.0 - math.exp(-value / 1.5) for key, value in track_raw.items()}
        artist_exposure = {key: 1.0 - math.exp(-value / 5.0) for key, value in artist_raw.items()}
        return ExposureProfile(
            track_exposure=track_exposure,
            artist_exposure=artist_exposure,
            recent_items=recent_items,
        )

    def evaluation(self, db: Session, user_id: str) -> dict:
        rows = self._dedupe_rows(self._feedback_rows(db, user_id, self.feedback_limit))
        by_action: dict[str, int] = {action: 0 for action in ACTION_WEIGHTS}
        unique_tracks: set[str] = set()
        contexts: set[str] = set()

        for feedback, track, mood_session in rows:
            if feedback.action in by_action:
                by_action[feedback.action] += 1
            unique_tracks.add(track.track_id)
            contexts.add(mood_session.context)

        total = sum(by_action.values())
        positive = sum(by_action[action] for action in POSITIVE_ACTIONS)
        negative = sum(by_action[action] for action in NEGATIVE_ACTIONS)
        minimum_events = 30
        sufficient = total >= minimum_events and positive >= 5 and negative >= 5

        return {
            "feedback_events": total,
            "unique_feedback_tracks": len(unique_tracks),
            "positive_events": positive,
            "negative_events": negative,
            "observed_positive_rate": round(positive / total, 4) if total else None,
            "save_rate": round(by_action["save"] / total, 4) if total else None,
            "skip_dislike_rate": (
                round((by_action["skip"] + by_action["dislike"]) / total, 4)
                if total
                else None
            ),
            "actions": by_action,
            "contexts_observed": sorted(contexts),
            "minimum_feedback_events": minimum_events,
            "sufficient_for_behavioral_evaluation": sufficient,
            "heldout_ranking_metrics_available": False,
            "note": (
                "Observed feedback rates are first-party behavioral diagnostics, not Precision@K/"
                "Recall@K/NDCG. Held-out ranking metrics remain disabled until the application has "
                "enough unbiased interaction/relevance data to evaluate them defensibly."
            ),
        }


preference_profile_service = PreferenceProfileService()
