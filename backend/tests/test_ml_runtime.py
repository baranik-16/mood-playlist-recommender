import json

from fastapi.testclient import TestClient

from app.main import app
from app.ml.emotion_models import RuleEmotionModel, load_thresholds
from app.schemas.mood import EmotionScore, ListeningContext, TransitionIntent
from app.services.mood_engine import MoodEngine


class StubEmotionModel:
    backend = "transformer-test"
    version = "test-model-v1"

    def predict(self, text: str) -> list[EmotionScore]:
        return [
            EmotionScore(label="sadness", probability=0.75),
            EmotionScore(label="relief", probability=0.25),
        ]

    def status(self) -> dict:
        return {
            "backend": self.backend,
            "version": self.version,
            "loaded": True,
            "using_fallback": False,
            "last_error": None,
        }


def test_probability_weighted_mood_space_uses_transformer_scores():
    engine = MoodEngine(StubEmotionModel())
    emotions, source, target = engine.analyze(
        "sad but relieved",
        ListeningContext.general,
        TransitionIntent.match,
    )
    assert emotions[0].label == "sadness"
    assert engine.model_backend == "transformer-test"
    # sadness maps to low valence/low arousal; relief pulls both upward/downward modestly
    assert 0.20 < source.valence < 0.50
    assert 0.08 <= source.arousal <= 0.12
    assert target == source


def test_threshold_file_supports_per_label_values(tmp_path):
    path = tmp_path / "thresholds.json"
    path.write_text(json.dumps({"thresholds": {"sadness": 0.31, "joy": 0.67}}))
    thresholds = load_thresholds(str(path))
    assert thresholds["sadness"] == 0.31
    assert thresholds["joy"] == 0.67
    assert thresholds["anger"] == 0.5


def test_rule_model_remains_explicit_fallback():
    model = RuleEmotionModel()
    result = model.predict("I feel sad and frustrated")
    labels = {item.label for item in result}
    assert "sadness" in labels
    assert "anger" in labels
    assert model.status()["using_fallback"] is False


def test_model_status_endpoint_reports_runtime_backend():
    client = TestClient(app)
    response = client.get("/api/v1/models/emotion/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured_backend"] in {"auto", "transformer", "rules"}
    assert payload["active_backend"]
    assert payload["active_version"]


def test_rule_backend_is_not_misreported_as_fallback_when_explicit():
    model = RuleEmotionModel()
    assert model.status()["using_fallback"] is False
