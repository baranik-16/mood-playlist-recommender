from enum import StrEnum

from pydantic import BaseModel, Field


class FeedbackAction(StrEnum):
    like = "like"
    dislike = "dislike"
    skip = "skip"
    save = "save"
    open = "open"
    replace = "replace"


class FeedbackRequest(BaseModel):
    recommendation_item_id: str
    action: FeedbackAction
    value: float | None = Field(default=None, ge=-1, le=1)


class FeedbackResponse(BaseModel):
    id: str
    action: FeedbackAction
    profile_event_count: int = 0
    personalization_strength: float = 0.0
