# Database Architecture & Migrations

The persistence layer uses **SQLAlchemy 2.0** and **Alembic** migrations, supporting **PostgreSQL 17** for production/Docker deployments and **SQLite** (anchored deterministically to `backend/mood_playlist.db`) for zero-setup local development.

## Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ MOOD_SESSIONS : creates
    USERS ||--o| USER_TASTE_PROFILES : owns
    USERS ||--o| SPOTIFY_CONNECTIONS : connects
    USERS ||--o{ FEEDBACK : submits
    MOOD_SESSIONS ||--o{ RECOMMENDATION_LOGS : generates
    RECOMMENDATION_LOGS ||--o{ RECOMMENDATION_ITEMS : contains
    RECOMMENDATION_ITEMS ||--o| SPOTIFY_TRACK_RESOLUTIONS : resolves_to
    RECOMMENDATION_ITEMS ||--o{ FEEDBACK : receives
    TRACK_CATALOG ||..o{ RECOMMENDATION_ITEMS : referenced_by_track_id

    USERS {
        string id PK
        string email UK
        string display_name
        string password_hash
        json preferred_genres
        json preferred_languages
        float exploration_default
        datetime created_at
        datetime updated_at
    }
    MOOD_SESSIONS {
        string id PK
        string user_id FK
        text text_input
        string context
        string transition_intent
        float source_valence
        float source_arousal
        float target_valence
        float target_arousal
        json emotions
        string model_version
        datetime created_at
    }
    RECOMMENDATION_LOGS {
        string id PK
        string mood_session_id FK
        float exploration
        int requested_count
        string algorithm_version
        datetime created_at
    }
    RECOMMENDATION_ITEMS {
        string id PK
        string recommendation_id FK
        string track_id
        string track_name
        string artist_name
        int rank
        float final_score
        json score_breakdown
        text explanation
    }
    FEEDBACK {
        string id PK
        string user_id FK
        string recommendation_item_id FK
        string action
        float value
        datetime created_at
    }
    USER_TASTE_PROFILES {
        string id PK
        string user_id FK
        string profile_version
        int event_count
        float strength
        json positive_centroid
        json negative_centroid
        json context_centroids
        datetime updated_at
    }
    TRACK_CATALOG {
        string id PK
        string track_id UK
        string spotify_track_id
        string language
        string genre
        float valence
        float energy
        float danceability
        float popularity
        string feature_source
    }
```

## Indexes & Constraints

Migration `0002_indexes_and_constraints` adds production query indexes and integrity constraints:

- `ix_track_catalog_lang_val_eng` on `(language, valence, energy)` — accelerates strict regional and preferred-language bounding-box retrieval over the 55k-track catalogue.
- `ix_track_catalog_val_eng` on `(valence, energy)` — accelerates unconstrained mood-space retrieval.
- `ix_mood_sessions_user_created` on `(user_id, created_at)` — accelerates Mood Journey & History queries.
- `ix_recommendation_logs_session_created` on `(mood_session_id, created_at)` — accelerates exposure lookback queries.
- `ix_recommendation_items_rec_rank` on `(recommendation_id, rank)` — accelerates ordered playlist reads.
- `ix_feedback_user_created` on `(user_id, created_at)` — accelerates taste-profile rebuilds.
- `uq_feedback_user_item_action` on `(user_id, recommendation_item_id, action)` — enforces idempotent feedback at the database layer.
- `ON DELETE CASCADE` on all user/session/recommendation foreign keys (with `PRAGMA foreign_keys=ON` enabled on SQLite connections) so `DELETE /api/v1/users/me` and `DELETE /api/v1/users/me/history` clean up all child rows atomically.

## Deterministic SQLite Path Resolution

Relative SQLite URLs such as `sqlite:///./mood_playlist.db` are automatically normalized relative to `backend/` in `app/core/config.py`, preventing split databases when scripts are run from the repository root versus `backend/`.

## Migration Commands

### Fresh Database (PostgreSQL or SQLite)

```powershell
cd backend
.\venv\Scripts\Activate.ps1
alembic upgrade head
```

### Safe Upgrade from Pre-Alembic v0.4/v0.5 SQLite Dev Database

`backend/scripts/migrate.py` detects existing pre-Alembic tables, stamps `0001_initial_schema` non-destructively (preserving all user accounts, encrypted Spotify tokens, sessions, feedback, and catalogue tracks), deduplicates any repeated feedback rows, and upgrades to `head`:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\migrate.py
```

### Production Startup Policy

Set `ENVIRONMENT=production` and `AUTO_CREATE_TABLES=false`. The FastAPI lifespan handler will **never** execute `Base.metadata.create_all()` in production; schema changes must be applied explicitly through Alembic (`alembic upgrade head` or `python scripts/migrate.py`).
