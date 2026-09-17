from app.services.spotify import SpotifyService


def _track(name: str, *artists: str) -> dict:
    return {
        "id": "spotify-id",
        "uri": "spotify:track:spotify-id",
        "name": name,
        "artists": [{"name": artist} for artist in artists],
        "external_urls": {"spotify": "https://open.spotify.com/track/spotify-id"},
    }


def test_exact_spotify_candidate_is_selected():
    items = [
        _track("Levitating", "Dua Lipa"),
        _track("Levitating - Remix", "Different Artist"),
    ]
    selected = SpotifyService._best_search_hit(items, "Levitating", "Dua Lipa")
    assert selected is items[0]


def test_common_title_suffix_can_still_match_same_artist():
    items = [_track("Joy To The World - Remastered", "Nat King Cole")]
    selected = SpotifyService._best_search_hit(
        items, "Joy To The World - Remastered 1999", "Nat King Cole"
    )
    assert selected is items[0]


def test_low_confidence_hit_is_left_unresolved():
    items = [_track("Completely Different Song", "Different Artist")]
    selected = SpotifyService._best_search_hit(items, "Ready Yet", "Mokita")
    assert selected is None


def test_spotify_track_id_shape_is_detected_for_dataset_catalogue():
    assert SpotifyService._looks_like_spotify_track_id("5SuOikwiRyPMVoIQDJUgSV")
    assert not SpotifyService._looks_like_spotify_track_id("ta_01")


def test_catalog_spotify_id_is_used_without_fuzzy_search(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db.session import Base
    from app.models import RecommendationItem, TrackCatalog

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    service = SpotifyService()
    monkeypatch.setattr(service, "get_valid_access_token", lambda db, user_id: "token")

    def fail_search(*args, **kwargs):
        raise AssertionError("fuzzy Spotify search should not run when catalog has canonical id")

    monkeypatch.setattr(service, "search_track", fail_search)

    with Session(engine) as db:
        db.add(
            TrackCatalog(
                track_id="en_h01",
                spotify_track_id="5SuOikwiRyPMVoIQDJUgSV",
                track_name="Levitating",
                artist_name="Dua Lipa",
                language="english",
                genre="dance-pop",
                valence=0.88,
                energy=0.78,
                danceability=0.9,
                acousticness=0.01,
                instrumentalness=0.0,
                liveness=0.1,
                speechiness=0.05,
                tempo=103.0,
                loudness=-4.0,
                popularity=90.0,
                familiarity=0.9,
                contexts=["party"],
                feature_source="kaggle_audio_features",
                source_name="fixture",
            )
        )
        item = RecommendationItem(
            recommendation_id="recommendation-fixture",
            track_id="en_h01",
            track_name="Levitating",
            artist_name="Dua Lipa",
            rank=1,
            final_score=0.9,
            score_breakdown={},
            explanation="fixture",
        )
        db.add(item)
        db.commit()
        db.refresh(item)

        resolved, unresolved = service.resolve_items(db, "user-fixture", [item])

        assert unresolved == []
        assert len(resolved) == 1
        assert resolved[0].spotify_track_id == "5SuOikwiRyPMVoIQDJUgSV"
        assert resolved[0].spotify_url.endswith("/5SuOikwiRyPMVoIQDJUgSV")
