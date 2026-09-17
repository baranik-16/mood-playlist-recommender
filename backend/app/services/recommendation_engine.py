from __future__ import annotations

import hashlib
import math
from collections import Counter

from app.models import TrackCatalog
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.preference_profile import ExposureProfile, UserTasteProfile


class RecommendationEngine:
    algorithm_version = "hybrid-mood-ranker-v6-personalized"
    max_artist_occurrences = 2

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

        filtered = [
            track
            for track in candidates
            if not strict_languages or track.language.lower() in strict_languages
        ]
        if not filtered:
            return []

        scored = [
            self._score_track(
                track=track,
                source=source,
                target=target,
                context=context,
                exploration=exploration,
                preferred_genres=preferred_genres,
                preferred_languages=preferred_languages,
                strict_languages=strict_languages,
                taste_profile=taste_profile,
                exposure_profile=exposure_profile,
            )
            for track in filtered
        ]
        scored.sort(key=lambda item: item["base_score"], reverse=True)

        # Explicit language in the prompt/session is a hard filter. Saved
        # preferences are a softer quota: at least half of the list should come
        # from selected languages when matching candidates exist.
        if strict_languages:
            selected = self._diverse_select(scored, count, exploration)
        else:
            valid_preferences = [
                language
                for language in preferred_languages
                if any(item["language"] == language for item in scored)
            ]
            if valid_preferences:
                preferred_slots = max(1, math.ceil(count * 0.50))
                preferred_pool = [
                    item for item in scored if item["language"] in valid_preferences
                ]
                selected = self._diverse_select(
                    preferred_pool, preferred_slots, exploration
                )
                selected_ids = {item["track_id"] for item in selected}
                remaining = [
                    item for item in scored if item["track_id"] not in selected_ids
                ]
                selected.extend(
                    self._diverse_select(
                        remaining,
                        max(0, count - len(selected)),
                        exploration,
                        already_selected=selected,
                    )
                )
            else:
                selected = self._diverse_select(scored, count, exploration)

        output: list[dict] = []
        for item in selected[:count]:
            public = dict(item)
            public["explanation"] = self._explain(public)
            public.pop("_track", None)
            public.pop("base_score", None)
            profile_events = int(public.pop("_profile_events", 0))
            public["personalized"] = profile_events > 0
            public["feedback_events_used"] = profile_events
            public["personalization_strength"] = round(taste_profile.strength, 3)
            output.append(public)
        return output

    @staticmethod
    def _mood_similarity(point: MoodPoint, track: TrackCatalog) -> float:
        distance = math.sqrt(
            (point.valence - track.valence) ** 2
            + (point.arousal - track.energy) ** 2
        )
        return max(0.0, 1.0 - distance / math.sqrt(2.0))

    @staticmethod
    def _feature_similarity(track: TrackCatalog, centroid: dict[str, float]) -> float:
        values = (
            (track.valence, centroid.get("valence", track.valence)),
            (track.energy, centroid.get("energy", track.energy)),
            (track.danceability, centroid.get("danceability", track.danceability)),
            (track.acousticness, centroid.get("acousticness", track.acousticness)),
            (
                track.instrumentalness,
                centroid.get("instrumentalness", track.instrumentalness),
            ),
            (track.speechiness, centroid.get("speechiness", track.speechiness)),
        )
        distance = math.sqrt(sum((a - b) ** 2 for a, b in values) / len(values))
        return max(0.0, 1.0 - distance)

    def _taste_match(
        self,
        track: TrackCatalog,
        preferred_genres: list[str],
        preferred_languages: list[str],
        taste_profile: UserTasteProfile,
        context: ListeningContext,
    ) -> float:
        genre = track.genre.lower()
        language = track.language.lower()
        artist = track.artist_name.strip().lower()
        context_key = context.value

        base = 0.50
        if preferred_genres and genre in preferred_genres:
            base += 0.16
        if preferred_languages and language in preferred_languages:
            base += 0.12

        learned = 0.50
        if taste_profile.positive_centroid:
            learned += 0.30 * (
                self._feature_similarity(track, taste_profile.positive_centroid) - 0.5
            )
        if taste_profile.negative_centroid:
            learned -= 0.24 * (
                self._feature_similarity(track, taste_profile.negative_centroid) - 0.5
            )

        context_centroid = taste_profile.context_centroids.get(context_key)
        context_events = taste_profile.context_event_counts.get(context_key, 0)
        if context_centroid and context_events > 0:
            context_confidence = min(1.0, context_events / 8.0)
            learned += 0.22 * context_confidence * (
                self._feature_similarity(track, context_centroid) - 0.5
            )

        learned += 0.10 * taste_profile.genre_affinity.get(genre, 0.0)
        learned += 0.06 * taste_profile.language_affinity.get(language, 0.0)
        learned += 0.13 * taste_profile.artist_affinity.get(artist, 0.0)
        learned += 0.06 * taste_profile.context_affinity.get(context_key, 0.0)
        learned = min(1.0, max(0.0, learned))

        # Gradually trust behavioral personalization as first-party feedback
        # accumulates; cold-start users remain driven by mood/context/preferences.
        strength = taste_profile.strength
        return min(1.0, max(0.0, (1.0 - strength) * base + strength * learned))

    @staticmethod
    def _context_match(track: TrackCatalog, context: ListeningContext) -> float:
        contexts = set(track.contexts or ["general"])
        if context.value in contexts:
            return 1.0
        if context == ListeningContext.general:
            return 0.74

        if context in {ListeningContext.studying, ListeningContext.working}:
            return min(
                0.88,
                0.35
                + 0.28 * (1.0 - track.energy)
                + 0.18 * track.instrumentalness
                + 0.12 * track.acousticness,
            )
        if context == ListeningContext.sleeping:
            return min(
                0.88,
                0.30 + 0.38 * (1.0 - track.energy) + 0.18 * track.acousticness,
            )
        if context in {ListeningContext.gym, ListeningContext.party}:
            return min(0.92, 0.30 + 0.34 * track.energy + 0.24 * track.danceability)
        if context in {
            ListeningContext.driving,
            ListeningContext.walking,
            ListeningContext.commute,
        }:
            return min(0.88, 0.38 + 0.25 * track.energy + 0.20 * track.danceability)
        if context == ListeningContext.relaxing:
            return min(
                0.90,
                0.38 + 0.30 * (1.0 - track.energy) + 0.18 * track.acousticness,
            )
        return 0.40

    @staticmethod
    def _language_match(
        track: TrackCatalog,
        preferred_languages: list[str],
        strict_languages: list[str],
    ) -> float:
        if strict_languages:
            return 1.0 if track.language in strict_languages else 0.0
        if preferred_languages:
            if track.language in preferred_languages:
                return 1.0
            if track.language == "unknown":
                return 0.46
            return 0.58
        return 0.72 if track.language == "unknown" else 0.82

    @staticmethod
    def _discovery_score(track: TrackCatalog, exploration: float) -> float:
        familiarity = min(1.0, max(0.0, track.familiarity))
        novelty = 1.0 - familiarity
        return (1.0 - exploration) * familiarity + exploration * novelty

    def _score_track(
        self,
        *,
        track: TrackCatalog,
        source: MoodPoint,
        target: MoodPoint,
        context: ListeningContext,
        exploration: float,
        preferred_genres: list[str],
        preferred_languages: list[str],
        strict_languages: list[str],
        taste_profile: UserTasteProfile,
        exposure_profile: ExposureProfile,
    ) -> dict:
        target_match = self._mood_similarity(target, track)
        source_match = self._mood_similarity(source, track)
        context_match = self._context_match(track, context)
        taste_match = self._taste_match(
            track,
            preferred_genres,
            preferred_languages,
            taste_profile,
            context,
        )
        language_match = self._language_match(
            track, preferred_languages, strict_languages
        )
        discovery = self._discovery_score(track, exploration)
        repeat_freshness = exposure_profile.freshness(track, exploration)
        quality = min(1.0, max(0.0, track.popularity / 100.0))

        base_score = (
            0.38 * target_match
            + 0.06 * source_match
            + 0.14 * context_match
            + 0.18 * taste_match
            + 0.08 * language_match
            + 0.07 * discovery
            + 0.06 * repeat_freshness
            + 0.03 * quality
        )
        tie = int(hashlib.sha1(track.track_id.encode()).hexdigest()[:6], 16) / 0xFFFFFF
        base_score = min(1.0, base_score + tie * 0.0001)

        return {
            "track_id": track.track_id,
            "track_name": track.track_name,
            "artist_name": track.artist_name,
            "spotify_url": None,
            "base_score": base_score,
            "final_score": round(base_score, 4),
            "score_breakdown": {
                "target_mood": round(target_match, 3),
                "source_continuity": round(source_match, 3),
                "context_match": round(context_match, 3),
                "taste_match": round(taste_match, 3),
                "language_match": round(language_match, 3),
                "discovery": round(discovery, 3),
                "repeat_freshness": round(repeat_freshness, 3),
                "diversity": 1.0,
            },
            "explanation": "",
            "valence": track.valence,
            "energy": track.energy,
            "danceability": track.danceability,
            "familiarity": track.familiarity,
            "language": track.language,
            "genre": track.genre,
            "feature_source": track.feature_source,
            "popularity": track.popularity,
            "contexts": list(track.contexts or []),
            "_track": track,
            "_profile_events": taste_profile.event_count,
            "_profile_strength": taste_profile.strength,
            "_context_events": taste_profile.context_event_counts.get(context.value, 0),
        }

    @staticmethod
    def _pair_diversity(candidate: dict, selected: list[dict]) -> float:
        if not selected:
            return 1.0
        track = candidate["_track"]
        best_similarity = 0.0
        for chosen in selected:
            other = chosen["_track"]
            feature_distance = math.sqrt(
                (
                    (track.valence - other.valence) ** 2
                    + (track.energy - other.energy) ** 2
                    + (track.danceability - other.danceability) ** 2
                    + (track.acousticness - other.acousticness) ** 2
                )
                / 4.0
            )
            feature_similarity = max(0.0, 1.0 - feature_distance)
            if track.artist_name.lower() == other.artist_name.lower():
                feature_similarity = max(feature_similarity, 0.98)
            elif track.genre == other.genre:
                feature_similarity = max(feature_similarity, 0.76)
            best_similarity = max(best_similarity, feature_similarity)
        return max(0.0, 1.0 - best_similarity)

    def _diverse_select(
        self,
        pool: list[dict],
        count: int,
        exploration: float,
        already_selected: list[dict] | None = None,
    ) -> list[dict]:
        if count <= 0 or not pool:
            return []

        selected: list[dict] = list(already_selected or [])
        output: list[dict] = []
        remaining = [item.copy() for item in pool]
        selected_ids = {item["track_id"] for item in selected}
        remaining = [item for item in remaining if item["track_id"] not in selected_ids]
        artist_counts = Counter(item["artist_name"].lower() for item in selected)

        relevance_weight = 0.88 - 0.18 * exploration

        while remaining and len(output) < count:
            eligible = [
                item
                for item in remaining
                if artist_counts[item["artist_name"].lower()] < self.max_artist_occurrences
            ]
            if not eligible:
                eligible = remaining

            best = None
            best_mmr = -1.0
            best_diversity = 1.0
            for item in eligible:
                diversity = self._pair_diversity(item, selected + output)
                mmr = (
                    relevance_weight * item["base_score"]
                    + (1.0 - relevance_weight) * diversity
                )
                if mmr > best_mmr:
                    best = item
                    best_mmr = mmr
                    best_diversity = diversity
            if best is None:
                break

            best["score_breakdown"] = dict(best["score_breakdown"])
            best["score_breakdown"]["diversity"] = round(best_diversity, 3)
            output.append(best)
            artist_counts[best["artist_name"].lower()] += 1
            remaining = [item for item in remaining if item["track_id"] != best["track_id"]]

        return output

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
