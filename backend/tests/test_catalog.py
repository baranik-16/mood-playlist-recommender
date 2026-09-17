from fastapi.testclient import TestClient

from app.main import app


def test_catalog_status_bootstraps_multilingual_seed():
    with TestClient(app) as client:
        response = client.get("/api/v1/catalog/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_tracks"] >= 120
    assert payload["languages"]["tamil"] >= 30
    assert payload["languages"]["telugu"] >= 30
    assert payload["languages"]["hindi"] >= 30
    assert payload["languages"]["english"] >= 30
