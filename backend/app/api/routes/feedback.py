from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Feedback, MoodSession, RecommendationItem, RecommendationLog, User
from app.schemas.feedback import FeedbackRequest, FeedbackResponse

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("", response_model=FeedbackResponse)
def create_feedback(
    payload: FeedbackRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FeedbackResponse:
    # Ownership check prevents one account from submitting feedback against
    # another user's recommendation item by guessing its UUID.
    item = db.scalar(
        select(RecommendationItem)
        .join(
            RecommendationLog,
            RecommendationItem.recommendation_id == RecommendationLog.id,
        )
        .join(MoodSession, RecommendationLog.mood_session_id == MoodSession.id)
        .where(
            RecommendationItem.id == payload.recommendation_item_id,
            MoodSession.user_id == user.id,
        )
    )
    if not item:
        raise HTTPException(status_code=404, detail="Recommendation item not found")
    feedback = Feedback(
        user_id=user.id,
        recommendation_item_id=item.id,
        action=payload.action.value,
        value=payload.value,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return FeedbackResponse(id=feedback.id, action=payload.action)
