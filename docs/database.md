# Database — v0.4

SQLite remains the local default; PostgreSQL is supported by the SQLAlchemy configuration and is the target for deployment.

## Main tables

- `users` — identity and recommendation preferences.
- `mood_sessions` — raw mood request plus source/target mood coordinates and model metadata.
- `recommendation_logs` — one generated recommendation event and algorithm version.
- `recommendation_items` — ranked tracks, score breakdown and explanation.
- `feedback` — like/dislike/skip/save/open/replace events.
- `spotify_connections` — encrypted OAuth tokens per user.
- `spotify_track_resolutions` — cached mapping from recommendation item to Spotify identity.
- `track_catalog` — v0.4 music retrieval catalogue.

## track_catalog

Important columns:

- `track_id` (stable internal identity), `spotify_track_id` (canonical Spotify identity when known), `track_name`, `artist_name`
- `language`, `genre`, `contexts`
- `valence`, `energy`, `danceability`
- `acousticness`, `instrumentalness`, `liveness`, `speechiness`
- `tempo`, `loudness`, `popularity`, `familiarity`
- `feature_source`, `source_name`

`track_id` is deliberately stable across catalogue upgrades so older feedback remains joinable. `spotify_track_id` is stored separately when a dataset row can be mapped to Spotify directly.

`feature_source` is critical for provenance. `kaggle_audio_features` rows contain imported dataset attributes; `curated_proxy` rows are fallback development metadata and are never described as measured Spotify features.

For local upgrades, `Base.metadata.create_all()` creates the new table automatically. Production migration work remains scheduled for Alembic.
