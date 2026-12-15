from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import TrackCatalog
from app.schemas.mood import MoodPoint


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
SEED_CATALOG_PATH = DATA_DIR / "catalog_seed.csv"
FULL_CATALOG_PATH = DATA_DIR / "catalog_full.csv"


@dataclass(frozen=True)
class CatalogStatus:
    total_tracks: int
    languages: dict[str, int]
    feature_sources: dict[str, int]
    using_full_catalog: bool


class CatalogService:
    """Catalogue persistence + retrieval.

    The app always has a bundled multilingual seed catalogue so local development
    works immediately. `scripts/setup-catalog.ps1` can replace/augment it with the
    notebook's public Kaggle Spotify-tracks dataset. Dataset rows keep their real
    valence/energy/audio features; curated regional overlays retain an explicit
    `curated_proxy` source label when no dataset match exists.
    """

    candidate_pool_size = 900
    preferred_language_pool_per_language = 180

    def __init__(self) -> None:
        self._cached_status: CatalogStatus | None = None
        self._cached_bind_url: str | None = None

    def invalidate_cache(self) -> None:
        self._cached_status = None
        self._cached_bind_url = None

    @staticmethod
    def _bind_url(db: Session) -> str:
        bind = db.get_bind()
        return str(getattr(bind, "url", "")) if bind is not None else ""

    @staticmethod
    def _float(value: str | float | int | None, default: float = 0.0) -> float:
        try:
            return float(value) if value not in (None, "") else default
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _contexts(value: str | list[str] | None) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if not value:
            return ["general"]
        return [item.strip() for item in str(value).split("|") if item.strip()] or ["general"]

    def _row_to_model(self, row: dict[str, str]) -> TrackCatalog:
        popularity = self._float(row.get("popularity"), 0.0)
        familiarity = self._float(row.get("familiarity"), popularity / 100.0)
        return TrackCatalog(
            track_id=str(row.get("track_id") or "").strip(),
            spotify_track_id=(str(row.get("spotify_track_id") or "").strip() or None),
            track_name=str(row.get("track_name") or "").strip(),
            artist_name=str(row.get("artists") or row.get("artist_name") or "").strip(),
            language=str(row.get("language") or "unknown").strip().lower(),
            genre=str(row.get("genre") or row.get("track_genre") or "general").strip().lower(),
            valence=min(1.0, max(0.0, self._float(row.get("valence"), 0.5))),
            energy=min(1.0, max(0.0, self._float(row.get("energy"), 0.5))),
            danceability=min(1.0, max(0.0, self._float(row.get("danceability"), 0.5))),
            acousticness=min(1.0, max(0.0, self._float(row.get("acousticness"), 0.0))),
            instrumentalness=min(1.0, max(0.0, self._float(row.get("instrumentalness"), 0.0))),
            liveness=min(1.0, max(0.0, self._float(row.get("liveness"), 0.0))),
            speechiness=min(1.0, max(0.0, self._float(row.get("speechiness"), 0.0))),
            tempo=max(0.0, self._float(row.get("tempo"), 0.0)),
            loudness=self._float(row.get("loudness"), 0.0),
            popularity=min(100.0, max(0.0, popularity)),
            familiarity=min(1.0, max(0.0, familiarity)),
            contexts=self._contexts(row.get("contexts")),
            feature_source=str(row.get("feature_source") or "curated_proxy").strip(),
            source_name=str(row.get("source_name") or "bundled_seed").strip(),
        )

    def import_csv(self, db: Session, path: Path, *, replace: bool = False) -> int:
        if not path.exists():
            raise FileNotFoundError(path)
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = [row for row in reader if row.get("track_id") and row.get("track_name")]

        if replace:
            db.execute(delete(TrackCatalog))
            db.flush()

        existing = set(db.scalars(select(TrackCatalog.track_id)).all()) if not replace else set()
        created = 0
        for row in rows:
            track_id = str(row.get("track_id") or "").strip()
            if not track_id or track_id in existing:
                continue
            model = self._row_to_model(row)
            if not model.artist_name:
                continue
            db.add(model)
            existing.add(track_id)
            created += 1
            if created % 2000 == 0:
                db.flush()
        db.commit()
        self.invalidate_cache()
        return created

    def ensure_seeded(self, db: Session) -> int:
        bind_url = self._bind_url(db)
        if self._cached_status is not None and self._cached_bind_url == bind_url and self._cached_status.total_tracks > 0:
            return self._cached_status.total_tracks
        count = db.scalar(select(func.count()).select_from(TrackCatalog)) or 0
        if count:
            return int(count)
        # Prefer a locally built full catalogue when setup-catalog has already run.
        source = FULL_CATALOG_PATH if FULL_CATALOG_PATH.exists() else SEED_CATALOG_PATH
        self.import_csv(db, source, replace=True)
        return int(db.scalar(select(func.count()).select_from(TrackCatalog)) or 0)

    def status(self, db: Session, *, refresh: bool = False) -> CatalogStatus:
        bind_url = self._bind_url(db)
        if not refresh and self._cached_status is not None and self._cached_bind_url == bind_url:
            return self._cached_status
        self.ensure_seeded(db)
        total = int(db.scalar(select(func.count()).select_from(TrackCatalog)) or 0)
        languages = {
            str(language): int(count)
            for language, count in db.execute(
                select(TrackCatalog.language, func.count()).group_by(TrackCatalog.language)
            ).all()
        }
        sources = {
            str(source): int(count)
            for source, count in db.execute(
                select(TrackCatalog.feature_source, func.count()).group_by(TrackCatalog.feature_source)
            ).all()
        }
        result = CatalogStatus(
            total_tracks=total,
            languages=languages,
            feature_sources=sources,
            using_full_catalog=bool(sources.get("kaggle_audio_features")),
        )
        if total > 0 and ":memory:" not in bind_url:
            self._cached_status = result
            self._cached_bind_url = bind_url
        return result

    def _nearest_query(
        self,
        target: MoodPoint,
        languages: list[str] | None,
        limit: int,
        radius: float,
    ):
        dv = TrackCatalog.valence - target.valence
        de = TrackCatalog.energy - target.arousal
        distance_sq = dv * dv + de * de
        clauses = [
            TrackCatalog.valence.between(max(0.0, target.valence - radius), min(1.0, target.valence + radius)),
            TrackCatalog.energy.between(max(0.0, target.arousal - radius), min(1.0, target.arousal + radius)),
        ]
        if languages:
            clauses.append(TrackCatalog.language.in_([item.lower() for item in languages]))
        return (
            select(TrackCatalog)
            .where(*clauses)
            .order_by(distance_sq.asc(), TrackCatalog.popularity.desc())
            .limit(limit)
        )

    def retrieve(
        self,
        db: Session,
        target: MoodPoint,
        strict_languages: list[str] | None = None,
        preferred_languages: list[str] | None = None,
        count_hint: int = 12,
    ) -> list[TrackCatalog]:
        self.ensure_seeded(db)
        strict = [item.lower() for item in (strict_languages or [])]
        preferred = [item.lower() for item in (preferred_languages or [])]
        pool_limit = max(self.candidate_pool_size, count_hint * 35)

        # Start with a tight mood-space bounding box when querying the full
        # catalogue so SQLite/PostgreSQL avoids sorting tens of thousands of
        # distant tracks, widening gracefully when a regional subset is sparse.
        radii = (0.20, 0.38, 0.70) if not strict else (0.38, 0.70)
        min_needed = min(pool_limit, max(count_hint * 8, 96)) if not strict else min(count_hint * 3, 40)
        rows: list[TrackCatalog] = []
        for radius in radii:
            rows = list(db.scalars(self._nearest_query(target, strict or None, pool_limit, radius)).all())
            if len(rows) >= min_needed:
                break

        # Soft language preferences need guaranteed representation in the
        # candidate pool even when those tracks are slightly farther away.
        if not strict and preferred:
            by_id = {track.track_id: track for track in rows}
            for language in preferred:
                extra = db.scalars(
                    self._nearest_query(
                        target,
                        [language],
                        self.preferred_language_pool_per_language,
                        0.45,
                    )
                ).all()
                if len(extra) < min(count_hint * 2, 24):
                    extra = db.scalars(
                        self._nearest_query(
                            target,
                            [language],
                            self.preferred_language_pool_per_language,
                            0.85,
                        )
                    ).all()
                for track in extra:
                    by_id.setdefault(track.track_id, track)
            rows = list(by_id.values())

        return rows


catalog_service = CatalogService()
