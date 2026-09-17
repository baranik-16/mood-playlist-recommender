from __future__ import annotations

GO_EMOTIONS_LABELS: tuple[str, ...] = (
    "admiration",
    "amusement",
    "anger",
    "annoyance",
    "approval",
    "caring",
    "confusion",
    "curiosity",
    "desire",
    "disappointment",
    "disapproval",
    "disgust",
    "embarrassment",
    "excitement",
    "fear",
    "gratitude",
    "grief",
    "joy",
    "love",
    "nervousness",
    "optimism",
    "pride",
    "realization",
    "relief",
    "remorse",
    "sadness",
    "surprise",
    "neutral",
)

# The original Colab notebook defined valence in [-1, 1] and arousal in [0, 1].
# Runtime APIs use [0, 1] for both axes, so valence is normalized using
# (notebook_valence + 1) / 2. Keeping this table separate from inference makes
# the representation auditable and easy to replace with an empirical mapping.
_NOTEBOOK_VA: dict[str, tuple[float, float]] = {
    "admiration": (0.5, 0.3),
    "amusement": (0.7, 0.6),
    "anger": (-0.7, 0.8),
    "annoyance": (-0.4, 0.5),
    "approval": (0.4, 0.2),
    "caring": (0.6, 0.2),
    "confusion": (-0.3, 0.4),
    "curiosity": (0.3, 0.6),
    "desire": (0.4, 0.7),
    "disappointment": (-0.6, 0.3),
    "disapproval": (-0.5, 0.4),
    "disgust": (-0.8, 0.6),
    "embarrassment": (-0.4, 0.5),
    "excitement": (0.8, 0.8),
    "fear": (-0.7, 0.9),
    "gratitude": (0.7, 0.3),
    "grief": (-0.8, 0.2),
    "joy": (0.9, 0.7),
    "love": (0.9, 0.5),
    "nervousness": (-0.2, 0.7),
    "optimism": (0.6, 0.5),
    "pride": (0.7, 0.6),
    "realization": (0.2, 0.4),
    "relief": (0.5, 0.1),
    "remorse": (-0.5, 0.2),
    "sadness": (-0.8, 0.1),
    "surprise": (0.4, 0.8),
    "neutral": (0.0, 0.0),
}

EMOTION_TO_VA: dict[str, tuple[float, float]] = {
    label: (round((valence + 1.0) / 2.0, 4), arousal)
    for label, (valence, arousal) in _NOTEBOOK_VA.items()
}
