# Mood Playlist — AI Mood-to-Music Recommendation App

A production-oriented rebuild of the original Google Colab **Mood Based Playlist Generator**. The app accepts natural-language mood input, performs multi-label GoEmotions inference, maps the result into continuous valence/arousal coordinates, applies a desired mood transition and listening context, retrieves candidates from a multilingual track catalogue, and produces an explainable, diversity-aware playlist that can be opened or exported in Spotify.

## v0.4 — Multilingual catalogue + hybrid recommender

v0.4 upgrades the recommendation layer from a hard-coded tuple of songs to a **database-backed track catalogue and hybrid ranking pipeline**.

### What changed

- Added a persistent `track_catalog` table with valence, energy, danceability, acousticness, instrumentalness, speechiness, tempo, loudness, popularity, language, genre, contexts and feature provenance.
- Bundled a **134-track multilingual seed catalogue**: 32 English, 34 Tamil, 34 Telugu and 34 Hindi tracks so the application still works immediately without any external data download.
- Added `scripts/setup-catalog.ps1` to download/import a public ~60k-track multilingual Kaggle catalogue with explicit English/Tamil/Telugu/Hindi language labels and audio features. A `-Source notebook` option is also retained for the original notebook dataset (`maharshipandya/-spotify-tracks-dataset`).
- Dataset-derived rows are explicitly marked `kaggle_audio_features`; unmatched curated regional songs remain `curated_proxy`. The app never presents curated proxy values as Spotify-measured features.
- Candidate retrieval now happens in continuous valence/energy space with SQL pre-filtering instead of ranking every song in a Python constant.
- Added hybrid scoring using:
  - target-mood similarity
  - source-mood continuity
  - context compatibility
  - saved preferences
  - learned feedback profile
  - language preference/constraint
  - Familiar ↔ Discover control
  - lightweight popularity/quality signal
- Added **MMR-style diversity reranking** and an artist repetition cap to reduce near-duplicate playlists.
- Added feedback-based taste learning from `like`, `save`, `open`, `dislike`, `skip` and `replace` actions.
- Added catalogue status diagnostics in Settings.
- Stable internal track IDs are kept for feedback/history continuity, while canonical Spotify track IDs are stored separately when the full dataset supplies them; those IDs are reused directly for exact links/export. Curated seed tracks still use conservative title/artist resolution.
- Added an offline recommender sanity-evaluation script that reports language-constraint precision, artist diversity, genre diversity and mean target-mood similarity. It deliberately does **not** mislabel these as user-relevance Precision@K/NDCG metrics.

## Core product flow

```text
User text
   ↓
Transformer GoEmotions inference
   ↓
Multi-label emotion probabilities
   ↓
Current valence/arousal state
   ↓
Desired mood transition + context
   ↓
Target mood point
   ↓
Multilingual catalogue retrieval
   ↓
Language constraints/preferences
   ↓
Hybrid relevance scoring
   ↓
Feedback-aware taste score
   ↓
Diversity reranking
   ↓
Explainable playlist
   ↓
Spotify link resolution / playlist export
```

## Language behavior

Language priority remains:

1. Language explicitly written in the mood request — hard constraint.
2. Per-session language selection — hard constraint.
3. Saved language interests — soft preference with at least half the playlist allocated across those languages when matching candidates exist.
4. No language preference — the full catalogue is eligible.

Examples:

- `I want to listen to some sad Tamil songs` → Tamil-only playlist.
- `Give me energetic Hindi songs for the gym` → Hindi-only, high-energy playlist.
- Saved Tamil preference + `I feel happy and want something upbeat` → Tamil is strongly represented while cross-language discovery remains possible.

## Emotion model

v0.4 retains the real transformer runtime introduced in v0.3.

Runtime order:

1. Local `ml/artifacts/go_emotion_model_final/` if present.
2. Hugging Face `SamLowe/roberta-base-go_emotions` by default.
3. Explicit rules fallback only if transformer loading fails and fallback is enabled.

The original notebook baseline is preserved in `ml/artifacts/notebook_baseline_manifest.json`:

- DistilBERT GoEmotions
- 168,980 train rows / 42,245 test rows
- Micro F1: 0.3650
- Precision: 0.6143
- Recall: 0.2597
- Subset accuracy: 0.2410

These are historical notebook results, not newly recomputed v0.4 metrics.

## Catalogue provenance

The project separates **feature provenance** from product behavior:

- `kaggle_audio_features` — track audio features imported from the public dataset used by the original notebook.
- `curated_proxy` — development fallback coordinates for bundled regional tracks that cannot be matched to the dataset.

