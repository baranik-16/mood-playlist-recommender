from pydantic import BaseModel


class EmotionModelStatusResponse(BaseModel):
    configured_backend: str
    active_backend: str
    active_version: str
    loaded: bool
    using_fallback: bool
    model_name: str | None = None
    local_artifact_available: bool = False
    thresholds_configured: bool = False
    last_error: str | None = None
