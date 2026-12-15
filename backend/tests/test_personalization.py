from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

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
from app.services.preference_profile import (
    ExposureProfile,
    UserTasteProfile,
    preference_profile_service,
)
from app.services.recommendation_engine import recommendation_engine


def memory_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def track(
    track_id: str,
    artist: str,
    *,
    valence: float,
    energy: float,
    genre: str = "pop",
    language: str = "tamil",
    familiarity: float = 0.65,
    popularity: float = 70.0,
    contexts: list[str] | None = None,
) -> TrackCatalog:
    return TrackCatalog(
        track_id=track_id,
        track_name=f"Track {track_id}",
        artist_name=artist,
        language=language,
        genre=genre,
        valence=valence,
        energy=energy,
        danceability=energy,
        acousticness=1.0 - energy,
        instrumentalness=0.05 if energy > 0.5 else 0.45,
        liveness=0.1,
        speechiness=0.04,
        tempo=120,
        loudness=-6,
        popularity=popularity,
        familiarity=familiarity,
        contexts=contexts or ["gym", "general"],
        feature_source="curated_proxy",
        source_name="test",
    )


def _create_session_and_items(
    db: Session,
    user: User,
    tracks: list[TrackCatalog],
    *,
    context: str = "gym",
    created_at: datetime | None = None,
) -> list[RecommendationItem]:
    ts = created_at or datetime.now(timezone.utc)
    mood = MoodSession(
        user_id=user.id,
        text_input=f"{context} session",
        context=context,
        transition_intent="match",
        source_valence=0.5,
        source_arousal=0.5,
        target_valence=0.7,
        target_arousal=0.7,
        emotions=[{"label": "joy", "probability": 0.8}],
        model_version="test",
        created_at=ts,
    )
    db.add(mood)
    db.flush()

    rec = RecommendationLog(
        mood_session_id=mood.id,
        exploration=0.4,
        requested_count=len(tracks),
        algorithm_version="test",
        created_at=ts,
    )
    db.add(rec)
    db.flush()

    items = []
    for rank, trk in enumerate(tracks, start=1):
        item = RecommendationItem(
            recommendation_id=rec.id,
            track_id=trk.track_id,
            track_name=trk.track_name,
            artist_name=trk.artist_name,
            rank=rank,
            final_score=0.85,
            score_breakdown={},
            explanation="test",
        )
        db.add(item)
        items.append(item)
    db.flush()
    return items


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

    liked_item, disliked_item = _create_session_and_items(db, user, [liked, disliked], context="gym")
    db.add_all(
        [
            Feedback(user_id=user.id, recommendation_item_id=liked_item.id, action="like"),
            Feedback(user_id=user.id, recommendation_item_id=liked_item.id, action="save"),
            Feedback(user_id=user.id, recommendation_item_id=disliked_item.id, action="dislike"),
        ]
    )
    db.commit()
    return user, liked, disliked


def test_cold_start_user_has_zero_strength_and_uses_mood_and_preferences():
    db = memory_session()
    user = User(email="cold@example.com", display_name="Cold Start", password_hash="unused")
    db.add(user)
    db.commit()

    profile = preference_profile_service.get_or_build(db, user.id)
    assert profile.event_count == 0
    assert profile.strength == 0.0
    assert profile.positive_centroid is None
    assert profile.negative_centroid is None

    close_track = track("close", "Artist A", valence=0.80, energy=0.75, genre="pop")
    far_track = track("far", "Artist B", valence=0.15, energy=0.15, genre="ambient")
    ranked = recommendation_engine.rank(
        candidates=[far_track, close_track],
        target=MoodPoint(valence=0.80, arousal=0.75),
        context=ListeningContext.general,
        exploration=0.35,
        count=2,
        taste_profile=profile,
    )
    assert ranked[0]["track_id"] == "close"
    assert ranked[0]["personalized"] is False
    db.close()


def test_positive_only_feedback_builds_positive_centroid_and_bounded_affinities():
    db = memory_session()
    user = User(email="pos@example.com", display_name="Pos", password_hash="unused")
    t1 = track("p1", "Upbeat Artist", valence=0.85, energy=0.90, genre="dance", language="tamil")
    t2 = track("p2", "Upbeat Artist", valence=0.80, energy=0.86, genre="dance", language="tamil")
    db.add_all([user, t1, t2])
    db.flush()

    i1, i2 = _create_session_and_items(db, user, [t1, t2], context="gym")
    db.add_all(
        [
            Feedback(user_id=user.id, recommendation_item_id=i1.id, action="save"),
            Feedback(user_id=user.id, recommendation_item_id=i2.id, action="like"),
        ]
    )
    db.commit()

    profile = preference_profile_service.rebuild_and_persist(db, user.id)
    assert profile.positive_count == 2
    assert profile.negative_count == 0
    assert profile.positive_centroid is not None
    assert profile.negative_centroid is None
    assert 0.0 < profile.artist_affinity["upbeat artist"] < 1.0
    assert 0.0 < profile.genre_affinity["dance"] < 1.0
    db.close()


