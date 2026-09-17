from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AffinityItem(BaseModel):
    name: str
    score: float


class TasteProfileResponse(BaseModel):
    profile_version: str
    event_count: int
    positive_count: int
    negative_count: int
    weighted_event_mass: float
    strength: float = Field(ge=0, le=1)
    positive_centroid: dict[str, float] | None = None
    negative_centroid: dict[str, float] | None = None
    top_genres: list[AffinityItem]
    top_languages: list[AffinityItem]
    top_artists: list[AffinityItem]
    top_contexts: list[AffinityItem]
    context_event_counts: dict[str, int]
    context_centroids: dict[str, dict[str, float]]
    last_feedback_at: datetime | None = None
    updated_at: datetime | None = None


class PersonalizationEvaluationResponse(BaseModel):
    feedback_events: int
    unique_feedback_tracks: int
    positive_events: int
    negative_events: int
    observed_positive_rate: float | None
    save_rate: float | None
    skip_dislike_rate: float | None
    actions: dict[str, int]
    contexts_observed: list[str]
    minimum_feedback_events: int
    sufficient_for_behavioral_evaluation: bool
    heldout_ranking_metrics_available: bool
    note: str
