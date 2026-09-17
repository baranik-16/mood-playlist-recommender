from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models import Feedback, MoodSession, RecommendationItem, RecommendationLog, TrackCatalog, User
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.preference_profile import preference_profile_service
from app.services.recommendation_engine import recommendation_engine


def make_track(track_id: str, artist: str, energy: float, genre: str) -> TrackCatalog:
    return TrackCatalog(
        track_id=track_id,
        track_name=f"Track {track_id}",
        artist_name=artist,
        language="tamil",
        genre=genre,
        valence=0.78,
        energy=energy,
        danceability=energy,
        acousticness=1.0 - energy,
        instrumentalness=0.05,
        liveness=0.1,
        speechiness=0.04,
        tempo=120,
        loudness=-6,
        popularity=70,
        familiarity=0.6,
        contexts=["gym", "general"],
        feature_source="curated_proxy",
        source_name="personalization_sanity",
    )


def main() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as db:
        user = User(email="sanity@example.com", display_name="Sanity", password_hash="unused")
        liked = make_track("liked", "Preferred Artist", 0.90, "dance")
        disliked = make_track("disliked", "Avoid Artist", 0.20, "ambient")
        unseen = make_track("unseen", "Fresh Artist", 0.88, "dance")
        db.add_all([user, liked, disliked, unseen])
        db.flush()

        session = MoodSession(
            user_id=user.id,
            text_input="energetic gym music",
            context="gym",
            transition_intent="energize",
            source_valence=0.6,
            source_arousal=0.6,
            target_valence=0.8,
            target_arousal=0.9,
            emotions=[{"label": "excitement", "probability": 0.8}],
            model_version="sanity",
        )
        db.add(session)
        db.flush()

        log = RecommendationLog(
            mood_session_id=session.id,
            exploration=0.6,
            requested_count=2,
            algorithm_version="sanity",
            created_at=datetime.now(timezone.utc),
        )
        db.add(log)
        db.flush()

        items = []
        for rank, track in enumerate([liked, disliked], start=1):
            item = RecommendationItem(
                recommendation_id=log.id,
                track_id=track.track_id,
                track_name=track.track_name,
                artist_name=track.artist_name,
                rank=rank,
                final_score=0.8,
                score_breakdown={},
                explanation="sanity",
            )
            db.add(item)
            items.append(item)
        db.flush()

        db.add_all(
            [
                Feedback(user_id=user.id, recommendation_item_id=items[0].id, action="like"),
                Feedback(user_id=user.id, recommendation_item_id=items[0].id, action="save"),
                Feedback(user_id=user.id, recommendation_item_id=items[1].id, action="dislike"),
            ]
        )
        db.commit()

        profile = preference_profile_service.rebuild_and_persist(db, user.id)
        exposure = preference_profile_service.recent_exposure(db, user.id)
        ranked = recommendation_engine.rank(
            candidates=[liked, disliked, unseen],
            source=MoodPoint(valence=0.75, arousal=0.75),
            target=MoodPoint(valence=0.8, arousal=0.9),
            context=ListeningContext.gym,
            exploration=0.7,
            count=3,
            taste_profile=profile,
            exposure_profile=exposure,
        )

        payload = {
            "note": (
                "Synthetic engineering sanity check only. It verifies profile persistence, context learning "
                "and repeat suppression; it is not a user-relevance metric."
            ),
            "profile_version": profile.profile_version,
            "feedback_events": profile.event_count,
            "personalization_strength": round(profile.strength, 4),
            "positive_artist_affinity": round(
                profile.artist_affinity.get("preferred artist", 0.0), 4
            ),
            "negative_artist_affinity": round(
                profile.artist_affinity.get("avoid artist", 0.0), 4
            ),
            "gym_context_events": profile.context_event_counts.get("gym", 0),
            "recent_exposure_items": exposure.recent_items,
            "ranked_tracks": [
                {
                    "track_id": item["track_id"],
                    "taste_match": item["score_breakdown"]["taste_match"],
                    "repeat_freshness": item["score_breakdown"]["repeat_freshness"],
                }
                for item in ranked
            ],
        }
        print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