def test_negative_only_feedback_penalizes_disliked_audio_and_artist():
    db = memory_session()
    user = User(email="neg@example.com", display_name="Neg", password_hash="unused")
    avoid = track("n1", "Noisy Artist", valence=0.25, energy=0.92, genre="metal")
    gentle = track("g1", "Gentle Artist", valence=0.25, energy=0.25, genre="acoustic")
    db.add_all([user, avoid, gentle])
    db.flush()

    items = _create_session_and_items(db, user, [avoid], context="relaxing")
    db.add_all(
        [
            Feedback(user_id=user.id, recommendation_item_id=items[0].id, action="dislike"),
            Feedback(user_id=user.id, recommendation_item_id=items[0].id, action="skip"),
        ]
    )
    db.commit()

    profile = preference_profile_service.rebuild_and_persist(db, user.id)
    assert profile.positive_count == 0
    assert profile.negative_count == 2
    assert profile.negative_centroid is not None
    assert -1.0 < profile.artist_affinity["noisy artist"] < 0.0

    ranked = recommendation_engine.rank(
        candidates=[avoid, gentle],
        target=MoodPoint(valence=0.25, arousal=0.58),
        context=ListeningContext.relaxing,
        exploration=0.35,
        count=2,
        taste_profile=profile,
    )
    scores = {item["track_id"]: item["score_breakdown"]["taste_match"] for item in ranked}
    assert scores["g1"] > scores["n1"]
    db.close()


def test_profile_is_persisted_with_mixed_artist_and_context_learning():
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


def test_old_vs_recent_feedback_recency_decay():
    db = memory_session()
    user = User(email="recency@example.com", display_name="Recency", password_hash="unused")
    old_track = track("old", "Old Artist", valence=0.20, energy=0.15, genre="ambient")
    new_track = track("new", "New Artist", valence=0.90, energy=0.90, genre="dance")
    db.add_all([user, old_track, new_track])
    db.flush()

    now = datetime.now(timezone.utc)
    old_ts = now - timedelta(days=135)  # 3 half-lives ago (~12.5% weight)
    old_item = _create_session_and_items(db, user, [old_track], created_at=old_ts)[0]
    new_item = _create_session_and_items(db, user, [new_track], created_at=now)[0]

    db.add_all(
        [
            Feedback(user_id=user.id, recommendation_item_id=old_item.id, action="like", created_at=old_ts),
            Feedback(user_id=user.id, recommendation_item_id=new_item.id, action="like", created_at=now),
        ]
    )
    db.commit()

    profile = preference_profile_service.rebuild_and_persist(db, user.id)
    assert profile.positive_centroid is not None
    # Recent track (energy=0.90) dominates old track (energy=0.15)
    assert profile.positive_centroid["energy"] > 0.75
    assert profile.artist_affinity["new artist"] > profile.artist_affinity["old artist"]
    db.close()


def test_recent_exposure_reduces_freshness_and_scales_with_discovery():
    db = memory_session()
    user, liked, _ = seed_feedback(db)
    exposure = preference_profile_service.recent_exposure(db, user.id)

    unseen = track("unseen", "Fresh Artist", valence=0.8, energy=0.85)
    assert exposure.recent_items == 2
    assert exposure.freshness(liked, exploration=0.8) < exposure.freshness(unseen, exploration=0.8)
    # Discover mode penalizes repeat exposure more strongly than Familiar mode
    assert exposure.freshness(liked, exploration=0.9) < exposure.freshness(liked, exploration=0.1)
    db.close()


def test_context_specific_profile_separates_gym_and_studying():
    energetic = track("energetic", "Artist A", valence=0.75, energy=0.90, genre="dance", contexts=["gym", "studying"])
    calm = track("calm", "Artist B", valence=0.75, energy=0.20, genre="dance", contexts=["gym", "studying"])
    profile = UserTasteProfile(
        event_count=16,
        weighted_event_mass=16.0,
        positive_centroid={
            "valence": 0.75,
            "energy": 0.55,
            "danceability": 0.55,
            "acousticness": 0.45,
            "instrumentalness": 0.25,
            "speechiness": 0.04,
        },
        context_centroids={
            "gym": {
                "valence": 0.75,
                "energy": 0.90,
                "danceability": 0.90,
                "acousticness": 0.10,
                "instrumentalness": 0.05,
                "speechiness": 0.04,
            },
            "studying": {
                "valence": 0.75,
                "energy": 0.20,
                "danceability": 0.20,
                "acousticness": 0.80,
                "instrumentalness": 0.45,
                "speechiness": 0.04,
            },
        },
        context_event_counts={"gym": 8, "studying": 8},
    )

    gym_ranked = recommendation_engine.rank(
        candidates=[energetic, calm],
        source=MoodPoint(valence=0.75, arousal=0.55),
        target=MoodPoint(valence=0.75, arousal=0.55),
        context=ListeningContext.gym,
        exploration=0.3,
        count=2,
        taste_profile=profile,
        exposure_profile=ExposureProfile(),
    )
    study_ranked = recommendation_engine.rank(
        candidates=[energetic, calm],
        source=MoodPoint(valence=0.75, arousal=0.55),
        target=MoodPoint(valence=0.75, arousal=0.55),
        context=ListeningContext.studying,
        exploration=0.3,
        count=2,
        taste_profile=profile,
        exposure_profile=ExposureProfile(),
    )
    gym_scores = {item["track_id"]: item["score_breakdown"]["taste_match"] for item in gym_ranked}
    study_scores = {item["track_id"]: item["score_breakdown"]["taste_match"] for item in study_ranked}
    assert gym_scores["energetic"] > gym_scores["calm"]
    assert study_scores["calm"] > study_scores["energetic"]


