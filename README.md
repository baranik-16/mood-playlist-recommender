# Mood Playlist — AI Mood-to-Music Recommendation App

A production-oriented rebuild of the original Google Colab **Mood Based Playlist Generator**. The application accepts natural-language mood input, performs multi-label GoEmotions inference, maps emotions into continuous valence/arousal coordinates, applies a desired mood transition and listening context, retrieves from a multilingual music catalogue, personalizes ranking from first-party feedback, and exports playlists to Spotify.

## v0.5 — Persistent feedback-driven personalization

v0.5 upgrades the lightweight feedback weighting from v0.4 into a persistent personalization subsystem.

### What changed

- Added a persistent `user_taste_profiles` table.
- Feedback profiles are rebuilt after valid user actions and reused during ranking.
- Feedback is recency-weighted; recent actions matter more than old ones.
- Duplicate clicks for the same recommendation/action are deduplicated during learning.
- Learns positive and negative feature centroids across valence, energy, danceability, acousticness, instrumentalness and speechiness.
- Learns bounded artist, genre, language and context affinities.
- Learns **context-specific taste**, so gym preferences can differ from study/relaxation preferences.
- Adds recent track/artist exposure tracking and repeat suppression.
- Repeat suppression is stronger toward the **Discover** end and softer toward **Familiar**.
- Ranker upgraded to `hybrid-mood-ranker-v6-personalized`.
- Added `repeat_freshness` to the explainable recommendation score.
- Added a dedicated **Taste profile** page with profile strength, learned feature preferences, affinities and evaluation readiness.
- Exporting a generated playlist to Spotify records one idempotent `save` signal per exported track so explicit saves contribute to personalization.
- Added safe behavioral diagnostics without falsely claiming Precision@K/NDCG before enough held-out relevance data exists.

## Product flow

```text
User text
   ↓
GoEmotions transformer
   ↓
Multi-label emotion probabilities
   ↓
Current valence / arousal
   ↓
Desired mood transition + context
   ↓
Target mood
   ↓
English / Tamil / Telugu / Hindi catalogue retrieval
   ↓
Language constraints / preferences
   ↓
Persistent first-party taste profile
   ↓
Recent exposure / repeat suppression
   ↓
Hybrid ranking + MMR diversity
   ↓
Explainable playlist
   ↓
Spotify track links / playlist export
   ↓
Like / Save / Open / Skip / Dislike / Replace
   ↓
Updated taste profile
```

## Recommendation ranking

v0.5 base relevance weights:

- target mood — 38%
- source mood continuity — 6%
- context compatibility — 14%
- saved + learned taste — 18%
- language — 8%
- Familiar ↔ Discover — 7%
- repeat freshness — 6%
- popularity / quality — 3%

MMR-style diversity is applied during selection after base scoring.

## Personalization behavior

Positive signals:

- Like
- Save
- Open on Spotify

Negative signals:

- Dislike
- Skip
- Replace

The taste model learns gradually rather than allowing one click to dominate ranking. It stores only derived preference aggregates plus the app's own feedback history; Spotify passwords are never received, and Spotify content is not used to train the emotion model.

## Languages

Language intent priority:

1. language explicitly written in the mood request — hard constraint
2. session language selection — hard constraint
3. saved language interests — soft preference
4. no preference — complete catalogue eligible

Examples:

- `I want sad Tamil songs` → Tamil-only mood-matched playlist
- `Give me energetic Hindi songs for the gym` → Hindi-only high-energy playlist
- saved Telugu preference + generic mood request → Telugu strongly represented with optional discovery

## Emotion model

Runtime order:

1. local `ml/artifacts/go_emotion_model_final/` when present
2. Hugging Face `SamLowe/roberta-base-go_emotions`
3. explicit rules fallback only when transformer loading fails and fallback is enabled

Historical notebook baseline stored in `ml/artifacts/notebook_baseline_manifest.json`:

- DistilBERT GoEmotions
- 168,980 train / 42,245 test rows
- Micro F1 0.3650
- Precision 0.6143
- Recall 0.2597
- Subset accuracy 0.2410

These are original notebook results, not newly recomputed v0.5 metrics.

## Catalogue

The bundled seed works without a download. The large catalogue is created by:

```powershell
.\scripts\setup-catalog.ps1
```

Generated full catalogue files are intentionally excluded from Git. `feature_source` keeps imported dataset audio features distinct from curated development proxy metadata.

## Repository structure

```text
mood-playlist-app-v0.5/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── ml/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── data/
│   ├── scripts/
│   │   ├── build_catalog.py
│   │   ├── evaluate_recommender.py
│   │   └── evaluate_personalization.py
│   └── tests/
├── frontend/
├── ml/
├── notebooks/
├── docs/
├── scripts/
└── docker-compose.yml
```

## Upgrade from v0.4

Preserve these files from the verified v0.4 backend:

```text
backend/.env
backend/mood_playlist.db
```

Keep the same `SECRET_KEY` with the existing database because stored Spotify OAuth tokens are encrypted with it.

v0.5 only adds an additive `user_taste_profiles` table, so the local startup `create_all()` path creates it automatically. Existing feedback is incorporated when the profile is first requested or rebuilt.

## Local setup

From the project root:

```powershell
.\scripts\setup-backend.ps1
.\scripts\setup-ml.ps1
.\scripts\setup-catalog.ps1
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Backend:

```powershell
cd backend
venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://localhost:3000`.

## Verification

Run from the project root:

```powershell
.\scripts\verify.ps1
```

The v0.5 verification pipeline checks:

1. Python/ML syntax
2. backend tests
3. catalogue constraint/diversity sanity evaluation
4. personalization engineering sanity evaluation
5. transformer dependency/runtime status
6. frontend lint
7. production Next.js build

The synthetic personalization evaluator validates engineering behavior only. It does **not** claim user-relevance metrics.

## Git checkpoints

See `docs/git-workflow.md`. The intended process is:

```text
finish engineering release → verify → commit/push → tag stable checkpoint → start next release
```

Secrets, local databases, virtual environments, model weights, node modules, Next.js output and generated catalogue files are excluded by `.gitignore`.

## Current next step after v0.5

Move persistence to PostgreSQL with Alembic migrations, then add CI/CD, deployment configuration, monitoring and final portfolio documentation.
