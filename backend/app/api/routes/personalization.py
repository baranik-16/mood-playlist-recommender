from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.personalization import (
    AffinityItem,
    PersonalizationEvaluationResponse,
    TasteProfileResponse,
)
from app.services.preference_profile import UserTasteProfile, preference_profile_service


router = APIRouter(prefix="/personalization", tags=["personalization"])


def _top(values: dict[str, float], limit: int = 6) -> list[AffinityItem]:
    ordered = sorted(values.items(), key=lambda item: abs(item[1]), reverse=True)
    return [AffinityItem(name=name, score=round(score, 4)) for name, score in ordered[:limit]]


def _response(profile: UserTasteProfile) -> TasteProfileResponse:
    return TasteProfileResponse(
        profile_version=profile.profile_version,
        event_count=profile.event_count,
        positive_count=profile.positive_count,
        negative_count=profile.negative_count,
        weighted_event_mass=round(profile.weighted_event_mass, 4),
        strength=round(profile.strength, 4),
        positive_centroid=profile.positive_centroid,
        negative_centroid=profile.negative_centroid,
        top_genres=_top(profile.genre_affinity),
        top_languages=_top(profile.language_affinity),
        top_artists=_top(profile.artist_affinity),
        top_contexts=_top(profile.context_affinity),
        context_event_counts=profile.context_event_counts,
        context_centroids=profile.context_centroids,
        last_feedback_at=profile.last_feedback_at,
        updated_at=profile.updated_at,
    )


@router.get("/profile", response_model=TasteProfileResponse)
def profile(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TasteProfileResponse:
    return _response(preference_profile_service.get_or_build(db, user.id))


@router.post("/profile/rebuild", response_model=TasteProfileResponse)
def rebuild_profile(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TasteProfileResponse:
    rebuilt = preference_profile_service.rebuild_and_persist(db, user.id)
    db.commit()
    return _response(rebuilt)


@router.get("/evaluation", response_model=PersonalizationEvaluationResponse)
def evaluation(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PersonalizationEvaluationResponse:
    return PersonalizationEvaluationResponse(
        **preference_profile_service.evaluation(db, user.id)
    )
