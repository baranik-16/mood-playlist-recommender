import time
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.observability import metrics_registry
from app.db.session import get_db
from app.models import MoodSession, User
from app.schemas.mood import MoodAnalyzeRequest, MoodAnalyzeResponse
from app.services.mood_engine import mood_engine

router = APIRouter(prefix="/moods", tags=["moods"])


@router.post("/analyze", response_model=MoodAnalyzeResponse)
def analyze_mood(
    payload: MoodAnalyzeRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MoodAnalyzeResponse:
    infer_start = time.perf_counter()
    emotions, source, target = mood_engine.analyze(payload.text, payload.context, payload.transition_intent)
    metrics_registry.record_emotion_inference((time.perf_counter() - infer_start) * 1000.0)
    session = MoodSession(
        user_id=user.id,
        text_input=payload.text,
        context=payload.context.value,
        transition_intent=payload.transition_intent.value,
        source_valence=source.valence,
        source_arousal=source.arousal,
        target_valence=target.valence,
        target_arousal=target.arousal,
        emotions=[item.model_dump() for item in emotions],
        model_version=mood_engine.model_version,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return MoodAnalyzeResponse(
        session_id=session.id,
        emotions=emotions,
        source=source,
        target=target,
        context=payload.context,
        transition_intent=payload.transition_intent,
        model_version=mood_engine.model_version,
        model_backend=mood_engine.model_backend,
    )
