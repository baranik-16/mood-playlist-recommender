from app.schemas.mood import ListeningContext, TransitionIntent
from app.services.mood_engine import mood_engine


def test_uplift_moves_valence_up():
    emotions, source, target = mood_engine.analyze(
        "I feel sad and disappointed",
        ListeningContext.general,
        TransitionIntent.uplift,
    )
    assert emotions
    assert target.valence > source.valence


def test_studying_reduces_target_arousal():
    _, _, target = mood_engine.analyze(
        "I am excited",
        ListeningContext.studying,
        TransitionIntent.match,
    )
    assert target.arousal < 0.72