def test_personalization_never_overpowers_explicit_language_constraint():
    tamil_fav = track("ta1", "Tamil Fav", valence=0.82, energy=0.85, language="tamil")
    hindi_opt = track("hi1", "Hindi Track", valence=0.78, energy=0.80, language="hindi")
    strong_tamil_profile = UserTasteProfile(
        event_count=25,
        weighted_event_mass=25.0,
        language_affinity={"tamil": 0.99, "hindi": -0.90},
        artist_affinity={"tamil fav": 0.99},
    )
    ranked = recommendation_engine.rank(
        candidates=[tamil_fav, hindi_opt],
        target=MoodPoint(valence=0.80, arousal=0.82),
        context=ListeningContext.gym,
        exploration=0.35,
        count=5,
        preferred_languages=["tamil"],
        strict_languages=["hindi"],
        taste_profile=strong_tamil_profile,
    )
    assert len(ranked) == 1
    assert ranked[0]["language"] == "hindi"


def test_discovery_slider_shifts_familiar_vs_novel_candidates():
    familiar_hit = track("fam", "Hit Artist", valence=0.75, energy=0.75, familiarity=0.95, popularity=95.0)
    hidden_gem = track("gem", "Indie Artist", valence=0.75, energy=0.75, familiarity=0.10, popularity=25.0)

    familiar_mode = recommendation_engine.rank(
        candidates=[familiar_hit, hidden_gem],
        target=MoodPoint(valence=0.75, arousal=0.75),
        context=ListeningContext.general,
        exploration=0.05,
        count=2,
    )
    discover_mode = recommendation_engine.rank(
        candidates=[familiar_hit, hidden_gem],
        target=MoodPoint(valence=0.75, arousal=0.75),
        context=ListeningContext.general,
        exploration=0.95,
        count=2,
    )
    assert familiar_mode[0]["track_id"] == "fam"
    assert discover_mode[0]["track_id"] == "gem"


def test_duplicate_feedback_rows_are_deduplicated_during_profile_build():
    db = memory_session()
    user = User(email="dedup@example.com", display_name="Dedup", password_hash="unused")
    t1 = track("d1", "Artist D", valence=0.7, energy=0.7, genre="pop")
    db.add_all([user, t1])
    db.flush()

    item = _create_session_and_items(db, user, [t1])[0]
    now = datetime.now(timezone.utc)
    # Test service-level dedupe defensive behavior on simulated duplicate rows
    f1 = Feedback(user_id=user.id, recommendation_item_id=item.id, action="like", created_at=now)
    f2 = Feedback(user_id=user.id, recommendation_item_id=item.id, action="like", created_at=now - timedelta(minutes=5))
    deduped = preference_profile_service._dedupe_rows([(f1, t1, None), (f2, t1, None)])
    assert len(deduped) == 1
    assert deduped[0][0] is f1
    db.close()


def test_vectorized_ranking_latency_budget_for_1000_candidates():
    candidates = [
        track(
            f"t-{i}",
            f"Artist {i % 150}",
            valence=(i % 100) / 100.0,
            energy=((i * 7) % 100) / 100.0,
            genre=f"genre-{i % 12}",
            language=("english", "tamil", "telugu", "hindi")[i % 4],
            familiarity=((i * 13) % 100) / 100.0,
        )
        for i in range(1000)
    ]
    start = time.perf_counter()
    ranked = recommendation_engine.rank(
        candidates=candidates,
        target=MoodPoint(valence=0.72, arousal=0.68),
        context=ListeningContext.driving,
        exploration=0.45,
        count=12,
        preferred_languages=["tamil", "english"],
    )
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert len(ranked) == 12
    # Generous CI budget while ensuring NumPy vectorization stays fast (< 250ms even on slow runners)
    assert elapsed_ms < 250.0
