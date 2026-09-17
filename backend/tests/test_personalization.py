from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import Base
from app.models import (
    Feedback,
    MoodSession,
    RecommendationItem,
    RecommendationLog,
    TrackCatalog,
    User,
    UserTasteProfileState,
)
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.preference_profile import ExposureProfile, UserTasteProfile, preference_profile_service
from app.services.recommendation_engine import recommendation_engine


def memory_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def track(track_id: str, artist: str, *, valence: float, energy: float, genre: str = "pop") -> TrackCatalog:
    return TrackCatalog(
        track_id=track_id,
        track_name=f"Track {track_id}",
        artist_name=artist,
        language="tamil",
        genre=genre,
        valence=valence,
        energy=energy,
        danceability=energy,
        acousticness=1.0 - energy,
        instrumentalness=0.05,
        liveness=0.1,
        speechiness=0.04,
        tempo=120,
        loudness=-6,
        popularity=70,
        familiarity=0.65,
        contexts=["gym", "general"],
        feature_source="curated_proxy",
        source_name="test",
    )


def seed_feedback(db: Session):
    user = User(
        email="taste@example.com",
        display_name="Taste Tester",
        password_hash="not-used",
    )
    liked = track("liked", "Loved Artist", valence=0.82, energy=0.88, genre="dance")
    disliked = track("disliked", "Avoid Artist", valence=0.20, energy=0.22, genre="ambient")
    db.add_all([user, liked, disliked])
    db.flush()

    mood = MoodSession(
        user_id=user.id,
        text_input="gym session",
        context="gym",
        transition_intent="energize",
        source_valence=0.5,
        source_arousal=0.5,
        target_valence=0.8,
        target_arousal=0.9,
        emotions=[{"label": "excitement", "probability": 0.8}],
        model_version="test",
    )
    db.add(mood)
    db.flush()

    recommendation = RecommendationLog(
        mood_session_id=mood.id,
        exploration=0.4,
        requested_count=2,
        algorithm_version="test",
        created_at=datetime.now(timezone.utc),
    )
    db.add(recommendation)
    db.flush()

    liked_item = RecommendationItem(
        recommendation_id=recommendation.id,
        track_id=liked.track_id,
        track_name=liked.track_name,
        artist_name=liked.artist_name,
        rank=1,
        final_score=0.9,
        score_breakdown={},
        explanation="test",
    )
    disliked_item = RecommendationItem(
        recommendation_id=recommendation.id,
        track_id=disliked.track_id,
        track_name=disliked.track_name,
        artist_name=disliked.artist_name,
        rank=2,
        final_score=0.8,
        score_breakdown={},
        explanation="test",
    )
    db.add_all([liked_item, disliked_item])
    db.flush()

    db.add_all(
        [
            Feedback(
                user_id=user.id,
                recommendation_item_id=liked_item.id,
                action="like",
            ),
            Feedback(
                user_id=user.id,
                recommendation_item_id=liked_item.id,
                action="save",
            ),
            Feedback(
                user_id=user.id,
                recommendation_item_id=disliked_item.id,
                action="dislike",
            ),
        ]
    )
    db.commit()
    return user, liked, disliked


def test_profile_is_persisted_with_artist_and_context_learning():
    db = memory_session()
    user, liked, disliked = seed_feedback(db)

    profile = preference_profile_service.rebuild_and_persist(db, user.id)
    db.commit()

    assert profile.event_count == 3
    assert profile.positive_count == 2
    assert profile.negative_count == 1
    assert profile.strength > 0
    assert profile.artist_affinity[liked.artist_name.lower()] > 0
    assert profile.artist_affinity[disliked.artist_name.lower()] < 0
    assert profile.context_event_counts["gym"] == 3
    assert profile.context_centroids["gym"]["energy"] > 0.8

    state = db.scalar(select(UserTasteProfileState).where(UserTasteProfileState.user_id == user.id))
    assert state is not None
    assert state.event_count == 3
    assert state.profile_version.startswith("taste-profile-v2")
    db.close()


def test_recent_exposure_reduces_freshness_for_recent_track():
    db = memory_session()
    user, liked, _ = seed_feedback(db)
    exposure = preference_profile_service.recent_exposure(db, user.id)

    unseen = track("unseen", "Fresh Artist", valence=0.8, energy=0.85)
    assert exposure.recent_items == 2
    assert exposure.freshness(liked, exploration=0.8) < exposure.freshness(unseen, exploration=0.8)
    db.close()


def test_context_specific_profile_increases_matching_taste_component():
    energetic = track("energetic", "Artist A", valence=0.8, energy=0.9, genre="dance")
    calm = track("calm", "Artist B", valence=0.8, energy=0.2, genre="dance")
    profile = UserTasteProfile(
        event_count=12,
        weighted_event_mass=12.0,
        positive_centroid={
            "valence": 0.8,
            "energy": 0.55,
            "danceability": 0.6,
            "acousticness": 0.4,
            "instrumentalness": 0.05,
            "speechiness": 0.04,
        },
        context_centroids={
            "gym": {
                "valence": 0.8,
                "energy": 0.9,
                "danceability": 0.9,
                "acousticness": 0.1,
                "instrumentalness": 0.05,
                "speechiness": 0.04,
            }
        },
        context_event_counts={"gym": 8},
    )

    ranked = recommendation_engine.rank(
        candidates=[energetic, calm],
        source=MoodPoint(valence=0.8, arousal=0.55),
        target=MoodPoint(valence=0.8, arousal=0.55),
        context=ListeningContext.gym,
        exploration=0.3,
        count=2,
        taste_profile=profile,
        exposure_profile=ExposureProfile(),
    )

    scores = {item["track_id"]: item["score_breakdown"]["taste_match"] for item in ranked}
    assert scores["energetic"] > scores["calm"]
