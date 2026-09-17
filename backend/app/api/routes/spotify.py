from __future__ import annotations

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import decode_spotify_oauth_state
from app.db.session import get_db
from app.models import Feedback, MoodSession, RecommendationItem, RecommendationLog, User
from app.schemas.spotify import (
    SpotifyConnectResponse,
    SpotifyPlaylistExportRequest,
    SpotifyPlaylistExportResponse,
    SpotifyResolutionResponse,
    SpotifyResolvedTrack,
    SpotifyStatusResponse,
)
from app.services.preference_profile import preference_profile_service
from app.services.spotify import spotify_service

router = APIRouter(prefix="/spotify", tags=["spotify"])


def _recommendation_items_for_user(
    db: Session, recommendation_id: str, user_id: str
) -> list[RecommendationItem]:
    items = list(
        db.scalars(
            select(RecommendationItem)
            .join(
                RecommendationLog,
                RecommendationItem.recommendation_id == RecommendationLog.id,
            )
            .join(MoodSession, RecommendationLog.mood_session_id == MoodSession.id)
            .where(
                RecommendationLog.id == recommendation_id,
                MoodSession.user_id == user_id,
            )
            .order_by(RecommendationItem.rank.asc())
        )
    )
    if not items:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return items


def _resolved_schema(mapping) -> SpotifyResolvedTrack:
    return SpotifyResolvedTrack(
        recommendation_item_id=mapping.recommendation_item_id,
        spotify_track_id=mapping.spotify_track_id,
        spotify_uri=mapping.spotify_uri,
        spotify_url=mapping.spotify_url,
    )


@router.get("/status", response_model=SpotifyStatusResponse)
def spotify_status(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SpotifyStatusResponse:
    connection = spotify_service.get_connection(db, user.id)
    return SpotifyStatusResponse(
        configured=spotify_service.configured(),
        connected=connection is not None,
        display_name=connection.display_name if connection else None,
        account_id=connection.spotify_account_id if connection else None,
    )


@router.get("/connect", response_model=SpotifyConnectResponse)
def connect(
    user: Annotated[User, Depends(get_current_user)],
) -> SpotifyConnectResponse:
    if not spotify_service.configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Spotify app credentials are not configured",
        )
    return SpotifyConnectResponse(
        authorize_url=spotify_service.build_authorize_url(user.id)
    )


@router.get("/callback")
def callback(
    db: Annotated[Session, Depends(get_db)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    if not state:
        raise HTTPException(status_code=400, detail="Missing Spotify authorization state")
    user_id = decode_spotify_oauth_state(state)
    if not db.get(User, user_id):
        raise HTTPException(status_code=404, detail="User no longer exists")

    if error:
        query = urlencode({"spotify": "denied"})
        return RedirectResponse(f"{settings.frontend_url}/settings?{query}")
    if not code:
        raise HTTPException(status_code=400, detail="Missing Spotify authorization code")

    try:
        token_payload = spotify_service.exchange_code(code)
        spotify_service.save_connection(db, user_id, token_payload)
    except HTTPException:
        query = urlencode({"spotify": "error"})
        return RedirectResponse(f"{settings.frontend_url}/settings?{query}")

    query = urlencode({"spotify": "connected"})
    return RedirectResponse(f"{settings.frontend_url}/settings?{query}")


@router.delete("/connection", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    spotify_service.disconnect(db, user.id)


@router.post(
    "/recommendations/{recommendation_id}/resolve",
    response_model=SpotifyResolutionResponse,
)
def resolve_recommendation_tracks(
    recommendation_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SpotifyResolutionResponse:
    items = _recommendation_items_for_user(db, recommendation_id, user.id)
    resolved, unresolved = spotify_service.resolve_items(db, user.id, items)
    return SpotifyResolutionResponse(
        recommendation_id=recommendation_id,
        tracks=[_resolved_schema(mapping) for mapping in resolved],
        unresolved_item_ids=unresolved,
    )


@router.post("/playlists/export", response_model=SpotifyPlaylistExportResponse)
def export_playlist(
    payload: SpotifyPlaylistExportRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SpotifyPlaylistExportResponse:
    items = _recommendation_items_for_user(db, payload.recommendation_id, user.id)
    name = payload.name or "Mood Playlist"
    playlist, resolved, unresolved = spotify_service.create_playlist(
        db=db,
        user_id=user.id,
        name=name,
        description="Generated by Mood Playlist from your mood transition and listening context.",
        items=items,
        public=payload.public,
    )
    playlist_url = (playlist.get("external_urls") or {}).get("spotify")
    if not playlist_url and playlist.get("id"):
        playlist_url = f"https://open.spotify.com/playlist/{playlist['id']}"
    if not playlist_url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Spotify did not return a playlist URL",
        )

    # Saving the generated playlist is an explicit positive signal. Record one
    # save event per exported recommendation item, but do not duplicate the same
    # save if the user exports the playlist repeatedly.
    added_save_signal = False
    for mapping in resolved:
        existing = db.scalar(
            select(Feedback).where(
                Feedback.user_id == user.id,
                Feedback.recommendation_item_id == mapping.recommendation_item_id,
                Feedback.action == "save",
            )
        )
        if existing is None:
            db.add(
                Feedback(
                    user_id=user.id,
                    recommendation_item_id=mapping.recommendation_item_id,
                    action="save",
                )
            )
            added_save_signal = True

    if added_save_signal:
        db.flush()
        preference_profile_service.rebuild_and_persist(db, user.id)
        db.commit()

    return SpotifyPlaylistExportResponse(
        playlist_id=playlist["id"],
        playlist_name=playlist.get("name") or name,
        playlist_url=playlist_url,
        exported_count=len(resolved),
        tracks=[_resolved_schema(mapping) for mapping in resolved],
        unresolved_item_ids=unresolved,
    )
