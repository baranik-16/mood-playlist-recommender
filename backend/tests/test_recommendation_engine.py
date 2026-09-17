from app.models import TrackCatalog
from app.schemas.mood import ListeningContext, MoodPoint
from app.services.preference_profile import UserTasteProfile
from app.services.recommendation_engine import recommendation_engine


def track(track_id: str, artist: str, valence: float, energy: float, genre: str = "pop") -> TrackCatalog:
    return TrackCatalog(
        track_id=track_id,
        track_name=f"Track {track_id}",
        artist_name=artist,
        language="english",
        genre=genre,
        valence=valence,
        energy=energy,
        danceability=0.7,
        acousticness=0.2,
        instrumentalness=0.01,
        liveness=0.1,
        speechiness=0.05,
        tempo=120,
        loudness=-6,
        popularity=70,
        familiarity=0.7,
        contexts=["driving", "general"],
        feature_source="curated_proxy",
        source_name="test",
    )


def test_rank_returns_explainable_scores():
    candidates = [
        track("a", "Artist A", 0.82, 0.72),
        track("b", "Artist B", 0.77, 0.65),
        track("c", "Artist C", 0.60, 0.55),
        track("d", "Artist D", 0.35, 0.30),
        track("e", "Artist E", 0.90, 0.85),
    ]
    tracks = recommendation_engine.rank(
        candidates=candidates,
        target=MoodPoint(valence=0.8, arousal=0.7),
        context=ListeningContext.driving,
        exploration=0.4,
        count=5,
    )
    assert len(tracks) == 5
    assert "target_mood" in tracks[0]["score_breakdown"]
    assert "diversity" in tracks[0]["score_breakdown"]
    assert tracks[0]["explanation"]


def test_diversity_reranker_limits_artist_repetition_when_alternatives_exist():
    candidates = [
        track("a1", "Same Artist", 0.81, 0.71),
        track("a2", "Same Artist", 0.80, 0.70),
        track("a3", "Same Artist", 0.79, 0.69),
        track("b1", "Artist B", 0.76, 0.66),
        track("c1", "Artist C", 0.75, 0.67),
        track("d1", "Artist D", 0.74, 0.68),
    ]
    ranked = recommendation_engine.rank(
        candidates=candidates,
        target=MoodPoint(valence=0.8, arousal=0.7),
        context=ListeningContext.driving,
        exploration=0.7,
        count=5,
    )
    assert sum(item["artist_name"] == "Same Artist" for item in ranked) <= 2


def test_feedback_profile_changes_taste_component():
    candidate = track("fav", "Artist A", 0.85, 0.80, "pop")
    profile = UserTasteProfile(
        event_count=12,
        positive_count=12,
        positive_centroid={
            "valence": 0.85,
            "energy": 0.80,
            "danceability": 0.70,
            "acousticness": 0.20,
            "instrumentalness": 0.01,
            "speechiness": 0.05,
        },
        genre_affinity={"pop": 0.8},
        language_affinity={"english": 0.5},
    )
    with_profile = recommendation_engine.rank(
        candidates=[candidate],
        target=MoodPoint(valence=0.8, arousal=0.75),
        context=ListeningContext.driving,
        exploration=0.3,
        count=1,
        taste_profile=profile,
    )[0]
    without_profile = recommendation_engine.rank(
        candidates=[candidate],
        target=MoodPoint(valence=0.8, arousal=0.75),
        context=ListeningContext.driving,
        exploration=0.3,
        count=1,
    )[0]
    assert with_profile["score_breakdown"]["taste_match"] > without_profile["score_breakdown"]["taste_match"]
