from datetime import datetime

from pydantic import BaseModel


class JourneyPoint(BaseModel):
    session_id: str
    created_at: datetime
    valence: float
    arousal: float
    dominant_emotion: str
    context: str
    transition_intent: str


class JourneyResponse(BaseModel):
    points: list[JourneyPoint]
    average_valence: float | None
    average_arousal: float | None
