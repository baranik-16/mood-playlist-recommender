from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.observability import metrics_registry
from app.db.session import get_db
from app.services.catalog import catalog_service
from app.services.mood_engine import mood_engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Annotated[Session, Depends(get_db)]) -> dict:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "environment": settings.environment,
        "version": "1.0.0",
    }


@router.get("/health/metrics")
def health_metrics(db: Annotated[Session, Depends(get_db)]) -> dict:
    model_status = mood_engine.model_status()
    catalog = catalog_service.status(db)
    return {
        "status": "ok",
        "version": "1.0.0",
        "emotion_model": {
            "active_backend": model_status.get("active_backend") or mood_engine.model_backend,
            "loaded": bool(model_status.get("loaded", False)),
            "using_fallback": bool(model_status.get("using_fallback", False)),
        },
        "catalog": {
            "total_tracks": catalog.total_tracks,
            "using_full_catalog": catalog.using_full_catalog,
        },
        "telemetry": metrics_registry.snapshot(),
    }