Spotify Web API data is used only after ranking for account authorization, exact links and playlist export. Spotify content is not used to train the emotion model.

## Repository structure

```text
mood-playlist-app-v0.4/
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
│   │   └── catalog_seed.csv
│   ├── scripts/
│   │   ├── build_catalog.py
│   │   └── evaluate_recommender.py
│   ├── requirements.txt
│   ├── requirements-ml.txt
│   ├── requirements-catalog.txt
│   └── tests/
├── frontend/
├── ml/
├── notebooks/
├── docs/
├── scripts/
│   ├── setup-backend.ps1
│   ├── setup-ml.ps1
│   ├── setup-catalog.ps1
│   ├── setup-frontend.ps1
│   └── verify.ps1
└── docker-compose.yml
```

## Upgrade from your working v0.3 copy

Do **not** lose the working Spotify connection.

Copy these from the current v0.3 backend into v0.4:

```text
backend/.env
backend/mood_playlist.db
```

Keep the same `SECRET_KEY` when reusing the database because Spotify OAuth tokens are encrypted with that key.

If you are reusing an existing backend virtual environment, update its base dependencies:

```powershell
cd backend
venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..
```

If starting fresh, stay in the **project root** and run:

```powershell
.\scripts\setup-backend.ps1
.\scripts\setup-ml.ps1
```

The setup scripts now return you to the project root when they finish, so the next project-level script can be run directly.

## Build the large catalogue

From the **project root**:

```powershell
.\scripts\setup-catalog.ps1
```

The script installs the one-time `kagglehub` dependency and, by default, downloads the multilingual `spotify_tracks.csv` catalogue with explicit English/Tamil/Telugu/Hindi labels and audio features. It then merges the regional overlay and writes:

```text
backend/data/catalog_full.csv
```

and imports it into the configured database.

To use the original notebook dataset instead, run `./scripts/setup-catalog.ps1 -Source notebook`. KaggleHub supports downloading public datasets without authentication in normal public cases; if automatic download is unavailable, download a compatible CSV manually and run:

```powershell
.\scripts\setup-catalog.ps1 -DatasetPath "C:\path\to\dataset.csv"
```

After setup, restart FastAPI and open **Settings → Recommendation catalogue**. `Catalogue mode` should show **Full dataset**.

## Run locally

Backend:

```powershell
cd backend
venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

## Spotify

Only Spotify **Developer App** credentials belong in `backend/.env`:

```env
SPOTIFY_CLIENT_ID=...
SPOTIFY_CLIENT_SECRET=...
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8000/api/v1/spotify/callback
```

The application never asks for the user's Spotify password. User sign-in and consent happen on Spotify via OAuth.

## Recommendation explanation

Each track exposes a breakdown such as:

```text
Target mood          91%
Source continuity    78%
Context              88%
Taste                 74%
Language             100%
Discovery             63%
Diversity             71%
```

The ranking explanation also reports whether the song used dataset-derived features or the curated development fallback.

## Feedback personalization

Feedback is no longer merely stored. v0.4 builds a lightweight taste profile from previous interactions:

- Positive: like, save, open
- Negative: dislike, skip, replace

The profile learns a positive/negative centroid across valence, energy, danceability, acousticness, instrumentalness and speechiness, plus genre/language affinities. Its influence increases gradually as the number of interactions grows.

## Recommender evaluation

Run:

```powershell
cd backend
venv\Scripts\Activate.ps1
python scripts\evaluate_recommender.py
```

This reports deterministic **sanity metrics** such as:

- hard-language constraint precision
- unique-artist ratio
- unique genres
- maximum tracks per artist
- mean target-mood similarity

It intentionally does not claim Precision@K, Recall@K or NDCG@K until enough real held-out relevance/feedback data exists.

## Tests

```powershell
cd backend
venv\Scripts\Activate.ps1
python -m pytest -q
```

v0.4 adds tests for catalogue bootstrap, regional coverage, strict-language behavior, diversity reranking, feedback-aware taste scoring and direct Spotify-ID resolution.

Full project verification:

```powershell
.\scripts\verify.ps1
```

## Current engineering boundary

v0.4 is now a genuine database-backed retrieval/ranking system, but not yet a collaborative recommender. Personalization is content/feedback based. The next major steps are:

- PostgreSQL + Alembic migrations
- richer feedback evaluation and held-out ranking metrics
- collaborative signals once enough multi-user interactions exist
- production deployment and monitoring
