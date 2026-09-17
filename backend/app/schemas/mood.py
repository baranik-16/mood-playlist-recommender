from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class ListeningContext(StrEnum):
    general = "general"
    studying = "studying"
    working = "working"
    gym = "gym"
    driving = "driving"
    walking = "walking"
    relaxing = "relaxing"
    party = "party"
    sleeping = "sleeping"
    commute = "commute"


class TransitionIntent(StrEnum):
    match = "match"
    calm = "calm"
    uplift = "uplift"
    energize = "energize"
    focus = "focus"
    surprise = "surprise"


class EmotionScore(BaseModel):
    label: str
    probability: float = Field(ge=0, le=1)


class MoodPoint(BaseModel):
    valence: float = Field(ge=0, le=1)
    arousal: float = Field(ge=0, le=1)


class MoodAnalyzeRequest(BaseModel):
    text: str = Field(min_length=2, max_length=1200)
    context: ListeningContext = ListeningContext.general
    transition_intent: TransitionIntent = TransitionIntent.match

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Mood text cannot be blank")
        return value


class MoodAnalyzeResponse(BaseModel):
    session_id: str | None = None
    emotions: list[EmotionScore]
    source: MoodPoint
    target: MoodPoint
    context: ListeningContext
    transition_intent: TransitionIntent
    model_version: str
    model_backend: str = "unknown"
