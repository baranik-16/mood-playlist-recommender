from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import MoodSession, RecommendationLog, User
from app.schemas.history import HistoryRecommendation, HistoryResponse, HistorySession, HistoryTrack

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=HistoryResponse)
def get_history(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=100),
) -> HistoryResponse:
    sessions = list(
        db.scalars(
            select(MoodSession)
            .where(MoodSession.user_id == user.id)
            .options(selectinload(MoodSession.recommendations).selectinload(RecommendationLog.items))
            .order_by(MoodSession.created_at.desc())
            .limit(limit)
        )
    )
    return HistoryResponse(
        sessions=[
            HistorySession(
                id=s.id,
                created_at=s.created_at,
                text_input=s.text_input,
                context=s.context,
                transition_intent=s.transition_intent,
                source_valence=s.source_valence,
                source_arousal=s.source_arousal,
                target_valence=s.target_valence,
                target_arousal=s.target_arousal,
                emotions=s.emotions,
                recommendations=[
                    HistoryRecommendation(
                        id=r.id,
                        created_at=r.created_at,
                        exploration=r.exploration,
                        tracks=[
                            HistoryTrack(
                                track_name=i.track_name,
                                artist_name=i.artist_name,
                                rank=i.rank,
                                final_score=i.final_score,
                            )
                            for i in sorted(r.items, key=lambda x: x.rank)
                        ],
                    )
                    for r in s.recommendations
                ],
            )
            for s in sessions
        ]
    )
