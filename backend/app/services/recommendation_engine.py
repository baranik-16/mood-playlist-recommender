from __future__ import annotations

import hashlib
import math
from collections import Counter

import numpy as np

from app.models import TrackCatalog
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.preference_profile import ExposureProfile, UserTasteProfile
from app.services.ranking_config import PERSONALIZATION_CONFIG, RANKING_CONFIG, RankingConfig


class RecommendationEngine:
    def __init__(self, config: RankingConfig = RANKING_CONFIG) -> None:
        self.config = config

    @property
    def algorithm_version(self) -> str:
        return self.config.algorithm_version

    @property
    def max_artist_occurrences(self) -> int:
        return self.config.max_artist_occurrences

    def rank(
        self,
        *,
        candidates: list[TrackCatalog],
        target: MoodPoint,
        context: ListeningContext,
        exploration: float,
        count: int,
        source: MoodPoint | None = None,
        preferred_genres: list[str] | None = None,
        preferred_languages: list[str] | None = None,
        strict_languages: list[str] | None = None,
        taste_profile: UserTasteProfile | None = None,
        exposure_profile: ExposureProfile | None = None,
    ) -> list[dict]:
        preferred_languages = [item.lower() for item in (preferred_languages or [])]
        strict_languages = [item.lower() for item in (strict_languages or [])]
        preferred_genres = [item.lower() for item in (preferred_genres or [])]
        taste_profile = taste_profile or UserTasteProfile()
        exposure_profile = exposure_profile or ExposureProfile()
        source = source or target
        exploration = min(1.0, max(0.0, float(exploration)))

        strict_set = set(strict_languages)
        filtered = [
            track
            for track in candidates
            if not strict_set or (track.language or "unknown").lower() in strict_set
        ]
        if not filtered:
            return []

        scored, mmr_features = self._score_candidates_vectorized(
            tracks=filtered,
            source=source,
            target=target,
            context=context,
            exploration=exploration,
            preferred_genres=set(preferred_genres),
            preferred_languages=set(preferred_languages),
            strict_languages=strict_set,
            taste_profile=taste_profile,
            exposure_profile=exposure_profile,
        )

        # Sort once by base_score descending (keep parallel feature matrix aligned).
        order = sorted(range(len(scored)), key=lambda idx: scored[idx]["base_score"], reverse=True)
        scored = [scored[idx] for idx in order]
        mmr_features = mmr_features[order]

        # Explicit language in the prompt/session is a hard filter. Saved
        # preferences are a softer quota: at least half of the list should come
        # from selected languages when matching candidates exist.
        if strict_languages:
            selected = self._diverse_select(scored, mmr_features, count, exploration)
        else:
            available_langs = {item["language"] for item in scored}
            valid_preferences = [lang for lang in preferred_languages if lang in available_langs]
            if valid_preferences:
                preferred_set = set(valid_preferences)
                preferred_slots = max(1, math.ceil(count * self.config.preferred_language_min_share))
                pref_indices = [
                    idx for idx, item in enumerate(scored) if item["language"] in preferred_set
                ]
                pref_pool = [scored[idx] for idx in pref_indices]
                pref_feats = mmr_features[pref_indices]
                selected, selected_feats = self._diverse_select_with_features(
                    pref_pool, pref_feats, preferred_slots, exploration
                )

                selected_ids = {item["track_id"] for item in selected}
                rem_indices = [
                    idx for idx, item in enumerate(scored) if item["track_id"] not in selected_ids
                ]
                rem_pool = [scored[idx] for idx in rem_indices]
                rem_feats = mmr_features[rem_indices] if rem_indices else np.empty((0, 4), dtype=np.float64)
                extra, _ = self._diverse_select_with_features(
                    rem_pool,
                    rem_feats,
                    max(0, count - len(selected)),
                    exploration,
                    already_selected=selected,
                    already_features=selected_feats,
                )
                selected.extend(extra)
            else:
                selected = self._diverse_select(scored, mmr_features, count, exploration)

        output: list[dict] = []
        for item in selected[:count]:
            public = dict(item)
            public["explanation"] = self._explain(public)
            public.pop("_track", None)
            public.pop("base_score", None)
            profile_events = int(public.pop("_profile_events", 0))
            public.pop("_profile_strength", None)
            public.pop("_context_events", None)
            public["personalized"] = profile_events > 0
            public["feedback_events_used"] = profile_events
            public["personalization_strength"] = round(taste_profile.strength, 3)
            output.append(public)
        return output

    def _score_candidates_vectorized(
        self,
        *,
        tracks: list[TrackCatalog],
        source: MoodPoint,
        target: MoodPoint,
        context: ListeningContext,
        exploration: float,
        preferred_genres: set[str],
        preferred_languages: set[str],
        strict_languages: set[str],
        taste_profile: UserTasteProfile,
        exposure_profile: ExposureProfile,
    ) -> tuple[list[dict], np.ndarray]:
        n = len(tracks)
        valence = np.fromiter((float(t.valence) for t in tracks), dtype=np.float64, count=n)
        energy = np.fromiter((float(t.energy) for t in tracks), dtype=np.float64, count=n)
        dance = np.fromiter((float(t.danceability) for t in tracks), dtype=np.float64, count=n)
        acoustic = np.fromiter((float(t.acousticness) for t in tracks), dtype=np.float64, count=n)
        instrumental = np.fromiter((float(t.instrumentalness) for t in tracks), dtype=np.float64, count=n)
        speech = np.fromiter((float(t.speechiness) for t in tracks), dtype=np.float64, count=n)
        familiarity = np.clip(
            np.fromiter((float(t.familiarity) for t in tracks), dtype=np.float64, count=n),
            0.0,
            1.0,
        )
        popularity = np.clip(
            np.fromiter((float(t.popularity) for t in tracks), dtype=np.float64, count=n) / 100.0,
            0.0,
            1.0,
        )

        # 6-D feature matrix for taste similarity, and 4-D slice for MMR diversity
        feat6 = np.column_stack((valence, energy, dance, acoustic, instrumental, speech))
        mmr_features = feat6[:, :4]

        inv_sqrt2 = 1.0 / math.sqrt(2.0)
        target_match = np.maximum(
            0.0,
            1.0 - np.hypot(valence - target.valence, energy - target.arousal) * inv_sqrt2,
        )
        source_match = np.maximum(
            0.0,
            1.0 - np.hypot(valence - source.valence, energy - source.arousal) * inv_sqrt2,
        )

        # Context compatibility
        context_key = context.value
        rule = self.config.context_rules.get(context_key)
        if rule is not None:
            fallback_ctx = np.minimum(
                rule.cap,
                rule.bias
                + rule.inv_energy * (1.0 - energy)
                + rule.energy * energy
                + rule.danceability * dance
                + rule.acousticness * acoustic
                + rule.instrumentalness * instrumental
                + rule.inv_speechiness * (1.0 - speech),
            )
        elif context == ListeningContext.general:
            fallback_ctx = np.full(n, self.config.general_context_default, dtype=np.float64)
        else:
            fallback_ctx = np.full(n, self.config.unknown_context_default, dtype=np.float64)

        has_context = np.fromiter(
            (context_key in (t.contexts or ("general",)) for t in tracks),
            dtype=bool,
            count=n,
        )
        context_match = np.where(has_context, 1.0, fallback_ctx)

        # Taste match (saved preferences + learned centroids/affinities)
        languages = [(t.language or "unknown").lower() for t in tracks]
        genres = [(t.genre or "general").lower() for t in tracks]
        artists = [(t.artist_name or "unknown").strip().lower() for t in tracks]

        base_taste = np.full(n, 0.50, dtype=np.float64)
        if preferred_genres:
            base_taste += 0.16 * np.fromiter((g in preferred_genres for g in genres), dtype=np.float64, count=n)
        if preferred_languages:
            base_taste += 0.12 * np.fromiter(
                (lang in preferred_languages for lang in languages), dtype=np.float64, count=n
            )

        learned = np.full(n, 0.50, dtype=np.float64)
        if taste_profile.positive_centroid:
            pos_sim = self._centroid_similarity(feat6, taste_profile.positive_centroid)
            learned += 0.30 * (pos_sim - 0.5)
        if taste_profile.negative_centroid:
            neg_sim = self._centroid_similarity(feat6, taste_profile.negative_centroid)
            learned -= 0.24 * (neg_sim - 0.5)

        context_centroid = taste_profile.context_centroids.get(context_key)
        context_events = taste_profile.context_event_counts.get(context_key, 0)
        if context_centroid and context_events > 0:
            ctx_confidence = min(1.0, context_events / PERSONALIZATION_CONFIG.context_confidence_events)
            ctx_sim = self._centroid_similarity(feat6, context_centroid)
            learned += 0.22 * ctx_confidence * (ctx_sim - 0.5)

        if taste_profile.genre_affinity:
            learned += 0.10 * np.fromiter(
                (taste_profile.genre_affinity.get(g, 0.0) for g in genres), dtype=np.float64, count=n
            )
        if taste_profile.language_affinity:
            learned += 0.06 * np.fromiter(
                (taste_profile.language_affinity.get(lang, 0.0) for lang in languages),
                dtype=np.float64,
                count=n,
            )
        if taste_profile.artist_affinity:
            learned += 0.13 * np.fromiter(
                (taste_profile.artist_affinity.get(a, 0.0) for a in artists), dtype=np.float64, count=n
            )
        ctx_aff = taste_profile.context_affinity.get(context_key, 0.0)
        if ctx_aff:
            learned += 0.06 * ctx_aff
        learned = np.clip(learned, 0.0, 1.0)

        strength = taste_profile.strength
        taste_match = np.clip((1.0 - strength) * base_taste + strength * learned, 0.0, 1.0)

        # Language match
        if strict_languages:
            language_match = np.fromiter(
                (1.0 if lang in strict_languages else 0.0 for lang in languages),
                dtype=np.float64,
                count=n,
            )
        elif preferred_languages:
            language_match = np.fromiter(
                (1.0 if lang in preferred_languages else (0.46 if lang == "unknown" else 0.58) for lang in languages),
                dtype=np.float64,
                count=n,
            )
        else:
            language_match = np.fromiter(
                (0.72 if lang == "unknown" else 0.82 for lang in languages),
                dtype=np.float64,
                count=n,
            )

        # Discovery & repeat freshness
        discovery = (1.0 - exploration) * familiarity + exploration * (1.0 - familiarity)

        sensitivity = 0.40 + 0.60 * exploration
        if exposure_profile.track_exposure or exposure_profile.artist_exposure:
            track_exp = np.fromiter(
                (exposure_profile.track_exposure.get(t.track_id, 0.0) for t in tracks),
                dtype=np.float64,
                count=n,
            )
            artist_exp = np.fromiter(
                (exposure_profile.artist_exposure.get(a, 0.0) for a in artists),
                dtype=np.float64,
                count=n,
            )
            repeat_pressure = np.minimum(1.0, 0.78 * track_exp + 0.22 * artist_exp)
            repeat_freshness = np.clip(1.0 - repeat_pressure * sensitivity, 0.0, 1.0)
        else:
            repeat_freshness = np.ones(n, dtype=np.float64)

        w = self.config.weights
        ties = np.fromiter(
            (int(hashlib.sha1(t.track_id.encode()).hexdigest()[:6], 16) / 0xFFFFFF for t in tracks),
            dtype=np.float64,
            count=n,
        )
        base_scores = np.minimum(
            1.0,
            w.target_mood * target_match
            + w.source_continuity * source_match
            + w.context_match * context_match
            + w.taste_match * taste_match
            + w.language_match * language_match
            + w.discovery * discovery
            + w.repeat_freshness * repeat_freshness
            + w.quality * popularity
            + ties * 0.0001,
        )

        scored: list[dict] = []
        for i, track in enumerate(tracks):
            bs = float(base_scores[i])
            scored.append(
                {
                    "track_id": track.track_id,
                    "track_name": track.track_name,
                    "artist_name": track.artist_name,
                    "spotify_url": None,
                    "base_score": bs,
                    "final_score": round(bs, 4),
                    "score_breakdown": {
                        "target_mood": round(float(target_match[i]), 3),
                        "source_continuity": round(float(source_match[i]), 3),
                        "context_match": round(float(context_match[i]), 3),
                        "taste_match": round(float(taste_match[i]), 3),
                        "language_match": round(float(language_match[i]), 3),
                        "discovery": round(float(discovery[i]), 3),
                        "repeat_freshness": round(float(repeat_freshness[i]), 3),
                        "diversity": 1.0,
                    },
                    "explanation": "",
                    "valence": track.valence,
                    "energy": track.energy,
                    "danceability": track.danceability,
                    "familiarity": track.familiarity,
                    "language": languages[i],
                    "genre": genres[i],
                    "feature_source": track.feature_source,
                    "popularity": track.popularity,
                    "contexts": list(track.contexts or []),
                    "_track": track,
                    "_profile_events": taste_profile.event_count,
                    "_profile_strength": taste_profile.strength,
                    "_context_events": context_events,
                }
            )
        return scored, mmr_features

    @staticmethod
    def _centroid_similarity(feat6: np.ndarray, centroid: dict[str, float]) -> np.ndarray:
        keys = ("valence", "energy", "danceability", "acousticness", "instrumentalness", "speechiness")
        diffs = np.zeros_like(feat6)
        for col, key in enumerate(keys):
            if key in centroid:
                diffs[:, col] = feat6[:, col] - float(centroid[key])
        rmse = np.sqrt(np.mean(diffs * diffs, axis=1))
        return np.maximum(0.0, 1.0 - rmse)

    def _diverse_select(
        self,
        pool: list[dict],
        features: np.ndarray,
        count: int,
        exploration: float,
    ) -> list[dict]:
        selected, _ = self._diverse_select_with_features(pool, features, count, exploration)
        return selected

    def _diverse_select_with_features(
        self,
        pool: list[dict],
        features: np.ndarray,
        count: int,
        exploration: float,
        already_selected: list[dict] | None = None,
        already_features: np.ndarray | None = None,
    ) -> tuple[list[dict], np.ndarray]:
        if count <= 0 or not pool:
            return [], np.empty((0, 4), dtype=np.float64)

        n = len(pool)
        base_scores = np.fromiter((item["base_score"] for item in pool), dtype=np.float64, count=n)
        artists = [item["artist_name"].lower() for item in pool]
        genres = [item["genre"] for item in pool]
        artist_counts = Counter(item["artist_name"].lower() for item in (already_selected or []))

        available = np.ones(n, dtype=bool)
        if already_selected:
            existing_ids = {item["track_id"] for item in already_selected}
            for idx, item in enumerate(pool):
                if item["track_id"] in existing_ids:
                    available[idx] = False

        # Incremental max-similarity vector avoids O(K^2 * N) recomputation.
        max_sim = np.zeros(n, dtype=np.float64)
        if already_selected and already_features is not None and len(already_selected) > 0:
            for prev_item, prev_feat in zip(already_selected, already_features):
                sim = self._vector_similarity_to_one(
                    features, artists, genres, prev_feat, prev_item["artist_name"].lower(), prev_item["genre"]
                )
                max_sim = np.maximum(max_sim, sim)

        relevance_weight = self.config.mmr_base_relevance - self.config.mmr_exploration_span * exploration
        diversity_weight = 1.0 - relevance_weight

        output: list[dict] = []
        chosen_indices: list[int] = []
        has_any_selected = bool(already_selected)

        while len(output) < count and np.any(available):
            # Enforce max_artist_occurrences while eligible alternatives remain.
            eligible = available & np.fromiter(
                (artist_counts[a] < self.max_artist_occurrences for a in artists),
                dtype=bool,
                count=n,
            )
            mask = eligible if np.any(eligible) else available

            diversity = np.ones(n, dtype=np.float64) if not has_any_selected else np.maximum(0.0, 1.0 - max_sim)
            mmr = relevance_weight * base_scores + diversity_weight * diversity
            mmr_masked = np.where(mask, mmr, -np.inf)
            best_idx = int(np.argmax(mmr_masked))
            if not np.isfinite(mmr_masked[best_idx]):
                break

            chosen = dict(pool[best_idx])
            chosen["score_breakdown"] = dict(chosen["score_breakdown"])
            chosen["score_breakdown"]["diversity"] = round(float(diversity[best_idx]), 3)
            output.append(chosen)
            chosen_indices.append(best_idx)
            available[best_idx] = False
            artist_counts[artists[best_idx]] += 1
            has_any_selected = True

            if len(output) < count and np.any(available):
                sim = self._vector_similarity_to_one(
                    features, artists, genres, features[best_idx], artists[best_idx], genres[best_idx]
                )
                max_sim = np.maximum(max_sim, sim)

        chosen_feats = features[chosen_indices] if chosen_indices else np.empty((0, 4), dtype=np.float64)
        return output, chosen_feats

    def _vector_similarity_to_one(
        self,
        features: np.ndarray,
        artists: list[str],
        genres: list[str],
        ref_feat: np.ndarray,
        ref_artist: str,
        ref_genre: str,
    ) -> np.ndarray:
        diffs = features - ref_feat
        dist = np.sqrt(np.mean(diffs * diffs, axis=1))
        sim = np.maximum(0.0, 1.0 - dist)
        same_artist = np.fromiter((a == ref_artist for a in artists), dtype=bool, count=len(artists))
        same_genre = np.fromiter((g == ref_genre for g in genres), dtype=bool, count=len(genres))
        sim = np.where(same_artist, np.maximum(sim, self.config.same_artist_similarity_floor), sim)
        sim = np.where(
            (~same_artist) & same_genre,
            np.maximum(sim, self.config.same_genre_similarity_floor),
            sim,
        )
        return sim

    @staticmethod
    def _explain(item: dict) -> str:
        scores = item["score_breakdown"]
        parts: list[str] = []
        if scores["target_mood"] >= 0.86:
            parts.append("its valence-energy profile is very close to your target mood")
        else:
            parts.append("its mood profile aligns with the direction of your target state")

        if scores["context_match"] >= 0.85:
            parts.append("it strongly fits this listening context")
        if scores["language_match"] >= 0.95 and item["language"] != "unknown":
            parts.append(f"it satisfies your {item['language'].title()} music preference")
        if scores["taste_match"] >= 0.68 and item.get("_profile_events", 0) > 0:
            if item.get("_context_events", 0) >= 3:
                parts.append("your feedback history in this context favors similar music")
            else:
                parts.append("it matches your learned taste profile")
        if scores["repeat_freshness"] >= 0.88:
            parts.append("it avoids tracks and artists you were shown very recently")
        if scores["discovery"] >= 0.70:
            parts.append("it fits your current familiarity/discovery setting")
        if scores["diversity"] >= 0.55:
            parts.append("it adds variety compared with tracks already selected")

        provenance = (
            "dataset-derived audio features"
            if item.get("feature_source") == "kaggle_audio_features"
            else "curated development mood features"
        )
        return "; ".join(parts).capitalize() + f". Ranking used {provenance}."


recommendation_engine = RecommendationEngine()
