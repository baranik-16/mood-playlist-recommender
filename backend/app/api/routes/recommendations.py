import time
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.observability import app_logger, metrics_registry
from app.core.rate_limit import limit_recommendation_requests
from app.db.session import get_db
from app.models import MoodSession, RecommendationItem, RecommendationLog, User
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.catalog import catalog_service
from app.services.language_preferences import detect_requested_languages
from app.services.mood_engine import mood_engine
from app.services.preference_profile import preference_profile_service
from app.services.recommendation_engine import recommendation_engine

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post(
    "/generate",
    response_model=RecommendationResponse,
    dependencies=[Depends(limit_recommendation_requests)],
)
def generate(
    payload: RecommendationRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationResponse:
    total_start = time.perf_counter()

    infer_start = time.perf_counter()
    emotions, source, target = mood_engine.analyze(
        payload.text, payload.context, payload.transition_intent
    )
    inference_ms = (time.perf_counter() - infer_start) * 1000.0
    metrics_registry.record_emotion_inference(inference_ms)

    session = MoodSession(
        user_id=user.id,
        text_input=payload.text,
        context=payload.context.value,
        transition_intent=payload.transition_intent.value,
        source_valence=source.valence,
        source_arousal=source.arousal,
        target_valence=target.valence,
        target_arousal=target.arousal,
        emotions=[item.model_dump() for item in emotions],
        model_version=mood_engine.model_version,
    )
    db.add(session)
    db.flush()

    recommendation = RecommendationLog(
        mood_session_id=session.id,
        exploration=payload.exploration,
        requested_count=payload.count,
        algorithm_version=recommendation_engine.algorithm_version,
    )
    db.add(recommendation)
    db.flush()

    prompt_languages = detect_requested_languages(payload.text)
    if prompt_languages:
        strict_languages = [language.value for language in prompt_languages]
        language_mode = "prompt"
    elif payload.language is not None:
        strict_languages = [payload.language.value]
        language_mode = "session"
    else:
        strict_languages = []
        language_mode = "preference" if user.preferred_languages else "none"

    retrieve_start = time.perf_counter()
    candidates = catalog_service.retrieve(
        db,
        target=target,
        strict_languages=strict_languages,
        preferred_languages=user.preferred_languages,
        count_hint=payload.count,
    )
    retrieval_ms = (time.perf_counter() - retrieve_start) * 1000.0

    taste_profile = preference_profile_service.get_or_build(db, user.id)
    exposure_profile = preference_profile_service.recent_exposure(db, user.id)

    rank_start = time.perf_counter()
    tracks = recommendation_engine.rank(
        candidates=candidates,
        source=source,
        target=target,
        context=payload.context,
        exploration=payload.exploration,
        count=payload.count,
        preferred_genres=user.preferred_genres,
        preferred_languages=user.preferred_languages,
        strict_languages=strict_languages,
        taste_profile=taste_profile,
        exposure_profile=exposure_profile,
    )
    ranking_ms = (time.perf_counter() - rank_start) * 1000.0

    for rank, track in enumerate(tracks, start=1):
        item = RecommendationItem(
            recommendation_id=recommendation.id,
            track_id=track["track_id"],
            track_name=track["track_name"],
            artist_name=track["artist_name"],
            rank=rank,
            final_score=track["final_score"],
            score_breakdown=track["score_breakdown"],
            explanation=track["explanation"],
        )
        db.add(item)
        db.flush()
        track["item_id"] = item.id

    db.commit()
    catalog_status = catalog_service.status(db)
    total_ms = (time.perf_counter() - total_start) * 1000.0
    metrics_registry.record_recommendation(
        retrieval_ms=retrieval_ms,
        ranking_ms=ranking_ms,
        total_ms=total_ms,
    )
    # Privacy-safe structured telemetry: raw mood text is NEVER logged.
    app_logger.info(
        "recommendation_generated",
        extra={
            "structured": {
                "event": "recommendation_generated",
                "context": payload.context.value,
                "transition_intent": payload.transition_intent.value,
                "language_mode": language_mode,
                "model_backend": mood_engine.model_backend,
                "candidate_pool_size": len(candidates),
                "returned_tracks": len(tracks),
                "inference_ms": round(inference_ms, 2),
                "retrieval_ms": round(retrieval_ms, 2),
                "ranking_ms": round(ranking_ms, 2),
                "total_ms": round(total_ms, 2),
            }
        },
    )
    return RecommendationResponse(
        session_id=session.id,
        recommendation_id=recommendation.id,
        emotions=[item.model_dump() for item in emotions],
        source_mood=source.model_dump(),
        target_mood=target.model_dump(),
        context=payload.context.value,
        transition_intent=payload.transition_intent.value,
        exploration=payload.exploration,
        requested_languages=strict_languages or user.preferred_languages,
        language_mode=language_mode,
        model_version=mood_engine.model_version,
        model_backend=mood_engine.model_backend,
        algorithm_version=recommendation_engine.algorithm_version,
        catalog_size=catalog_status.total_tracks,
        candidate_pool_size=len(candidates),
        personalization_events=taste_profile.event_count,
        personalization_strength=round(taste_profile.strength, 3),
        recent_exposure_items=exposure_profile.recent_items,
        tracks=tracks,
    )
