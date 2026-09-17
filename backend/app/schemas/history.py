from datetime import datetime

from pydantic import BaseModel


class HistoryTrack(BaseModel):
    track_name: str
    artist_name: str
    rank: int
    final_score: float


class HistoryRecommendation(BaseModel):
    id: str
    created_at: datetime
    exploration: float
    tracks: list[HistoryTrack]


class HistorySession(BaseModel):
    id: str
    created_at: datetime
    text_input: str
    context: str
    transition_intent: str
    source_valence: float
    source_arousal: float
    target_valence: float
    target_arousal: float
    emotions: list[dict]
    recommendations: list[HistoryRecommendation]


class HistoryResponse(BaseModel):
    sessions: list[HistorySession]
