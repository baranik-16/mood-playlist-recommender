"""Centralized, defensible configuration for hybrid ranking and personalization.

All weights, decay half-lives, and context feature heuristics live here rather
than being scattered as magic numbers across services. Any future tuning should
modify or override these dataclasses and be validated via the evaluation suite.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BaseRankingWeights:
    target_mood: float = 0.38
    source_continuity: float = 0.06
    context_match: float = 0.14
    taste_match: float = 0.18
    language_match: float = 0.08
    discovery: float = 0.07
    repeat_freshness: float = 0.06
    quality: float = 0.03

    def __post_init__(self) -> None:
        total = (
            self.target_mood
            + self.source_continuity
            + self.context_match
            + self.taste_match
            + self.language_match
            + self.discovery
            + self.repeat_freshness
            + self.quality
        )
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"BaseRankingWeights must sum to 1.0 (got {total:.6f})")


@dataclass(frozen=True)
class ContextScoringRule:
    """Linear fallback score when a track does not explicitly carry a context tag."""

    cap: float
    bias: float
    inv_energy: float = 0.0
    energy: float = 0.0
    danceability: float = 0.0
    acousticness: float = 0.0
    instrumentalness: float = 0.0
    inv_speechiness: float = 0.0


DEFAULT_CONTEXT_RULES: dict[str, ContextScoringRule] = {
    "studying": ContextScoringRule(
        cap=0.88,
        bias=0.30,
        inv_energy=0.26,
        instrumentalness=0.18,
        acousticness=0.10,
        inv_speechiness=0.08,
    ),
    "working": ContextScoringRule(
        cap=0.88,
        bias=0.31,
        inv_energy=0.25,
        instrumentalness=0.17,
        acousticness=0.10,
        inv_speechiness=0.07,
    ),
    "sleeping": ContextScoringRule(
        cap=0.88,
        bias=0.28,
        inv_energy=0.36,
        acousticness=0.18,
        inv_speechiness=0.06,
    ),
    "gym": ContextScoringRule(
        cap=0.92,
        bias=0.30,
        energy=0.34,
        danceability=0.24,
    ),
    "party": ContextScoringRule(
        cap=0.92,
        bias=0.30,
        energy=0.34,
        danceability=0.24,
    ),
    "driving": ContextScoringRule(
        cap=0.88,
        bias=0.38,
        energy=0.25,
        danceability=0.20,
    ),
    "walking": ContextScoringRule(
        cap=0.88,
        bias=0.38,
        energy=0.25,
        danceability=0.20,
    ),
    "commute": ContextScoringRule(
        cap=0.88,
        bias=0.38,
        energy=0.25,
        danceability=0.20,
    ),
    "relaxing": ContextScoringRule(
        cap=0.90,
        bias=0.38,
        inv_energy=0.30,
        acousticness=0.18,
    ),
}


@dataclass(frozen=True)
class RankingConfig:
    algorithm_version: str = "hybrid-mood-ranker-v7-vectorized"
    weights: BaseRankingWeights = field(default_factory=BaseRankingWeights)
    max_artist_occurrences: int = 2
    preferred_language_min_share: float = 0.50
    mmr_base_relevance: float = 0.88
    mmr_exploration_span: float = 0.18
    same_artist_similarity_floor: float = 0.98
    same_genre_similarity_floor: float = 0.76
    context_rules: dict[str, ContextScoringRule] = field(
        default_factory=lambda: dict(DEFAULT_CONTEXT_RULES)
    )
    general_context_default: float = 0.74
    unknown_context_default: float = 0.40


@dataclass(frozen=True)
class PersonalizationConfig:
    profile_version: str = "taste-profile-v2-recency-context"
    feedback_limit: int = 1000
    recency_half_life_days: float = 45.0
    exposure_half_life_days: float = 14.0
    exposure_lookback_days: float = 60.0
    exposure_limit: int = 700
    strength_tau: float = 7.5
    affinity_scale: float = 2.8
    artist_affinity_scale: float = 2.2
    context_confidence_events: float = 8.0
    max_feedback_value_abs: float = 1.0
    action_weights: dict[str, float] = field(
        default_factory=lambda: {
            "like": 1.00,
            "save": 1.30,
            "open": 0.18,
            "dislike": -1.10,
            "skip": -0.82,
            "replace": -0.92,
        }
    )


RANKING_CONFIG = RankingConfig()
PERSONALIZATION_CONFIG = PersonalizationConfig()
