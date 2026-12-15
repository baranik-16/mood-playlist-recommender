# API Reference

Base URL (local): `http://127.0.0.1:8000`  
API Prefix: `/api/v1`  
Authentication: Bearer JWT (`Authorization: Bearer <access_token>`)  
Response Headers: Every response includes `X-Request-ID` and `X-Process-Time-Ms`.

---

## Health & Observability

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Liveness & DB connectivity check (`status`, `database`, `version`, `environment`). |
| `GET` | `/health/metrics` | No | Non-sensitive operational telemetry: emotion model state, catalogue size, and average/last/max latency (`emotion_inference_ms`, `catalog_retrieval_ms`, `ranking_ms`, `recommendation_total_ms`). |

## Authentication

| Method | Path | Auth | Rate Limit | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/auth/signup` | No | 30/min/IP | Register a new user with Argon2 password hash and return JWT. |
| `POST` | `/api/v1/auth/login` | No | 30/min/IP | Authenticate existing user and return JWT. |

## User Profile, Preferences & Privacy Controls

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/users/me` | Yes | Return authenticated user profile and preferences. |
| `PATCH` | `/api/v1/users/me/preferences` | Yes | Update `preferred_genres`, `preferred_languages` (`english`, `tamil`, `telugu`, `hindi`), and `exploration_default` (`0.0–1.0`). |
| `GET` | `/api/v1/users/me/export` | Yes | Export all personal data (account metadata, taste profile, mood sessions, recommendations, feedback) as JSON. Excludes password hashes and Spotify OAuth tokens. |
| `DELETE` | `/api/v1/users/me/history` | Yes | Permanently delete all mood sessions, recommendation logs/items, and feedback for the user and reset their taste profile. |
| `DELETE` | `/api/v1/users/me` | Yes | Permanently delete the user account and all cascaded data (`204 No Content`). |

## Emotion Analysis, Models & Catalogue

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/models/emotion/status` | No | Inspect active emotion backend (`transformer-local`, `transformer-hub`, `rules`), version, `loaded`, `using_fallback`, and threshold configuration. |
| `GET` | `/api/v1/catalog/status` | No | Inspect total catalogue tracks, per-language counts, feature-source counts, and `using_full_catalog`. |
| `POST` | `/api/v1/moods/analyze` | Yes | Run GoEmotions inference and valence/arousal transition mapping without generating a playlist. |

## Recommendations & Feedback

| Method | Path | Auth | Rate Limit | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/recommendations/generate` | Yes | 60/min/IP | Full pipeline: emotion inference → transition target → language resolution → candidate retrieval → personalized hybrid ranking + MMR → explainable playlist. |
| `POST` | `/api/v1/feedback` | Yes | — | Record idempotent feedback (`like`, `save`, `open`, `skip`, `dislike`, `replace`) on a user-owned recommendation item and immediately rebuild the user's persisted taste profile. `like` and `dislike` are mutually exclusive. |

## Personalization

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/personalization/profile` | Yes | Return persisted taste profile (`strength`, positive/negative audio centroids, bounded affinities, context-specific centroids and counts). |
| `POST` | `/api/v1/personalization/profile/rebuild` | Yes | Recompute and persist the user's taste profile from first-party feedback history. |
| `GET` | `/api/v1/personalization/evaluation` | Yes | Return honest behavioral diagnostics (event counts, positive/save/skip rates, evaluation readiness). Never claims Precision@K/NDCG without held-out relevance data. |

## History & Mood Journey

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/history?limit=20` | Yes | Return user's chronological mood sessions with nested generated playlists. |
| `GET` | `/api/v1/journey?limit=30` | Yes | Return time-series valence/arousal trajectory and averages for charting. |

## Spotify OAuth Integration

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/spotify/status` | Yes | Check whether Spotify app credentials are configured and whether the current user is connected. |
| `GET` | `/api/v1/spotify/connect` | Yes | Return signed-state Spotify OAuth Authorization Code URL (`playlist-modify-private`, `playlist-modify-public`, `user-read-private`). |
| `GET` | `/api/v1/spotify/callback` | State JWT | Exchange OAuth authorization code, encrypt access/refresh tokens with Fernet, persist connection, and redirect back to `/settings`. |
| `DELETE` | `/api/v1/spotify/connection` | Yes | Remove stored encrypted Spotify tokens for the user (`204 No Content`). |
| `POST` | `/api/v1/spotify/recommendations/{id}/resolve` | Yes | Resolve user-owned recommendation tracks to exact Spotify track links (direct canonical ID when available, conservative title+artist matcher otherwise). |
| `POST` | `/api/v1/spotify/playlists/export` | Yes | Create a Spotify playlist (private by default), populate resolved tracks, and record one idempotent `save` feedback signal per exported track. |
