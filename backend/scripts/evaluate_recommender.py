from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.schemas.mood import ListeningContext, MoodPoint  # noqa: E402
from app.services.catalog import catalog_service  # noqa: E402
from app.services.preference_profile import UserTasteProfile  # noqa: E402
from app.services.recommendation_engine import recommendation_engine  # noqa: E402


SCENARIOS = [
    ("calm_tamil", MoodPoint(valence=0.58, arousal=0.25), ListeningContext.relaxing, ["tamil"]),
    ("sad_hindi", MoodPoint(valence=0.24, arousal=0.28), ListeningContext.relaxing, ["hindi"]),
    ("energetic_telugu", MoodPoint(valence=0.82, arousal=0.88), ListeningContext.gym, ["telugu"]),
    ("upbeat_english", MoodPoint(valence=0.84, arousal=0.74), ListeningContext.driving, ["english"]),
]


def main() -> int:
    Base.metadata.create_all(bind=engine)
    results = []
    unique_tracks: set[str] = set()
    with SessionLocal() as db:
        status = catalog_service.status(db)
        for name, target, context, languages in SCENARIOS:
            candidates = catalog_service.retrieve(
                db,
                target=target,
                strict_languages=languages,
                count_hint=12,
            )
            ranked = recommendation_engine.rank(
                candidates=candidates,
                source=target,
                target=target,
                context=context,
                exploration=0.45,
                count=12,
                strict_languages=languages,
                taste_profile=UserTasteProfile(),
            )
            unique_tracks.update(item["track_id"] for item in ranked)
            artist_counts = Counter(item["artist_name"] for item in ranked)
            genre_count = len({item["genre"] for item in ranked})
            lang_precision = (
                sum(item["language"] in languages for item in ranked) / len(ranked)
                if ranked
                else 0.0
            )
            mean_target = (
                sum(item["score_breakdown"]["target_mood"] for item in ranked) / len(ranked)
                if ranked
                else 0.0
            )
            results.append(
                {
                    "scenario": name,
                    "returned": len(ranked),
                    "language_constraint_precision": round(lang_precision, 4),
                    "unique_artist_ratio": round(len(artist_counts) / max(1, len(ranked)), 4),
                    "unique_genres": genre_count,
                    "max_tracks_per_artist": max(artist_counts.values(), default=0),
                    "mean_target_mood_similarity": round(mean_target, 4),
                }
            )

    payload = {
        "note": (
            "These are deterministic constraint/diversity sanity metrics, not user-relevance metrics. "
            "Precision@K/Recall@K/NDCG@K require held-out real interaction relevance and should not be claimed until enough feedback exists."
        ),
        "catalog_tracks": status.total_tracks,
        "using_full_catalog": status.using_full_catalog,
        "scenario_results": results,
        "scenario_catalog_coverage": round(len(unique_tracks) / max(1, status.total_tracks), 6),
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
