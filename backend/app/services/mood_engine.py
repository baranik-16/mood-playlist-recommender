from __future__ import annotations

from app.ml.constants import EMOTION_TO_VA
from app.ml.emotion_models import EmotionModel, build_emotion_model
from app.schemas.mood import EmotionScore, ListeningContext, MoodPoint, TransitionIntent


class MoodEngine:
    """Turns multi-label emotion probabilities into a continuous mood state."""

    def __init__(self, emotion_model: EmotionModel | None = None) -> None:
        self.emotion_model = emotion_model or build_emotion_model()

    @property
    def model_version(self) -> str:
        return self.emotion_model.version

    @property
    def model_backend(self) -> str:
        return self.emotion_model.backend

    def model_status(self) -> dict:
        payload = dict(self.emotion_model.status())
        payload.setdefault("active_backend", self.model_backend)
        payload.setdefault("active_version", self.model_version)
        return payload

    def analyze(
        self,
        text: str,
        context: ListeningContext,
        intent: TransitionIntent,
    ) -> tuple[list[EmotionScore], MoodPoint, MoodPoint]:
        emotions = self.emotion_model.predict(text)
        if not emotions:
            emotions = [EmotionScore(label="neutral", probability=1.0)]

        # Use the model's raw probabilities in the response, while normalizing
        # only the weights used to compute the 2-D mood coordinate.
        weighted = [item for item in emotions if item.label in EMOTION_TO_VA]
        if not weighted:
            weighted = [EmotionScore(label="neutral", probability=1.0)]
        total = sum(max(item.probability, 1e-6) for item in weighted)
        source_valence = sum(
            EMOTION_TO_VA[item.label][0] * max(item.probability, 1e-6)
            for item in weighted
        ) / total
        source_arousal = sum(
            EMOTION_TO_VA[item.label][1] * max(item.probability, 1e-6)
            for item in weighted
        ) / total

        source = MoodPoint(
            valence=round(min(1.0, max(0.0, source_valence)), 3),
            arousal=round(min(1.0, max(0.0, source_arousal)), 3),
        )
        target = self._transition_target(source, intent, context)
        return emotions, source, target

    @staticmethod
    def _transition_target(
        source: MoodPoint,
        intent: TransitionIntent,
        context: ListeningContext,
    ) -> MoodPoint:
        v, a = source.valence, source.arousal

        if intent == TransitionIntent.calm:
            v, a = max(v, 0.58), min(a, 0.28)
        elif intent == TransitionIntent.uplift:
            v, a = max(v, 0.78), max(0.38, min(a, 0.64))
        elif intent == TransitionIntent.energize:
            v, a = max(v, 0.68), max(a, 0.82)
        elif intent == TransitionIntent.focus:
            v, a = max(v, 0.52), 0.34
        elif intent == TransitionIntent.surprise:
            v = min(1.0, 0.48 + (1.0 - v) * 0.55)
            a = min(1.0, 0.55 + abs(0.5 - a) * 0.5)

        context_adjustments = {
            ListeningContext.studying: (0.02, -0.14),
            ListeningContext.working: (0.01, -0.08),
            ListeningContext.gym: (0.04, 0.16),
            ListeningContext.driving: (0.03, 0.06),
            ListeningContext.walking: (0.03, 0.04),
            ListeningContext.relaxing: (0.03, -0.14),
            ListeningContext.party: (0.07, 0.18),
            ListeningContext.sleeping: (0.02, -0.24),
            ListeningContext.commute: (0.02, 0.03),
            ListeningContext.general: (0.0, 0.0),
        }
        dv, da = context_adjustments[context]
        return MoodPoint(
            valence=round(min(1, max(0, v + dv)), 3),
            arousal=round(min(1, max(0, a + da)), 3),
        )


mood_engine = MoodEngine()
