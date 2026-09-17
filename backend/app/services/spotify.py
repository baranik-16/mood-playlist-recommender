from __future__ import annotations

import base64
import re
from difflib import SequenceMatcher
from datetime import datetime, timedelta, timezone
from typing import Iterable
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_spotify_oauth_state,
    decrypt_secret,
    encrypt_secret,
)
from app.models import RecommendationItem, SpotifyConnection, SpotifyTrackResolution, TrackCatalog


class SpotifyReauthorizationRequired(RuntimeError):
    """Raised when Spotify requires the user to authorize the app again."""


class SpotifyService:
    authorize_url = "https://accounts.spotify.com/authorize"
    token_url = "https://accounts.spotify.com/api/token"
    api_base = "https://api.spotify.com/v1"
    scopes = "playlist-modify-private playlist-modify-public user-read-private"

    def configured(self) -> bool:
        return bool(settings.spotify_client_id and settings.spotify_client_secret)

    def build_authorize_url(self, user_id: str) -> str:
        if not settings.spotify_client_id:
            raise RuntimeError("Spotify is not configured")
        state_token = create_spotify_oauth_state(user_id)
        params = {
            "client_id": settings.spotify_client_id,
            "response_type": "code",
            "redirect_uri": settings.spotify_redirect_uri,
            "scope": self.scopes,
            "state": state_token,
            "show_dialog": "false",
        }
        return f"{self.authorize_url}?{urlencode(params)}"

    def _basic_authorization(self) -> str:
        if not self.configured():
            raise RuntimeError("Spotify is not configured")
        value = f"{settings.spotify_client_id}:{settings.spotify_client_secret}".encode()
        return f"Basic {base64.b64encode(value).decode()}"

    def exchange_code(self, code: str) -> dict:
        with httpx.Client(timeout=20) as client:
            response = client.post(
                self.token_url,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.spotify_redirect_uri,
                },
                headers={
                    "Authorization": self._basic_authorization(),
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
        self._raise_for_spotify(response, "Could not connect Spotify")
        return response.json()

    def refresh_access_token(self, refresh_token: str) -> dict:
        with httpx.Client(timeout=20) as client:
            response = client.post(
                self.token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                },
                headers={
                    "Authorization": self._basic_authorization(),
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
        if response.status_code == 400:
            try:
                if response.json().get("error") == "invalid_grant":
                    raise SpotifyReauthorizationRequired(
                        "Spotify authorization expired or was revoked"
                    )
            except ValueError:
                pass
        self._raise_for_spotify(response, "Could not refresh Spotify access")
        return response.json()

    @staticmethod
    def _bearer(access_token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token}"}

    def get_profile(self, access_token: str) -> dict:
        with httpx.Client(timeout=20) as client:
            response = client.get(
                f"{self.api_base}/me", headers=self._bearer(access_token)
            )
        self._raise_for_spotify(response, "Could not read Spotify profile")
        return response.json()

    def save_connection(self, db: Session, user_id: str, token_payload: dict) -> SpotifyConnection:
        access_token = token_payload.get("access_token")
        refresh_token = token_payload.get("refresh_token")
        if not access_token or not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Spotify did not return the required OAuth tokens",
            )

        profile = self.get_profile(access_token)
        now = datetime.now(timezone.utc)
        expires_in = int(token_payload.get("expires_in", 3600))
        connection = db.scalar(
            select(SpotifyConnection).where(SpotifyConnection.user_id == user_id)
        )
        if connection is None:
            connection = SpotifyConnection(
                user_id=user_id,
                access_token_ciphertext="",
                refresh_token_ciphertext="",
                access_token_expires_at=now,
            )
            db.add(connection)

        connection.spotify_account_id = profile.get("account_id") or profile.get("id")
        connection.display_name = profile.get("display_name")
        connection.access_token_ciphertext = encrypt_secret(access_token)
        connection.refresh_token_ciphertext = encrypt_secret(refresh_token)
        connection.scope = token_payload.get("scope", "")
        connection.access_token_expires_at = now + timedelta(seconds=max(1, expires_in))
        connection.refresh_token_issued_at = now
        connection.updated_at = now
        db.commit()
        db.refresh(connection)
        return connection

    def get_connection(self, db: Session, user_id: str) -> SpotifyConnection | None:
        return db.scalar(
            select(SpotifyConnection).where(SpotifyConnection.user_id == user_id)
        )

    def disconnect(self, db: Session, user_id: str) -> None:
        connection = self.get_connection(db, user_id)
        if connection:
            db.delete(connection)
            db.commit()

    @staticmethod
    def _aware(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def get_valid_access_token(self, db: Session, user_id: str) -> str:
        connection = self.get_connection(db, user_id)
        if not connection:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Connect Spotify before using this feature",
            )

        now = datetime.now(timezone.utc)
        expires_at = self._aware(connection.access_token_expires_at)
        if expires_at > now + timedelta(seconds=60):
            return decrypt_secret(connection.access_token_ciphertext)

        refresh_token = decrypt_secret(connection.refresh_token_ciphertext)
        try:
            refreshed = self.refresh_access_token(refresh_token)
        except SpotifyReauthorizationRequired as exc:
            db.delete(connection)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Spotify authorization expired. Please reconnect Spotify.",
            ) from exc

        new_access = refreshed.get("access_token")
        if not new_access:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Spotify refresh did not return an access token",
            )
        connection.access_token_ciphertext = encrypt_secret(new_access)
        if refreshed.get("refresh_token"):
            connection.refresh_token_ciphertext = encrypt_secret(
                refreshed["refresh_token"]
            )
        connection.scope = refreshed.get("scope", connection.scope)
        connection.access_token_expires_at = now + timedelta(
            seconds=int(refreshed.get("expires_in", 3600))
        )
        connection.updated_at = now
        db.commit()
        return new_access

    @staticmethod
    def _normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()

    @classmethod
    def _candidate_score(
        cls, item: dict, track_name: str, primary_artist: str
    ) -> tuple[float, float, float]:
        """Return (combined, track, artist) confidence for a Spotify search hit.

        Search ranking alone is not enough for an "exact Spotify link" feature: an
        ambiguous title can otherwise resolve to the wrong recording. We therefore
        compare normalized title + artist metadata and leave low-confidence hits
        unresolved instead of silently linking the wrong song.
        """
        target_track = cls._normalize(track_name)
        target_artist = cls._normalize(primary_artist)
        item_track = cls._normalize(str(item.get("name", "")))
        item_artists = [
            cls._normalize(str(artist.get("name", "")))
            for artist in item.get("artists", [])
            if artist.get("name")
        ]

        if not target_track or not item_track or not target_artist or not item_artists:
            return 0.0, 0.0, 0.0

        track_similarity = SequenceMatcher(None, target_track, item_track).ratio()
        if target_track in item_track or item_track in target_track:
            track_similarity = max(track_similarity, 0.94)

        artist_similarity = max(
            SequenceMatcher(None, target_artist, candidate).ratio()
            for candidate in item_artists
        )
        if any(
            target_artist in candidate or candidate in target_artist
            for candidate in item_artists
        ):
            artist_similarity = max(artist_similarity, 0.97)

        combined = 0.72 * track_similarity + 0.28 * artist_similarity
        return combined, track_similarity, artist_similarity

    @classmethod
    def _best_search_hit(
        cls, items: list[dict], track_name: str, primary_artist: str
    ) -> dict | None:
        ranked = sorted(
            (
                (cls._candidate_score(item, track_name, primary_artist), item)
                for item in items
            ),
            key=lambda pair: pair[0][0],
            reverse=True,
        )
        if not ranked:
            return None

        (combined, track_score, artist_score), best = ranked[0]
        # Be deliberately conservative: a missing link is preferable to opening a
        # different song. The thresholds still allow common suffixes such as
        # "Remastered", "Stereo" and featured-artist variants.
        if combined < 0.82 or track_score < 0.78 or artist_score < 0.62:
            return None
        return best

    def search_track(self, access_token: str, track_name: str, artist_name: str) -> dict | None:
        # The first artist gives Spotify search a cleaner field filter when the
        # notebook stores collaborators as "Artist A;Artist B".
        primary_artist = artist_name.split(";")[0].strip()
        q = f'track:"{track_name}" artist:"{primary_artist}"'
        with httpx.Client(timeout=20) as client:
            response = client.get(
                f"{self.api_base}/search",
                params={"q": q, "type": "track", "limit": 5},
                headers=self._bearer(access_token),
            )
        self._raise_for_spotify(response, f"Could not resolve {track_name} on Spotify")
        items = (response.json().get("tracks") or {}).get("items") or []
        if not items:
            # Fallback without field filters handles punctuation/remaster naming.
            with httpx.Client(timeout=20) as client:
                response = client.get(
                    f"{self.api_base}/search",
                    params={
                        "q": f"{track_name} {primary_artist}",
                        "type": "track",
                        "limit": 5,
                    },
                    headers=self._bearer(access_token),
                )
            self._raise_for_spotify(
                response, f"Could not resolve {track_name} on Spotify"
            )
            items = (response.json().get("tracks") or {}).get("items") or []
        if not items:
            return None
        return self._best_search_hit(items, track_name, primary_artist)

    @staticmethod
    def _looks_like_spotify_track_id(value: str) -> bool:
        return re.fullmatch(r"[A-Za-z0-9]{22}", value or "") is not None

    def resolve_items(
        self,
        db: Session,
        user_id: str,
        items: Iterable[RecommendationItem],
    ) -> tuple[list[SpotifyTrackResolution], list[str]]:
        access_token = self.get_valid_access_token(db, user_id)
        resolved: list[SpotifyTrackResolution] = []
        unresolved: list[str] = []

        for item in items:
            cached = db.scalar(
                select(SpotifyTrackResolution).where(
                    SpotifyTrackResolution.recommendation_item_id == item.id
                )
            )
            if cached:
                resolved.append(cached)
                continue

            # Keep the recommendation item's internal track id stable across
            # catalogue upgrades so historical feedback remains joinable. When
            # the catalogue knows the canonical Spotify id, resolve directly;
            # otherwise preserve compatibility with raw-dataset rows whose
            # internal id is itself a Spotify track id. Curated seed rows fall
            # back to conservative title/artist search.
            catalog_track = db.scalar(
                select(TrackCatalog).where(TrackCatalog.track_id == item.track_id)
            )
            canonical_id = (catalog_track.spotify_track_id if catalog_track else None)
            direct_id = canonical_id if self._looks_like_spotify_track_id(canonical_id or "") else None
            if direct_id is None and self._looks_like_spotify_track_id(item.track_id):
                direct_id = item.track_id

            if direct_id:
                mapping = SpotifyTrackResolution(
                    recommendation_item_id=item.id,
                    spotify_track_id=direct_id,
                    spotify_uri=f"spotify:track:{direct_id}",
                    spotify_url=f"https://open.spotify.com/track/{direct_id}",
                )
            else:
                result = self.search_track(
                    access_token=access_token,
                    track_name=item.track_name,
                    artist_name=item.artist_name,
                )
                if not result or not result.get("id") or not result.get("uri"):
                    unresolved.append(item.id)
                    continue

                spotify_url = (result.get("external_urls") or {}).get("spotify")
                if not spotify_url:
                    spotify_url = f"https://open.spotify.com/track/{result['id']}"
                mapping = SpotifyTrackResolution(
                    recommendation_item_id=item.id,
                    spotify_track_id=result["id"],
                    spotify_uri=result["uri"],
                    spotify_url=spotify_url,
                )
            db.add(mapping)
            db.flush()
            resolved.append(mapping)

        db.commit()
        return resolved, unresolved

    def create_playlist(
        self,
        db: Session,
        user_id: str,
        name: str,
        description: str,
        items: list[RecommendationItem],
        public: bool = False,
    ) -> tuple[dict, list[SpotifyTrackResolution], list[str]]:
        access_token = self.get_valid_access_token(db, user_id)
        resolved, unresolved = self.resolve_items(db, user_id, items)
        if not resolved:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="None of the recommended tracks could be resolved on Spotify",
            )

        with httpx.Client(timeout=20) as client:
            response = client.post(
                f"{self.api_base}/me/playlists",
                json={"name": name, "description": description, "public": public},
                headers={
                    **self._bearer(access_token),
                    "Content-Type": "application/json",
                },
            )
        self._raise_for_spotify(response, "Could not create Spotify playlist")
        playlist = response.json()
        playlist_id = playlist.get("id")
        if not playlist_id:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Spotify created a playlist without returning an ID",
            )

        uris = [mapping.spotify_uri for mapping in resolved]
        with httpx.Client(timeout=20) as client:
            response = client.post(
                f"{self.api_base}/playlists/{playlist_id}/items",
                json={"uris": uris},
                headers={
                    **self._bearer(access_token),
                    "Content-Type": "application/json",
                },
            )
        self._raise_for_spotify(response, "Playlist was created but tracks could not be added")
        return playlist, resolved, unresolved

    @staticmethod
    def _raise_for_spotify(response: httpx.Response, fallback: str) -> None:
        if response.is_success:
            return
        detail = fallback
        retry_after = response.headers.get("Retry-After")
        try:
            body = response.json()
            reason = body.get("reason") if isinstance(body, dict) else None
            error = body.get("error") if isinstance(body, dict) else None
            if isinstance(error, dict):
                detail = error.get("message") or detail
            elif isinstance(error, str):
                detail = error
            if reason == "QUOTA_EXCEEDED":
                detail = "Spotify development quota has been exceeded. Try again later."
        except ValueError:
            pass
        if response.status_code == 429 and retry_after:
            detail = f"{detail} Retry after {retry_after} seconds."
        raise HTTPException(
            status_code=response.status_code
            if 400 <= response.status_code < 500
            else status.HTTP_502_BAD_GATEWAY,
            detail=detail,
        )


spotify_service = SpotifyService()
