from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.observability import JsonLogFormatter
from app.core.rate_limit import rate_limiter
from app.core.security import encrypt_secret
from app.db.session import Base, get_db
from app.main import app
from app.models import SpotifyConnection, SpotifyTrackResolution
from app.services.catalog import SEED_CATALOG_PATH, catalog_service
from app.services.spotify import spotify_service


@pytest.fixture()
def api_client(tmp_path):
    db_file = tmp_path / "e2e_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with TestSessionLocal() as db:
        catalog_service.import_csv(db, SEED_CATALOG_PATH, replace=True)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    rate_limiter.reset()
    try:
        with TestClient(app) as client:
            yield client, TestSessionLocal
    finally:
        app.dependency_overrides.clear()
        catalog_service.invalidate_cache()
        rate_limiter.reset()
        engine.dispose()


def _signup(client: TestClient, email: str, name: str = "Test User", password: str = "StrongPass123!"):
    res = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "display_name": name, "password": password},
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


def test_full_end_to_end_user_journey_and_privacy_controls(api_client):
    client, _ = api_client

    # 1. Health & observability endpoints
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "connected"
    assert "X-Request-ID" in health.headers
    assert "X-Process-Time-Ms" in health.headers

    # 2. Auth happy + error paths
    headers, user = _signup(client, "alice@example.com", "Alice")
    dup = client.post(
        "/api/v1/auth/signup",
        json={"email": "alice@example.com", "display_name": "Alice 2", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert good_login.status_code == 200

    unauth = client.get("/api/v1/users/me")
    assert unauth.status_code == 401

    # 3. Update preferences
    pref_res = client.patch(
        "/api/v1/users/me/preferences",
        headers=headers,
        json={"preferred_languages": ["tamil", "english"], "exploration_default": 0.6},
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["preferred_languages"] == ["tamil", "english"]

    # 4. Generate recommendations with explicit language constraint
    rec_res = client.post(
        "/api/v1/recommendations/generate",
        headers=headers,
        json={
            "text": "I feel sad and want calm Tamil songs",
            "context": "relaxing",
            "transition_intent": "calm",
            "exploration": 0.4,
            "count": 8,
        },
    )
    assert rec_res.status_code == 200, rec_res.text
    rec_data = rec_res.json()
    assert rec_data["language_mode"] == "prompt"
    assert rec_data["requested_languages"] == ["tamil"]
    assert len(rec_data["tracks"]) == 8
    assert all(t["language"] == "tamil" for t in rec_data["tracks"])
    first_item_id = rec_data["tracks"][0]["item_id"]
    second_item_id = rec_data["tracks"][1]["item_id"]

    # 5. Feedback (idempotency + like/dislike mutual exclusion)
    fb1 = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"recommendation_item_id": first_item_id, "action": "like"},
    )
    assert fb1.status_code == 200
    assert fb1.json()["profile_event_count"] == 1

    # Duplicate like is idempotent
    fb_dup = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"recommendation_item_id": first_item_id, "action": "like"},
    )
    assert fb_dup.status_code == 200
    assert fb_dup.json()["profile_event_count"] == 1

    # Switching like -> dislike replaces previous like
    fb_switch = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"recommendation_item_id": first_item_id, "action": "dislike"},
    )
    assert fb_switch.status_code == 200
    assert fb_switch.json()["profile_event_count"] == 1

    fb2 = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"recommendation_item_id": second_item_id, "action": "save"},
    )
    assert fb2.status_code == 200
    assert fb2.json()["profile_event_count"] == 2

    # 6. Taste profile & evaluation diagnostics
    profile_res = client.get("/api/v1/personalization/profile", headers=headers)
    assert profile_res.status_code == 200
    assert profile_res.json()["event_count"] == 2
    assert profile_res.json()["positive_count"] == 1
    assert profile_res.json()["negative_count"] == 1

    eval_res = client.get("/api/v1/personalization/evaluation", headers=headers)
    assert eval_res.status_code == 200
    assert eval_res.json()["sufficient_for_behavioral_evaluation"] is False
    assert eval_res.json()["heldout_ranking_metrics_available"] is False

    # 7. History & Mood Journey
    hist_res = client.get("/api/v1/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()["sessions"]) == 1

    journey_res = client.get("/api/v1/journey", headers=headers)
    assert journey_res.status_code == 200
    assert len(journey_res.json()["points"]) == 1

    # 8. Authorization isolation: User B cannot touch User A's items
    bob_headers, _ = _signup(client, "bob@example.com", "Bob")
    forbidden_fb = client.post(
        "/api/v1/feedback",
        headers=bob_headers,
        json={"recommendation_item_id": first_item_id, "action": "like"},
    )
    assert forbidden_fb.status_code == 404
    bob_history = client.get("/api/v1/history", headers=bob_headers)
    assert bob_history.status_code == 200
    assert bob_history.json()["sessions"] == []

    # 9. Privacy export (excludes secrets & password hash)
    export_res = client.get("/api/v1/users/me/export", headers=headers)
    assert export_res.status_code == 200
    export_payload = export_res.json()
    serialized = json.dumps(export_payload)
    assert "password_hash" not in serialized
    assert "access_token_ciphertext" not in serialized
    assert export_payload["account"]["email"] == "alice@example.com"
    assert len(export_payload["mood_sessions"]) == 1
    assert len(export_payload["feedback"]) == 2

    # 10. Clear history resets mood sessions, feedback & taste profile
    clear_res = client.delete("/api/v1/users/me/history", headers=headers)
    assert clear_res.status_code == 200
    assert clear_res.json()["deleted_sessions"] == 1
    assert clear_res.json()["deleted_feedback"] == 2
    assert client.get("/api/v1/history", headers=headers).json()["sessions"] == []
    assert client.get("/api/v1/personalization/profile", headers=headers).json()["event_count"] == 0

    # 11. Delete account cascades cleanly
    del_res = client.delete("/api/v1/users/me", headers=headers)
    assert del_res.status_code == 204
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401

    # 12. Observability metrics recorded without errors
    metrics_res = client.get("/health/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.json()["telemetry"]["recommendation_total_ms"]["count"] >= 1


def test_spotify_export_records_idempotent_save_feedback(api_client, monkeypatch):
    client, SessionLocal = api_client
    headers, user = _signup(client, "spotify@example.com", "Spotify User")

    rec_res = client.post(
        "/api/v1/recommendations/generate",
        headers=headers,
        json={
            "text": "Give me energetic Hindi songs for the gym",
            "context": "gym",
            "transition_intent": "energize",
            "exploration": 0.4,
            "count": 5,
        },
    )
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    rec_id = rec_data["recommendation_id"]

    # Seed an encrypted Spotify connection directly
    with SessionLocal() as db:
        db.add(
            SpotifyConnection(
                user_id=user["id"],
                spotify_account_id="sp-acct-1",
                display_name="Spotify Tester",
                access_token_ciphertext=encrypt_secret("fake-access"),
                refresh_token_ciphertext=encrypt_secret("fake-refresh"),
                scope="playlist-modify-private",
                access_token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()

    def fake_create_playlist(*, db, user_id, name, description, items, public=False):
        resolved = [
            SpotifyTrackResolution(
                recommendation_item_id=item.id,
                spotify_track_id=f"spTrack{idx:015d}",
                spotify_uri=f"spotify:track:spTrack{idx:015d}",
                spotify_url=f"https://open.spotify.com/track/spTrack{idx:015d}",
            )
            for idx, item in enumerate(items)
        ]
        return (
            {
                "id": "playlist-123",
                "name": name,
                "external_urls": {"spotify": "https://open.spotify.com/playlist/playlist-123"},
            },
            resolved,
            [],
        )

    monkeypatch.setattr(spotify_service, "create_playlist", fake_create_playlist)

    # First export creates 5 save signals
    exp1 = client.post(
        "/api/v1/spotify/playlists/export",
        headers=headers,
        json={"recommendation_id": rec_id, "name": "Gym Hindi", "public": False},
    )
    assert exp1.status_code == 200
    assert exp1.json()["exported_count"] == 5
    profile1 = client.get("/api/v1/personalization/profile", headers=headers).json()
    assert profile1["event_count"] == 5

    # Second export of same playlist is idempotent (still 5 save signals)
    exp2 = client.post(
        "/api/v1/spotify/playlists/export",
        headers=headers,
        json={"recommendation_id": rec_id, "name": "Gym Hindi", "public": False},
    )
    assert exp2.status_code == 200
    profile2 = client.get("/api/v1/personalization/profile", headers=headers).json()
    assert profile2["event_count"] == 5

    # Disconnect works
    disc = client.delete("/api/v1/spotify/connection", headers=headers)
    assert disc.status_code == 204
    st = client.get("/api/v1/spotify/status", headers=headers).json()
    assert st["connected"] is False


def test_structured_log_formatter_redacts_sensitive_fields():
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="mood_playlist",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="test_event",
        args=(),
        exc_info=None,
    )
    record.structured = {
        "event": "test",
        "text_input": "very private mood journal entry",
        "password": "secret-password",
        "access_token": "jwt-token",
        "latency_ms": 12.3,
    }
    output = json.loads(formatter.format(record))
    assert output["text_input"] == "[REDACTED]"
    assert output["password"] == "[REDACTED]"
    assert output["access_token"] == "[REDACTED]"
    assert output["latency_ms"] == 12.3


def test_rate_limiter_enforces_limit_and_returns_429():
    rate_limiter.reset()
    for _ in range(3):
        rate_limiter.check("unit:test", limit=3, window_seconds=60.0)
    with pytest.raises(Exception) as exc_info:
        rate_limiter.check("unit:test", limit=3, window_seconds=60.0)
    assert getattr(exc_info.value, "status_code", None) == 429
    rate_limiter.reset()
