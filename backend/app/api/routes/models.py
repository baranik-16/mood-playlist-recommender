from pathlib import Path

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.model import EmotionModelStatusResponse
from app.services.mood_engine import mood_engine

router = APIRouter(prefix="/models", tags=["models"])


def _configured_file_exists(value: str | None) -> bool:
    if not value:
        return False
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    return path.exists()


@router.get("/emotion/status", response_model=EmotionModelStatusResponse)
def emotion_model_status() -> EmotionModelStatusResponse:
    status = mood_engine.model_status()
    last_error = status.get("last_error") if settings.environment == "development" else None
    return EmotionModelStatusResponse(
        configured_backend=settings.emotion_model_backend,
        active_backend=str(status.get("active_backend") or status.get("backend") or mood_engine.model_backend),
        active_version=str(status.get("active_version") or status.get("version") or mood_engine.model_version),
        loaded=bool(status.get("loaded", False)),
        using_fallback=bool(status.get("using_fallback", False)),
        model_name=status.get("model_name") or settings.emotion_model_name,
        local_artifact_available=_configured_file_exists(
            str(Path(settings.emotion_model_local_path) / "config.json")
            if settings.emotion_model_local_path
            else None
        ),
        thresholds_configured=_configured_file_exists(settings.emotion_thresholds_path),
        last_error=last_error,
    )
