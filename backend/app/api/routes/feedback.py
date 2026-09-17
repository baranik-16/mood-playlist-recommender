from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Feedback, MoodSession, RecommendationItem, RecommendationLog, User
from app.schemas.feedback import FeedbackRequest, FeedbackResponse
from app.services.preference_profile import preference_profile_service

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
    # Feedback actions are idempotent for a recommendation item. Like and
    # dislike are mutually exclusive so contradictory preference labels do not
    # accumulate for the same song.
    if payload.action.value in {"like", "dislike"}:
        opposite = "dislike" if payload.action.value == "like" else "like"
        db.execute(
            delete(Feedback).where(
                Feedback.user_id == user.id,
                Feedback.recommendation_item_id == item.id,
                Feedback.action == opposite,
            )
        )

    feedback = db.scalar(
        select(Feedback).where(
            Feedback.user_id == user.id,
            Feedback.recommendation_item_id == item.id,
            Feedback.action == payload.action.value,
        )
    )
    if feedback is None:
        feedback = Feedback(
            user_id=user.id,
            recommendation_item_id=item.id,
            action=payload.action.value,
            value=payload.value,
        )
        db.add(feedback)
    elif payload.value is not None:
        feedback.value = payload.value

    db.flush()

    # v0.5 persists a recency-weighted taste profile immediately after first-party
    # feedback so subsequent recommendations do not need to rescan the entire
    # interaction history.
    profile = preference_profile_service.rebuild_and_persist(db, user.id)
    db.commit()
    db.refresh(feedback)
    return FeedbackResponse(
        id=feedback.id,
        action=payload.action,
        profile_event_count=profile.event_count,
        personalization_strength=round(profile.strength, 4),
    )
