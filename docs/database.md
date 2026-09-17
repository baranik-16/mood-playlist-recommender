# Database — v0.5

SQLite remains the local default; PostgreSQL is supported by SQLAlchemy and remains the deployment target.

## Main tables

- `users` — identity and explicit recommendation preferences.
- `mood_sessions` — mood request, source/target mood coordinates and model metadata.
- `recommendation_logs` — generated recommendation event and algorithm version.
- `recommendation_items` — ranked tracks, score breakdown and explanation.
- `feedback` — like/dislike/skip/save/open/replace events.
- `user_taste_profiles` — persisted v0.5 behavioral preference summary.
- `spotify_connections` — encrypted OAuth tokens per user.
- `spotify_track_resolutions` — cached recommendation-item → Spotify identity mapping.
- `track_catalog` — multilingual music retrieval catalogue.

## user_taste_profiles

One row per user. It stores derived aggregates only; raw feedback remains in `feedback`.

Important fields:

- `profile_version`, `event_count`, `positive_count`, `negative_count`
- `weighted_event_mass`, `strength`
- `positive_centroid`, `negative_centroid`
- `genre_affinity`, `language_affinity`, `artist_affinity`, `context_affinity`
- `context_centroids`, `context_event_counts`
- `last_feedback_at`, `updated_at`

The profile is rebuilt from first-party interactions with recency weighting and persisted after feedback. This avoids rescanning the complete interaction history during every recommendation request.

## track_catalog

Important columns:

- stable `track_id`, optional canonical `spotify_track_id`, `track_name`, `artist_name`
- `language`, `genre`, `contexts`
- `valence`, `energy`, `danceability`, `acousticness`, `instrumentalness`, `liveness`, `speechiness`
- `tempo`, `loudness`, `popularity`, `familiarity`
- `feature_source`, `source_name`

`feature_source` keeps dataset-derived audio features separate from curated development proxy values.

For local upgrades, `Base.metadata.create_all()` creates additive tables automatically. Production migration work remains scheduled for Alembic.
