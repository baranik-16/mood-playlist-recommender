from pydantic import BaseModel, Field

from app.schemas.mood import ListeningContext, TransitionIntent
from app.services.language_preferences import MusicLanguage


class RecommendationRequest(BaseModel):
    text: str = Field(min_length=2, max_length=1200)
    context: ListeningContext = ListeningContext.general
    transition_intent: TransitionIntent = TransitionIntent.match
    exploration: float = Field(default=0.35, ge=0, le=1)
    count: int = Field(default=12, ge=5, le=30)
    language: MusicLanguage | None = None


class ScoreBreakdown(BaseModel):
    target_mood: float
    source_continuity: float
    context_match: float
    taste_match: float
    language_match: float
    discovery: float
    repeat_freshness: float
    diversity: float


class TrackRecommendation(BaseModel):
    item_id: str | None = None
    track_id: str
    track_name: str
    artist_name: str
    spotify_url: str | None = None
    final_score: float
    score_breakdown: ScoreBreakdown
    explanation: str
    valence: float
    energy: float
    danceability: float
    familiarity: float
    language: str
    genre: str
    feature_source: str
    popularity: float
    personalized: bool = False
    feedback_events_used: int = 0
    personalization_strength: float = 0.0


class RecommendationResponse(BaseModel):
    session_id: str | None = None
    recommendation_id: str | None = None
    emotions: list[dict]
    source_mood: dict
    target_mood: dict
    context: str
    transition_intent: str
    exploration: float
    requested_languages: list[str] = Field(default_factory=list)
    language_mode: str = "none"
    model_version: str = "unknown"
    model_backend: str = "unknown"
    algorithm_version: str = "unknown"
    catalog_size: int = 0
    candidate_pool_size: int = 0
    personalization_events: int = 0
    personalization_strength: float = 0.0
    recent_exposure_items: int = 0
    tracks: list[TrackRecommendation]
