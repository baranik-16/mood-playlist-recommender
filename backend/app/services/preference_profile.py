from __future__ import annotations

import math
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Feedback, RecommendationItem, TrackCatalog


ACTION_WEIGHTS = {
    "like": 1.00,
    "save": 1.25,
    "open": 0.20,
    "dislike": -1.05,
    "skip": -0.80,
    "replace": -0.90,
}


@dataclass
class UserTasteProfile:
    event_count: int = 0
    positive_count: int = 0
    negative_count: int = 0
    positive_centroid: dict[str, float] | None = None
    negative_centroid: dict[str, float] | None = None
    genre_affinity: dict[str, float] = field(default_factory=dict)
    language_affinity: dict[str, float] = field(default_factory=dict)

    @property
    def strength(self) -> float:
        # A few interactions should influence but not dominate ranking; after
        # ~12 meaningful events the profile has full weight.
        return min(1.0, self.event_count / 12.0)


FEATURES = (
    "valence",
    "energy",
    "danceability",
    "acousticness",
    "instrumentalness",
    "speechiness",
)


class PreferenceProfileService:
    def build(self, db: Session, user_id: str, limit: int = 200) -> UserTasteProfile:
        rows = db.execute(
            select(Feedback, TrackCatalog)
            .join(RecommendationItem, Feedback.recommendation_item_id == RecommendationItem.id)
            .join(TrackCatalog, RecommendationItem.track_id == TrackCatalog.track_id)
            .where(Feedback.user_id == user_id)
            .order_by(Feedback.created_at.desc())
            .limit(limit)
        ).all()

        profile = UserTasteProfile()
        if not rows:
            return profile

        positive_sum = {feature: 0.0 for feature in FEATURES}
        positive_weight = 0.0
        negative_sum = {feature: 0.0 for feature in FEATURES}
        negative_weight = 0.0

        for feedback, track in rows:
            weight = ACTION_WEIGHTS.get(feedback.action, 0.0)
            if feedback.value is not None:
                # Explicit values are bounded [-1, 1] by the API schema and are
                # useful for future richer feedback UIs.
                weight += float(feedback.value) * 0.5
            if abs(weight) < 1e-8:
                continue

            profile.event_count += 1
            if weight > 0:
                profile.positive_count += 1
                positive_weight += weight
                for feature in FEATURES:
                    positive_sum[feature] += float(getattr(track, feature)) * weight
            else:
                profile.negative_count += 1
                magnitude = abs(weight)
                negative_weight += magnitude
                for feature in FEATURES:
                    negative_sum[feature] += float(getattr(track, feature)) * magnitude

            profile.genre_affinity[track.genre] = profile.genre_affinity.get(track.genre, 0.0) + weight
            profile.language_affinity[track.language] = profile.language_affinity.get(track.language, 0.0) + weight

        if positive_weight > 0:
            profile.positive_centroid = {
                feature: positive_sum[feature] / positive_weight for feature in FEATURES
            }
        if negative_weight > 0:
            profile.negative_centroid = {
                feature: negative_sum[feature] / negative_weight for feature in FEATURES
            }

        # Compress raw affinity sums into a stable [-1, 1] range so a prolific
        # user does not swamp the other ranking signals.
        profile.genre_affinity = {
            key: math.tanh(value / 3.0) for key, value in profile.genre_affinity.items()
        }
        profile.language_affinity = {
            key: math.tanh(value / 3.0) for key, value in profile.language_affinity.items()
        }
        return profile


preference_profile_service = PreferenceProfileService()
