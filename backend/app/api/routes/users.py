from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Feedback, MoodSession, RecommendationLog, User
from app.schemas.auth import UserPreferencesUpdate, UserResponse
from app.services.preference_profile import preference_profile_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    return UserResponse.model_validate(user)


@router.patch("/me/preferences", response_model=UserResponse)
def update_preferences(
    payload: UserPreferencesUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:
    if payload.preferred_genres is not None:
        user.preferred_genres = payload.preferred_genres
    if payload.preferred_languages is not None:
        user.preferred_languages = payload.preferred_languages
    if payload.exploration_default is not None:
        user.exploration_default = payload.exploration_default
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("/me/export")
def export_my_data(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Export all personal data owned by the authenticated user.

    Never exports password hashes or encrypted Spotify OAuth tokens.
    """
    sessions = list(
        db.scalars(
            select(MoodSession)
            .where(MoodSession.user_id == user.id)
            .options(
                selectinload(MoodSession.recommendations).selectinload(
                    RecommendationLog.items
                )
            )
            .order_by(MoodSession.created_at.desc())
        )
    )
    feedback_rows = list(
        db.scalars(
            select(Feedback)
            .where(Feedback.user_id == user.id)
            .order_by(Feedback.created_at.desc())
        )
    )
    taste = preference_profile_service.get_or_build(db, user.id)
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "preferred_genres": user.preferred_genres,
            "preferred_languages": user.preferred_languages,
            "exploration_default": user.exploration_default,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        "taste_profile": {
            "profile_version": taste.profile_version,
            "event_count": taste.event_count,
            "positive_count": taste.positive_count,
            "negative_count": taste.negative_count,
            "strength": round(taste.strength, 4),
            "positive_centroid": taste.positive_centroid,
            "negative_centroid": taste.negative_centroid,
            "genre_affinity": taste.genre_affinity,
            "language_affinity": taste.language_affinity,
            "artist_affinity": taste.artist_affinity,
            "context_affinity": taste.context_affinity,
            "context_event_counts": taste.context_event_counts,
        },
        "mood_sessions": [
            {
                "id": s.id,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "text_input": s.text_input,
                "context": s.context,
                "transition_intent": s.transition_intent,
                "source_mood": {"valence": s.source_valence, "arousal": s.source_arousal},
                "target_mood": {"valence": s.target_valence, "arousal": s.target_arousal},
                "emotions": s.emotions,
                "model_version": s.model_version,
                "recommendations": [
                    {
                        "id": r.id,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                        "exploration": r.exploration,
                        "algorithm_version": r.algorithm_version,
                        "tracks": [
                            {
                                "rank": i.rank,
                                "track_id": i.track_id,
                                "track_name": i.track_name,
                                "artist_name": i.artist_name,
                                "final_score": i.final_score,
                                "explanation": i.explanation,
                            }
                            for i in sorted(r.items, key=lambda x: x.rank)
                        ],
                    }
                    for r in s.recommendations
                ],
            }
            for s in sessions
        ],
        "feedback": [
            {
                "id": fb.id,
                "recommendation_item_id": fb.recommendation_item_id,
                "action": fb.action,
                "value": fb.value,
                "created_at": fb.created_at.isoformat() if fb.created_at else None,
            }
            for fb in feedback_rows
        ],
    }


@router.delete("/me/history")
def delete_my_history(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Delete all mood sessions, recommendations, and feedback for the current user."""
    feedback_deleted = db.execute(
        delete(Feedback).where(Feedback.user_id == user.id)
    ).rowcount or 0

    sessions = list(
        db.scalars(select(MoodSession).where(MoodSession.user_id == user.id))
    )
    sessions_deleted = len(sessions)
    for session in sessions:
        db.delete(session)

    preference_profile_service.reset_for_user(db, user.id)
    db.commit()
    return {
        "deleted_sessions": sessions_deleted,
        "deleted_feedback": int(feedback_deleted),
    }


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Permanently delete the authenticated user and all associated data."""
    db.delete(user)
    db.commit()
