from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models import (
    Feedback,
    MoodSession,
    RecommendationItem,
    RecommendationLog,
    TrackCatalog,
    User,
)
from app.services.offline_evaluation import (
    average_precision_at_k,
    evaluate_chronological_offline_relevance,
    hit_rate_at_k,
    intra_list_diversity,
    mrr_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def _memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_ir_ranking_metrics_are_mathematically_exact():
    recommended = ["t1", "t2", "t3", "t4", "t5"]
    relevant = {"t2", "t5"}

    assert precision_at_k(recommended, relevant, 5) == 0.4
    assert recall_at_k(recommended, relevant, 5) == 1.0
    assert hit_rate_at_k(recommended, relevant, 5) == 1.0
    assert hit_rate_at_k(recommended, {"t9"}, 5) == 0.0
    assert mrr_at_k(recommended, relevant, 5) == 0.5
    # AP@5 = (1/2 + 2/5) / 2 = 0.45
    assert abs(average_precision_at_k(recommended, relevant, 5) - 0.45) < 1e-6
    assert 0.0 < ndcg_at_k(recommended, relevant, 5) < 1.0
    assert abs(ndcg_at_k(["t2", "t5", "t1"], relevant, 3) - 1.0) < 1e-6


def test_intra_list_diversity_distinguishes_varied_vs_identical_lists():
    identical = [
        {"valence": 0.5, "energy": 0.5, "danceability": 0.5},
        {"valence": 0.5, "energy": 0.5, "danceability": 0.5},
    ]
    varied = [
        {"valence": 0.1, "energy": 0.1, "danceability": 0.1},
        {"valence": 0.9, "energy": 0.9, "danceability": 0.9},
    ]
    assert intra_list_diversity(identical) == 0.0
    assert intra_list_diversity(varied) > 0.7


def test_offline_relevance_refuses_to_fabricate_when_data_is_insufficient():
    db = _memory_db()
    report = evaluate_chronological_offline_relevance(db, k=10, min_total_events=30)
    assert report["status"] == "insufficient_data"
    assert report["heldout_metrics"] is None
    assert report["total_feedback_events"] == 0
    db.close()


def test_chronological_offline_evaluation_runs_without_leakage_when_data_exists():
    db = _memory_db()
    user = User(email="eval@example.com", display_name="Eval", password_hash="unused")
    db.add(user)

    tracks = []
    for i in range(40):
        # First 15 are energetic dance tracks (liked by user); rest are calm acoustic
        is_energetic = i < 15
        trk = TrackCatalog(
            track_id=f"tr-{i}",
            track_name=f"Song {i}",
            artist_name=f"Artist {i}",
            language="english",
            genre="dance" if is_energetic else "ambient",
            valence=0.82 if is_energetic else 0.30,
            energy=0.86 if is_energetic else 0.25,
            danceability=0.84 if is_energetic else 0.30,
            acousticness=0.12 if is_energetic else 0.80,
            instrumentalness=0.05,
            liveness=0.1,
            speechiness=0.05,
            tempo=124,
            loudness=-5,
            popularity=70,
            familiarity=0.6,
            contexts=["gym", "general"],
            feature_source="curated_proxy",
            source_name="test",
        )
        tracks.append(trk)
        db.add(trk)
    db.flush()

    base_time = datetime.now(timezone.utc) - timedelta(days=20)
    for idx in range(12):
        ts = base_time + timedelta(days=idx)
        sess = MoodSession(
            user_id=user.id,
            text_input="gym workout",
            context="gym",
            transition_intent="energize",
            source_valence=0.7,
            source_arousal=0.7,
            target_valence=0.82,
            target_arousal=0.86,
            emotions=[{"label": "excitement", "probability": 0.85}],
            model_version="test",
            created_at=ts,
        )
        db.add(sess)
        db.flush()
        rec = RecommendationLog(
            mood_session_id=sess.id,
            exploration=0.35,
            requested_count=1,
            algorithm_version="test",
            created_at=ts,
        )
        db.add(rec)
        db.flush()
        trk = tracks[idx]
        item = RecommendationItem(
            recommendation_id=rec.id,
            track_id=trk.track_id,
            track_name=trk.track_name,
            artist_name=trk.artist_name,
            rank=1,
            final_score=0.9,
            score_breakdown={},
            explanation="test",
        )
        db.add(item)
        db.flush()
        db.add(
            Feedback(
                user_id=user.id,
                recommendation_item_id=item.id,
                action="like",
                created_at=ts,
            )
        )
    db.commit()

    report = evaluate_chronological_offline_relevance(
        db, k=10, min_total_events=10, min_user_events=10, train_ratio=0.70
    )
    assert report["status"] == "evaluated"
    assert report["eligible_users"] == 1
    metrics = report["heldout_metrics"]
    assert metrics is not None
    assert 0.0 <= metrics["precision@10"] <= 1.0
    assert 0.0 <= metrics["recall@10"] <= 1.0
    assert 0.0 <= metrics["ndcg@10"] <= 1.0
    assert metrics["hit_rate@10"] == 1.0
    db.close()
