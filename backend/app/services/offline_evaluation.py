"""Scientifically rigorous offline evaluation for the mood recommendation engine.

Strictly separates:
1. Engineering constraint, diversity, coverage, and latency benchmarks.
2. Chronological implicit-feedback user-relevance evaluation (Precision@K,
   Recall@K, NDCG@K, MAP@K, HitRate@K, MRR@K) with zero train/test leakage.

When real feedback data are insufficient, user-relevance metrics are explicitly
reported as `insufficient_data` rather than fabricated.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Feedback, MoodSession, RecommendationItem, RecommendationLog, TrackCatalog
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.catalog import catalog_service
from app.services.preference_profile import (
    ACTION_WEIGHTS,
    FEATURES,
    POSITIVE_ACTIONS,
    UserTasteProfile,
    _bounded_affinities,
    _utc,
)
from app.services.ranking_config import PERSONALIZATION_CONFIG
from app.services.recommendation_engine import recommendation_engine

ENGINEERING_SCENARIOS: list[tuple[str, MoodPoint, ListeningContext, list[str]]] = [
    ("calm_tamil", MoodPoint(valence=0.58, arousal=0.25), ListeningContext.relaxing, ["tamil"]),
    ("sad_hindi", MoodPoint(valence=0.24, arousal=0.28), ListeningContext.relaxing, ["hindi"]),
    ("energetic_telugu", MoodPoint(valence=0.82, arousal=0.88), ListeningContext.gym, ["telugu"]),
    ("upbeat_english", MoodPoint(valence=0.84, arousal=0.74), ListeningContext.driving, ["english"]),
    ("study_focus_any", MoodPoint(valence=0.54, arousal=0.22), ListeningContext.studying, []),
    ("gym_boost_any", MoodPoint(valence=0.74, arousal=0.88), ListeningContext.gym, []),
]


# --- Pure Information Retrieval Ranking Metrics ---


def precision_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = recommended[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant)
    return hits / float(k)


def recall_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    top_k = recommended[:k]
    hits = sum(1 for item in top_k if item in relevant)
    return hits / float(len(relevant))


def hit_rate_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    return 1.0 if any(item in relevant for item in recommended[:k]) else 0.0


def mrr_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    for rank, item in enumerate(recommended[:k], start=1):
        if item in relevant:
            return 1.0 / float(rank)
    return 0.0


def ndcg_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    top_k = recommended[:k]
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, item in enumerate(top_k, start=1)
        if item in relevant
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def average_precision_at_k(recommended: list[str], relevant: set[str], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    hits = 0
    precision_sum = 0.0
    for rank, item in enumerate(recommended[:k], start=1):
        if item in relevant:
            hits += 1
            precision_sum += hits / float(rank)
    denom = min(len(relevant), k)
    return precision_sum / float(denom) if denom > 0 else 0.0


def intra_list_diversity(tracks: list[dict]) -> float:
    """Mean pairwise Euclidean distance in (valence, energy, danceability) space."""
    n = len(tracks)
    if n < 2:
        return 0.0
    total_dist = 0.0
    pairs = 0
    for i in range(n):
        a = tracks[i]
        for j in range(i + 1, n):
            b = tracks[j]
            dist = math.sqrt(
                (
                    (float(a["valence"]) - float(b["valence"])) ** 2
                    + (float(a["energy"]) - float(b["energy"])) ** 2
                    + (float(a["danceability"]) - float(b["danceability"])) ** 2
                )
                / 3.0
            )
            total_dist += dist
            pairs += 1
    return total_dist / float(pairs) if pairs else 0.0


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((p / 100.0) * len(ordered))) - 1))
    return ordered[idx]


# --- Tier 1: Engineering Constraint, Diversity, Coverage & Latency Benchmark ---


def evaluate_engineering_constraints(db: Session, *, k: int = 12) -> dict:
    status = catalog_service.status(db)
    scenario_results: list[dict] = []
    unique_tracks: set[str] = set()
    retrieval_latencies: list[float] = []
    ranking_latencies: list[float] = []

    for name, target, context, languages in ENGINEERING_SCENARIOS:
        t0 = time.perf_counter()
        candidates = catalog_service.retrieve(
            db,
            target=target,
            strict_languages=languages or None,
            count_hint=k,
        )
        t1 = time.perf_counter()
        ranked = recommendation_engine.rank(
            candidates=candidates,
            source=target,
            target=target,
            context=context,
            exploration=0.45,
            count=k,
            strict_languages=languages or None,
            taste_profile=UserTasteProfile(),
        )
        t2 = time.perf_counter()

        retrieval_ms = (t1 - t0) * 1000.0
        ranking_ms = (t2 - t1) * 1000.0
        retrieval_latencies.append(retrieval_ms)
        ranking_latencies.append(ranking_ms)

        unique_tracks.update(item["track_id"] for item in ranked)
        artist_counts = Counter(item["artist_name"] for item in ranked)
        genre_count = len({item["genre"] for item in ranked})
        lang_precision = (
            sum(item["language"] in languages for item in ranked) / len(ranked)
            if (ranked and languages)
            else (1.0 if ranked else 0.0)
        )
        mean_target = (
            mean(item["score_breakdown"]["target_mood"] for item in ranked) if ranked else 0.0
        )
        mean_energy = mean(item["energy"] for item in ranked) if ranked else 0.0
        mean_novelty = mean(1.0 - item["familiarity"] for item in ranked) if ranked else 0.0
        ild = intra_list_diversity(ranked)

        scenario_results.append(
            {
                "scenario": name,
                "context": context.value,
                "strict_languages": languages,
                "candidate_pool_size": len(candidates),
                "returned": len(ranked),
                "language_constraint_precision": round(lang_precision, 4),
                "unique_artist_ratio": round(len(artist_counts) / max(1, len(ranked)), 4),
                "unique_genres": genre_count,
                "max_tracks_per_artist": max(artist_counts.values(), default=0),
                "mean_target_mood_similarity": round(mean_target, 4),
                "mean_energy": round(mean_energy, 4),
                "mean_novelty": round(mean_novelty, 4),
                "intra_list_diversity": round(ild, 4),
                "retrieval_ms": round(retrieval_ms, 2),
                "ranking_ms": round(ranking_ms, 2),
            }
        )

    gym_energy = next(
        (row["mean_energy"] for row in scenario_results if row["scenario"] == "gym_boost_any"),
        0.0,
    )
    study_energy = next(
        (row["mean_energy"] for row in scenario_results if row["scenario"] == "study_focus_any"),
        0.0,
    )

    return {
        "evaluation_type": "engineering_constraints_and_diversity",
        "note": (
            "Deterministic constraint, diversity, coverage, and latency diagnostics. "
            "These validate engineering behavior and must NOT be reported as user-relevance metrics."
        ),
        "catalog_tracks": status.total_tracks,
        "using_full_catalog": status.using_full_catalog,
        "k": k,
        "scenario_catalog_coverage": round(len(unique_tracks) / max(1, status.total_tracks), 6),
        "context_separation_check": {
            "gym_mean_energy": gym_energy,
            "studying_mean_energy": study_energy,
            "gym_exceeds_studying": gym_energy > study_energy,
        },
        "latency_ms": {
            "retrieval_p50": round(_percentile(retrieval_latencies, 50), 2),
            "retrieval_p95": round(_percentile(retrieval_latencies, 95), 2),
            "ranking_p50": round(_percentile(ranking_latencies, 50), 2),
            "ranking_p95": round(_percentile(ranking_latencies, 95), 2),
        },
        "scenario_results": scenario_results,
    }


# --- Tier 2: Chronological Held-Out Implicit-Feedback Evaluation ---


def _build_profile_from_rows(
    rows: list[tuple[Feedback, TrackCatalog, MoodSession]],
    *,
    reference_time: datetime,
) -> UserTasteProfile:
    """Build a taste profile strictly from a historical slice to prevent temporal leakage."""
    profile = UserTasteProfile()
    if not rows:
        return profile

    positive_sum = {f: 0.0 for f in FEATURES}
    positive_weight = 0.0
    negative_sum = {f: 0.0 for f in FEATURES}
    negative_weight = 0.0
    genre_raw: dict[str, float] = {}
    language_raw: dict[str, float] = {}
    artist_raw: dict[str, float] = {}
    context_raw: dict[str, float] = {}
    context_feature_sums: dict[str, dict[str, float]] = {}
    context_positive_weight: dict[str, float] = {}

    for feedback, track, mood_session in rows:
        base_weight = ACTION_WEIGHTS.get(feedback.action, 0.0)
        if abs(base_weight) < 1e-8:
            continue
        created_at = _utc(feedback.created_at) or reference_time
        age_days = max(0.0, (reference_time - created_at).total_seconds() / 86400.0)
        recency = 0.5 ** (age_days / PERSONALIZATION_CONFIG.recency_half_life_days)
        weight = base_weight * recency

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
            context_positive_weight[context] = context_positive_weight.get(context, 0.0) + weight
            context_feature_sums.setdefault(context, {f: 0.0 for f in FEATURES})
            for feature in FEATURES:
                context_feature_sums[context][feature] += float(getattr(track, feature)) * weight
        else:
            profile.negative_count += 1
            mag = abs(weight)
            negative_weight += mag
            for feature in FEATURES:
                negative_sum[feature] += float(getattr(track, feature)) * mag

        profile.context_event_counts[context] = profile.context_event_counts.get(context, 0) + 1
        genre_raw[genre] = genre_raw.get(genre, 0.0) + weight
        language_raw[language] = language_raw.get(language, 0.0) + weight
        artist_raw[artist] = artist_raw.get(artist, 0.0) + weight
        context_raw[context] = context_raw.get(context, 0.0) + weight

    if positive_weight > 0:
        profile.positive_centroid = {
            f: round(positive_sum[f] / positive_weight, 6) for f in FEATURES
        }
    if negative_weight > 0:
        profile.negative_centroid = {
            f: round(negative_sum[f] / negative_weight, 6) for f in FEATURES
        }
    for ctx, w in context_positive_weight.items():
        if w > 0:
            profile.context_centroids[ctx] = {
                f: round(context_feature_sums[ctx][f] / w, 6) for f in FEATURES
            }
    profile.genre_affinity = _bounded_affinities(genre_raw, scale=PERSONALIZATION_CONFIG.affinity_scale)
    profile.language_affinity = _bounded_affinities(language_raw, scale=PERSONALIZATION_CONFIG.affinity_scale)
    profile.artist_affinity = _bounded_affinities(artist_raw, scale=PERSONALIZATION_CONFIG.artist_affinity_scale)
    profile.context_affinity = _bounded_affinities(context_raw, scale=PERSONALIZATION_CONFIG.affinity_scale)
    profile.weighted_event_mass = round(profile.weighted_event_mass, 6)
    return profile


def evaluate_chronological_offline_relevance(
    db: Session,
    *,
    k: int = 10,
    min_total_events: int = 30,
    min_user_events: int = 10,
    train_ratio: float = 0.70,
) -> dict:
    """Evaluate personalized ranking on strictly held-out future user feedback.

    Protocol (leakage-free):
      - Group deduplicated feedback events by user, sorted chronologically.
      - For each eligible user (>= min_user_events), split first `train_ratio`
        events into train and remaining events into held-out test.
      - Build taste profile strictly from train events (at the split timestamp).
      - Positive held-out relevance = tracks receiving `like` or `save` in test.
      - Candidate pool = catalog retrieval around the test mood target unioned
        with the user's held-out interaction items so recall/ranking quality is
        evaluated cleanly against realistic candidates.
      - Never fabricates metrics when real interaction counts fall below minima.
    """
    raw_rows = db.execute(
        select(Feedback, TrackCatalog, MoodSession)
        .join(RecommendationItem, Feedback.recommendation_item_id == RecommendationItem.id)
        .join(RecommendationLog, RecommendationItem.recommendation_id == RecommendationLog.id)
        .join(MoodSession, RecommendationLog.mood_session_id == MoodSession.id)
        .join(TrackCatalog, RecommendationItem.track_id == TrackCatalog.track_id)
        .order_by(Feedback.created_at.asc())
    ).all()

    by_user: dict[str, list[tuple[Feedback, TrackCatalog, MoodSession]]] = defaultdict(list)
    seen: set[tuple[str, str, str]] = set()
    for fb, trk, sess in raw_rows:
        key = (fb.user_id, fb.recommendation_item_id, fb.action)
        if key in seen:
            continue
        seen.add(key)
        by_user[fb.user_id].append((fb, trk, sess))

    total_events = sum(len(rows) for rows in by_user.values())
    if total_events < min_total_events:
        return {
            "evaluation_type": "chronological_heldout_implicit_feedback",
            "status": "insufficient_data",
            "k": k,
            "total_feedback_events": total_events,
            "minimum_total_events_required": min_total_events,
            "eligible_users": 0,
            "heldout_metrics": None,
            "note": (
                f"Only {total_events} deduplicated first-party feedback events exist "
                f"(minimum required: {min_total_events}). Offline user-relevance metrics "
                "(Precision@K, Recall@K, NDCG@K, MAP@K, HitRate@K, MRR@K) are intentionally "
                "withheld rather than fabricated."
            ),
        }

    p_scores: list[float] = []
    r_scores: list[float] = []
    ndcg_scores: list[float] = []
    map_scores: list[float] = []
    hit_scores: list[float] = []
    mrr_scores: list[float] = []
    eligible_users = 0

    for _user_id, rows in by_user.items():
        if len(rows) < min_user_events:
            continue
        split_idx = max(1, int(len(rows) * train_ratio))
        train_rows = rows[:split_idx]
        test_rows = rows[split_idx:]
        relevant_tracks = {
            trk.track_id
            for fb, trk, _ in test_rows
            if fb.action in POSITIVE_ACTIONS and fb.action != "open"
        }
        if not relevant_tracks:
            continue

        split_time = _utc(test_rows[0][0].created_at) or datetime.now(timezone.utc)
        train_profile = _build_profile_from_rows(train_rows, reference_time=split_time)

        # Evaluate at the held-out session mood/context
        _, _, test_session = test_rows[0]
        target = MoodPoint(
            valence=test_session.target_valence,
            arousal=test_session.target_arousal,
        )
        source = MoodPoint(
            valence=test_session.source_valence,
            arousal=test_session.source_arousal,
        )
        try:
            ctx = ListeningContext(test_session.context)
        except ValueError:
            ctx = ListeningContext.general

        retrieved = catalog_service.retrieve(db, target=target, count_hint=max(k, 12))
        by_id = {t.track_id: t for t in retrieved}
        for _, trk, _ in test_rows:
            by_id.setdefault(trk.track_id, trk)

        ranked = recommendation_engine.rank(
            candidates=list(by_id.values()),
            source=source,
            target=target,
            context=ctx,
            exploration=0.35,
            count=k,
            taste_profile=train_profile,
        )
        rec_ids = [item["track_id"] for item in ranked]

        eligible_users += 1
        p_scores.append(precision_at_k(rec_ids, relevant_tracks, k))
        r_scores.append(recall_at_k(rec_ids, relevant_tracks, k))
        ndcg_scores.append(ndcg_at_k(rec_ids, relevant_tracks, k))
        map_scores.append(average_precision_at_k(rec_ids, relevant_tracks, k))
        hit_scores.append(hit_rate_at_k(rec_ids, relevant_tracks, k))
        mrr_scores.append(mrr_at_k(rec_ids, relevant_tracks, k))

    if eligible_users == 0:
        return {
            "evaluation_type": "chronological_heldout_implicit_feedback",
            "status": "insufficient_data",
            "k": k,
            "total_feedback_events": total_events,
            "minimum_user_events_required": min_user_events,
            "eligible_users": 0,
            "heldout_metrics": None,
            "note": (
                "No individual user meets the chronological train/test minimum with held-out "
                "positive interactions yet. User-relevance metrics remain withheld."
            ),
        }

    return {
        "evaluation_type": "chronological_heldout_implicit_feedback",
        "status": "evaluated",
        "k": k,
        "train_ratio": train_ratio,
        "total_feedback_events": total_events,
        "eligible_users": eligible_users,
        "heldout_metrics": {
            f"precision@{k}": round(mean(p_scores), 4),
            f"recall@{k}": round(mean(r_scores), 4),
            f"ndcg@{k}": round(mean(ndcg_scores), 4),
            f"map@{k}": round(mean(map_scores), 4),
            f"hit_rate@{k}": round(mean(hit_scores), 4),
            f"mrr@{k}": round(mean(mrr_scores), 4),
        },
        "note": (
            "Computed strictly using chronological train/test splits where user taste profiles "
            "are fitted only on past events prior to the held-out evaluation window."
        ),
    }
