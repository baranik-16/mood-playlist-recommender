import csv
from pathlib import Path

from app.schemas.mood import ListeningContext, MoodPoint
from app.services.catalog import catalog_service
from app.services.language_preferences import MusicLanguage, detect_requested_languages
from app.services.recommendation_engine import recommendation_engine


SEED = Path(__file__).resolve().parents[1] / "data" / "catalog_seed.csv"
with SEED.open("r", encoding="utf-8-sig", newline="") as handle:
    CANDIDATES = [catalog_service._row_to_model(row) for row in csv.DictReader(handle)]


def test_detects_tamil_request_from_free_text():
    assert detect_requested_languages("I want to listen to some sad Tamil songs") == [
        MusicLanguage.tamil
    ]


def test_detects_regional_script_aliases():
    assert MusicLanguage.tamil in detect_requested_languages("தமிழ் பாடல்கள் வேண்டும்")
    assert MusicLanguage.telugu in detect_requested_languages("తెలుగు పాటలు")
    assert MusicLanguage.hindi in detect_requested_languages("हिंदी songs")


def test_explicit_tamil_request_is_strict():
    tracks = recommendation_engine.rank(
        candidates=CANDIDATES,
        target=MoodPoint(valence=0.22, arousal=0.30),
        context=ListeningContext.relaxing,
        exploration=0.35,
        count=12,
        preferred_languages=["english"],
        strict_languages=["tamil"],
    )
    assert len(tracks) == 12
    assert all(track["language"] == "tamil" for track in tracks)


def test_saved_tamil_preference_guarantees_regional_presence():
    tracks = recommendation_engine.rank(
        candidates=CANDIDATES,
        target=MoodPoint(valence=0.75, arousal=0.70),
        context=ListeningContext.driving,
        exploration=0.35,
        count=12,
        preferred_languages=["tamil"],
    )
    tamil_count = sum(track["language"] == "tamil" for track in tracks)
    assert tamil_count >= 6


def test_explicit_hindi_playlist_stays_hindi():
    tracks = recommendation_engine.rank(
        candidates=CANDIDATES,
        target=MoodPoint(valence=0.80, arousal=0.86),
        context=ListeningContext.gym,
        exploration=0.55,
        count=8,
        strict_languages=["hindi"],
    )
    assert len(tracks) == 8
    assert {track["language"] for track in tracks} == {"hindi"}
