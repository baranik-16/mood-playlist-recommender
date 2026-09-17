from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.auth import UserPreferencesUpdate, UserResponse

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
