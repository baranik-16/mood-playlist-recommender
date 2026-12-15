from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    auth,
    catalog,
    feedback,
    health,
    history,
    journey,
    models,
    moods,
    personalization,
    recommendations,
    spotify,
    users,
)
from app.core.config import DEFAULT_SECRET_KEY, settings
from app.core.observability import app_logger, metrics_registry
from app.db.session import Base, SessionLocal, engine
from app.services.catalog import catalog_service


def _validate_runtime_security() -> None:
    if settings.is_production:
        if settings.secret_key == DEFAULT_SECRET_KEY or len(settings.secret_key) < 32:
            raise RuntimeError(
                "SECRET_KEY must be set to a strong random value (>= 32 bytes) in production."
            )


@asynccontextmanager
async def lifespan(_: FastAPI):
    _validate_runtime_security()
    # Production deployments must manage schema via Alembic (`scripts/migrate.py`
    # or `alembic upgrade head`) rather than implicit `create_all()`.
    if not settings.is_production and settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        catalog_service.ensure_seeded(db)
    app_logger.info(
        "application_started",
        extra={
            "structured": {
                "event": "startup",
                "environment": settings.environment,
                "version": "1.0.0",
            }
        },
    )
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    metrics_registry.record_http(response.status_code)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    app_logger.info(
        "http_request",
        extra={
            "structured": {
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": round(elapsed_ms, 2),
            }
        },
    )
    return response


app.include_router(health.router)
app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(users.router, prefix=settings.api_v1_prefix)
app.include_router(moods.router, prefix=settings.api_v1_prefix)
app.include_router(models.router, prefix=settings.api_v1_prefix)
app.include_router(catalog.router, prefix=settings.api_v1_prefix)
app.include_router(recommendations.router, prefix=settings.api_v1_prefix)
app.include_router(personalization.router, prefix=settings.api_v1_prefix)
app.include_router(journey.router, prefix=settings.api_v1_prefix)
app.include_router(history.router, prefix=settings.api_v1_prefix)
app.include_router(feedback.router, prefix=settings.api_v1_prefix)
app.include_router(spotify.router, prefix=settings.api_v1_prefix)
