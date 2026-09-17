from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import MoodSession, User
from app.schemas.journey import JourneyPoint, JourneyResponse

router = APIRouter(prefix="/journey", tags=["journey"])


@router.get("", response_model=JourneyResponse)
def journey(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=30, ge=1, le=180),
) -> JourneyResponse:
    sessions = list(
        db.scalars(
            select(MoodSession)
            .where(MoodSession.user_id == user.id)
            .order_by(MoodSession.created_at.desc())
            .limit(limit)
        )
    )
    sessions.reverse()
    points = [
        JourneyPoint(
            session_id=session.id,
            created_at=session.created_at,
            valence=session.source_valence,
            arousal=session.source_arousal,
            dominant_emotion=(session.emotions[0]["label"] if session.emotions else "neutral"),
            context=session.context,
            transition_intent=session.transition_intent,
        )
        for session in sessions
    ]
    return JourneyResponse(
        points=points,
        average_valence=(round(sum(p.valence for p in points) / len(points), 3) if points else None),
        average_arousal=(round(sum(p.arousal for p in points) / len(points), 3) if points else None),
    )
