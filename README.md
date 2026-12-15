<div align="center">

# 🎵 Mood Playlist — AI-Powered Mood-to-Music Recommendation Platform

**Emotion-aware, multilingual, explainable music recommendations powered by GoEmotions Transformers, continuous Valence–Arousal transitions, NumPy-vectorized hybrid ranking, first-party personalization, and Spotify OAuth.**

[![Release](https://img.shields.io/badge/release-v1.0.0-6c5ce7?style=flat-square)](https://github.com/baranik-16/mood-playlist-recommender/releases/tag/v1.0.0)
[![CI](https://img.shields.io/github/actions/workflow/status/baranik-16/mood-playlist-recommender/ci.yml?branch=main&label=CI&style=flat-square)](https://github.com/baranik-16/mood-playlist-recommender/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-Transformers-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)](https://huggingface.co/SamLowe/roberta-base-go_emotions)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17_%2B_Alembic-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)

<br />

<img src="docs/screenshots/01-landing.png" alt="Mood Playlist Landing Page" width="92%" />

</div>

---

## Table of Contents

- [Overview](#overview)
- [Product Walkthrough & Screenshots](#product-walkthrough--screenshots)
- [System Architecture](#system-architecture)
- [ML & Recommender Methodology](#ml--recommender-methodology)
- [Verified Benchmarks & Performance](#verified-benchmarks--performance)
- [Technology Stack](#technology-stack)
- [Quickstart (Local Setup)](#quickstart-local-setup)
- [Docker Compose (PostgreSQL + Backend + Frontend)](#docker-compose-postgresql--backend--frontend)
- [Verification, Testing & CI](#verification-testing--ci)
- [API Overview](#api-overview)
- [Repository Structure](#repository-structure)
- [Documentation Index](#documentation-index)
- [Limitations & Future Work](#limitations--future-work)

---

## Overview

Most music streaming platforms recommend songs based solely on past listening history or coarse genre tags. **Mood Playlist** takes a fundamentally different, ML-first approach:

1. **Understands Free-Text Emotions:** Runs **28-label GoEmotions RoBERTa** (`SamLowe/roberta-base-go_emotions`) on natural-language mood input instead of collapsing feelings into 4 rigid buckets.
2. **Models Intentional Mood Transitions:** Projects multi-label emotion probabilities into **continuous 2D Valence–Arousal space** and smoothly shifts toward a user's chosen goal (*Match my mood*, *Calm me down*, *Cheer me up*, *Energize me*, *Help me focus*, *Surprise me*) and listening context (*Studying*, *Gym*, *Driving*, *Relaxing*, *Sleeping*, etc.).
3. **Respects Multilingual Intent:** Retrieves from a **55,132-track multilingual catalogue** covering **English, Tamil, Telugu, and Hindi** with strict precedence: *explicit prompt language (hard) > session selector (hard) > saved language preferences (soft ≥50% quota) > full catalogue*.
4. **Personalizes Transparently & Safely:** Learns recency-weighted positive/negative 6D audio centroids, context-specific tastes (e.g. Gym vs. Studying), and `tanh`-bounded affinities from first-party feedback while suppressing recently over-exposed tracks.
5. **Explains Every Track ("Why this song?"):** Every recommendation card surfaces its real 8-signal score breakdown and feature provenance (`dataset-derived audio features` vs. `curated seed`), with optional one-click **Spotify OAuth** playlist export.

---

## Product Walkthrough & Screenshots

### 1. Natural-Language Mood & Transition Builder (`/mood`)
Users describe how they feel in plain language, pick how the playlist should shift their mood, choose a listening context, set optional language filters, and dial the **Familiar ↔ Discover** slider. Writing a language directly in the prompt (e.g. *"looking for soothing Tamil songs"*) automatically acts as a hard language filter.

<img src="docs/screenshots/03-mood-builder.png" alt="Mood Session Builder" width="90%" />

---

### 2. Live Transformer Inference & 2D Mood Transition Map (`/recommendations`)
Every playlist transparently displays the active emotion backend (`transformer-hub · SamLowe/roberta-base-go_emotions`), catalogue & candidate pool size (`55,132 catalog tracks · 900 candidates`), live personalization strength, language constraint status, and a 2D Valence–Arousal transition trajectory from current mood to target mood.

<img src="docs/screenshots/04-recommendations-top.png" alt="Recommendations Overview and Mood Transition Map" width="90%" />

---

### 3. Signal-Grounded Explanations — *"Why This Song?"* (`/recommendations`)
Expanding **Why this song?** reveals the exact 8 ranking signals behind each track (*Target Mood*, *Source Continuity*, *Context Match*, *Taste Match*, *Language Match*, *Discovery*, *Repeat Freshness*, *Diversity*), its dataset feature provenance, and one-click feedback actions (*Like*, *Not for me*, *Skip*, *Play on Spotify*).

<img src="docs/screenshots/05-why-this-song.png" alt="Explainable Track Card and Score Breakdown" width="90%" />

---

### 4. Persistent Feedback-Driven Taste Profile (`/taste`)
First-party actions (`like`, `save`, `open`, `skip`, `dislike`, `replace`) immediately update a persisted `user_taste_profiles` record with 45-day recency decay, showing profile strength, positive vs. negative 6D audio centroids, bounded genre/language/artist/context affinities, context-specific learning, and honest behavioral evaluation readiness.

<img src="docs/screenshots/06-taste-profile.png" alt="Persistent Taste Profile Page" width="90%" />

---

### 5. Overview Dashboard & Emotional Mood Journey (`/dashboard`, `/history`)
Track listening sessions, average emotional valence, and a private chronological timeline of past mood inputs, detected emotions, and generated playlists.

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/02-dashboard.png" alt="Overview Dashboard" />
      <p align="center"><sub><b>Overview Dashboard</b> — Session summary & emotional trend</sub></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/07-mood-journey.png" alt="Mood Journey History" />
      <p align="center"><sub><b>Mood Journey</b> — Private timeline of mood sessions & playlists</sub></p>
    </td>
  </tr>
</table>

---

### 6. Settings, System Diagnostics & OpenAPI Documentation (`/settings`, `/docs`)
Configure default languages and discovery level, connect/disconnect Spotify via OAuth 2.0, inspect live Emotion Model and Catalogue diagnostics, exercise GDPR-aligned **Export my data (JSON)** / **Clear history** / **Delete account** controls, or explore the full interactive FastAPI OpenAPI 3.1 spec.

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/08-settings.png" alt="Settings and Privacy Controls" />
      <p align="center"><sub><b>Settings</b> — Language preferences, Spotify OAuth, model/catalogue status & privacy</sub></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/09-api-docs.png" alt="FastAPI OpenAPI Swagger UI" />
      <p align="center"><sub><b>FastAPI Swagger UI</b> — 25 typed REST endpoints (OpenAPI 3.1)</sub></p>
    </td>
  </tr>
</table>

---

## System Architecture

```mermaid
flowchart LR
    UI["Next.js 16 / React 19<br/>TypeScript + Tailwind CSS"] -->|"Bearer JWT + HTTPS"| API["FastAPI Backend (v1.0.0)<br/>Rate Limit + JSON Telemetry"]

    API --> NLP["GoEmotions Transformer<br/>SamLowe/roberta-base-go_emotions<br/>(Cache-First + Explicit Rules Fallback)"]
    NLP --> VA["Continuous 2D Valence/Arousal<br/>Transition & Context Engine"]
    VA --> SQL["SQL Bounding-Box Retrieval<br/>Composite Indexes · 55,132 Tracks"]
    SQL --> RANK["NumPy Hybrid Ranker<br/>+ Incremental MMR Diversity"]
    TASTE["Persistent Taste Profile (45d Decay)<br/>& Exposure Tracker (14d Decay)"] --> RANK
    RANK --> DB[("PostgreSQL 17 / SQLite<br/>SQLAlchemy 2.0 + Alembic")]
    RANK --> SP["Spotify OAuth 2.0<br/>Fernet Tokens · Track Resolution · Export"]
```

---

## ML & Recommender Methodology

### Emotion Inference & Thresholding
- **Active Runtime Order (`EMOTION_MODEL_BACKEND=auto`):**
  1. `transformer-local` — locally exported checkpoint (`ml/artifacts/go_emotion_model_final/`) when present.
  2. `transformer-hub` — Hugging Face **`SamLowe/roberta-base-go_emotions`** (local cache checked first for fast offline/container startup).
  3. `rules` — deterministic lexicon fallback **only** if transformer loading fails and fallback is enabled; explicitly surfaced in `/api/v1/models/emotion/status` and UI banners.
- **Thresholds:** Currently uniform `0.5` ([`ml/artifacts/emotion_thresholds.json`](ml/artifacts/emotion_thresholds.json))—honestly documented as untuned until `ml/scripts/tune_thresholds.py` is run on a held-out validation split (3-way `train/val/test` split prevents test-set leakage).
- **Scientific Integrity & Leakage Correction:** Historical Colab experiments ([`notebook_baseline_manifest.json`](ml/artifacts/notebook_baseline_manifest.json)) achieved `0.3650` micro-F1 with DistilBERT on GoEmotions and are never conflated with the deployed RoBERTa model. Early 99–100% notebook audio-mood scores were identified as **target leakage** (`valence`/`energy` used both to construct labels and as features) and explicitly rejected; corrected non-leaky baselines scored ~68–69% accuracy (GMM silhouette `0.0596`), motivating continuous Valence–Arousal retrieval.

### Hybrid Ranking Formula (`hybrid-mood-ranker-v7-vectorized`)

Centralized in [`backend/app/services/ranking_config.py`](backend/app/services/ranking_config.py) and vectorized with NumPy:

| Signal | Weight | Role |
| --- | ---: | --- |
| **Target Mood Match** | **38%** | Continuous Euclidean proximity in `(valence, energy)` space to target mood |
| **Learned + Saved Taste** | **18%** | Blended explicit preferences + 6D positive/negative centroids, context-specific centroids, and `tanh`-bounded affinities |
| **Context Compatibility** | **14%** | Explicit context tag match or configurable audio-feature rule (e.g., low speechiness/energy for Studying; high energy/danceability for Gym) |
| **Language Alignment** | **8%** | Hard filter for prompt/session requests; soft boost + ≥50% slot quota for saved languages |
| **Familiar ↔ Discover** | **7%** | Interpolates familiarity vs. novelty via user exploration slider $\epsilon \in [0, 1]$ |
| **Source Mood Continuity** | **6%** | Keeps mood transitions smooth rather than musically abrupt |
| **Repeat Freshness** | **6%** | Penalizes recently shown tracks (78%) and artists (22%) with 14-day exponential decay, scaled by $\epsilon$ |
| **Popularity / Quality** | **3%** | Light quality prior from normalized track popularity |

Followed by **incremental Maximal Marginal Relevance (MMR)** diversity reranking ($O(K \cdot N)$ in NumPy) capping artist repetition while maintaining relevance.

---

## Verified Benchmarks & Performance

Measured reproducibly via `python backend/scripts/evaluate_offline_recommender.py` on the **55,132-track multilingual catalogue**:

### Engineering Constraints, Diversity & Latency (`K = 12`)

| Scenario | Context | Strict Language | Candidate Pool | Lang Precision | Unique Artists | Target Mood Sim | Mean Energy | Retrieval | Ranking + MMR |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `calm_tamil` | relaxing | tamil | 900 | **1.0000** | **12 / 12** | 0.9781 | 0.2628 | 30.05 ms | 11.58 ms |
| `sad_hindi` | relaxing | hindi | 900 | **1.0000** | **12 / 12** | 0.9765 | 0.2811 | 15.55 ms | 12.45 ms |
| `energetic_telugu` | gym | telugu | 196 | **1.0000** | **12 / 12** | 0.9704 | 0.8896 | 3.97 ms | 3.82 ms |
| `upbeat_english` | driving | english | 900 | **1.0000** | **12 / 12** | 0.9807 | 0.7385 | 42.43 ms | 11.58 ms |
| `study_focus_any` | studying | — | 900 | 1.0000 | **12 / 12** | 0.9739 | **0.2405** | 30.23 ms | 11.52 ms |
| `gym_boost_any` | gym | — | 900 | 1.0000 | **12 / 12** | 0.9848 | **0.8813** | 61.15 ms | 11.81 ms |

### Optimization Impact (Before vs. After Vectorization & Composite Indexing)

| Workload | Baseline (v0.5) | Optimized (v1.0) | Improvement |
| --- | ---: | ---: | ---: |
| 900-candidate ranking + MMR | 137.2 ms | **11.6 ms** (p50) | **11.5× faster** |
| Strict-language full request (retrieve + rank + status) | 183.9 ms | **42.0 ms** | **4.4× faster** |
| Catalogue status query | 22.7 ms | **0.01 ms** (cached) | **~2,270× faster** |
| Backend test suite (`pytest`) | 54.25 s (26 tests) | **10.41 s (44 tests)** | **5.2× faster** |

> **Scientific Honesty on Offline Relevance Metrics:** Deterministic constraint/diversity benchmarks are strictly separated from real user relevance. Our chronological held-out evaluator implements exact `Precision@K`, `Recall@K`, `NDCG@K`, `MAP@K`, `HitRate@K`, and `MRR@K` (verified by unit tests), and explicitly returns `status: "insufficient_data"` rather than fabricating scores until ≥30 real first-party user interactions exist.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Motion, Lucide Icons |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, NumPy, Argon2, PyJWT, Cryptography (Fernet) |
| **Machine Learning** | PyTorch, Hugging Face Transformers (`SamLowe/roberta-base-go_emotions`), scikit-learn |
| **Database** | PostgreSQL 17 (Production / Docker / CI), SQLite (Zero-setup local dev) |
| **External API** | Spotify Web API (OAuth 2.0 Authorization Code flow) |
| **DevOps & Quality** | Docker, Docker Compose, GitHub Actions CI, Render Blueprint (`render.yaml`), pytest, ESLint |

---

## Quickstart (Local Setup)

### Prerequisites
- Python `3.12+`, Node.js `22+`, Git

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/baranik-16/mood-playlist-recommender.git
cd mood-playlist-recommender

Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```

Update `backend/.env` with a strong `SECRET_KEY` (≥32 characters). For Spotify playlist export, optionally add your Spotify Developer App `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` with callback `http://127.0.0.1:8000/api/v1/spotify/callback`.

### 2. Install Backend, ML Runtime, Migrations & Catalogue

```powershell
.\scripts\setup-backend.ps1
.\scripts\setup-ml.ps1
.\scripts\prefetch-emotion-model.ps1

# Run Alembic database migrations
backend\venv\Scripts\python.exe backend\scripts\migrate.py

# Optional (recommended): build & import the 55,132-track multilingual catalogue
.\scripts\setup-catalog.ps1
```

*(If you skip `setup-catalog.ps1`, the backend automatically seeds the bundled 134-track multilingual catalogue so the platform works immediately.)*

### 3. Run Backend & Frontend

**Terminal 1 — Backend (`http://127.0.0.1:8000`):**
```powershell
cd backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (`http://localhost:3000`):**
```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`** in your browser (or **`http://127.0.0.1:8000/docs`** for Swagger API docs).

---

## Docker Compose (PostgreSQL + Backend + Frontend)

```powershell
docker compose up --build
```

- **PostgreSQL 17** on port `5432` (persisted volume `moodplaylist_pg`)
- **FastAPI Backend** on port `8000` (runs `python scripts/migrate.py` on boot; caches RoBERTa weights in persistent `moodplaylist_hf_cache` volume)
- **Next.js Frontend** on port `3000`

For cloud production deployment (Render + Managed PostgreSQL + Vercel), see [`docs/deployment.md`](docs/deployment.md) and [`render.yaml`](render.yaml).

---

## Verification, Testing & CI

Run the full 9-step fail-fast verification pipeline from the repository root:

```powershell
.\scripts\verify.ps1
```

| # | Check | Status |
| --: | --- | --- |
| 1 | Python syntax compilation (`backend` + `ml`) | Verified |
| 2 | Alembic database migration check (`scripts/migrate.py`) | Verified |
| 3 | Backend `pytest` suite (**44 tests**: auth, authorization, E2E, privacy, Spotify mocking, migrations, 10 personalization scenarios, IR metrics, latency budget) | **44 passed** |
| 4 | Offline recommender constraint, diversity & latency evaluation | Verified |
| 5 | Personalization engineering sanity evaluation | Verified |
| 6 | PyTorch & Transformers runtime dependency check | Verified |
| 7 | Frontend ESLint (`npm run lint`) | Verified |
| 8 | Frontend TypeScript check (`npx tsc --noEmit`) | Verified |
| 9 | Frontend production build (`npm run build`) | Verified |

GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) automatically runs these checks on every push and pull request—including live **PostgreSQL 17** `alembic upgrade head → downgrade base → upgrade head` verification.

---

## API Overview

| Group | Key Endpoints |
| --- | --- |
| **Health & Telemetry** | `GET /health` · `GET /health/metrics` |
| **Auth** | `POST /api/v1/auth/signup` · `POST /api/v1/auth/login` |
| **User & Privacy** | `GET /api/v1/users/me` · `PATCH /api/v1/users/me/preferences` · `GET /api/v1/users/me/export` · `DELETE /api/v1/users/me/history` · `DELETE /api/v1/users/me` |
| **Models & Catalogue** | `GET /api/v1/models/emotion/status` · `GET /api/v1/catalog/status` · `POST /api/v1/moods/analyze` |
| **Recommender & Feedback** | `POST /api/v1/recommendations/generate` · `POST /api/v1/feedback` |
| **Personalization** | `GET /api/v1/personalization/profile` · `POST /api/v1/personalization/profile/rebuild` · `GET /api/v1/personalization/evaluation` |
| **Journey & History** | `GET /api/v1/journey` · `GET /api/v1/history` |
| **Spotify OAuth** | `GET /api/v1/spotify/status` · `GET /api/v1/spotify/connect` · `GET /api/v1/spotify/callback` · `DELETE /api/v1/spotify/connection` · `POST /api/v1/spotify/recommendations/{id}/resolve` · `POST /api/v1/spotify/playlists/export` |

---

## Repository Structure

```text
mood-playlist-recommender/
├── .github/workflows/ci.yml          # GitHub Actions CI (PostgreSQL migrations, pytest, Next.js build)
├── backend/
│   ├── alembic/                      # Database migration scripts (0001_initial, 0002_indexes_constraints)
│   ├── app/
│   │   ├── api/routes/               # FastAPI routers (auth, users, moods, recommendations, feedback, spotify, health)
│   │   ├── core/                     # Config, Argon2/JWT/Fernet security, JSON observability, rate limiting
│   │   ├── db/                       # SQLAlchemy engine & session management
│   │   ├── ml/                       # GoEmotions transformer adapter & valence/arousal priors
│   │   ├── models/                   # ORM entities with composite indexes & cascades
│   │   ├── schemas/                  # Pydantic v2 request/response schemas
│   │   └── services/                 # Catalog, mood engine, ranking config, vectorized ranker, personalization, offline eval
│   ├── data/catalog_seed.csv         # Bundled multilingual development seed (full 55k CSV excluded from Git)
│   ├── scripts/                      # build_catalog.py, migrate.py, evaluate_offline_recommender.py, evaluate_personalization.py
│   ├── tests/                        # 44 automated tests (E2E, auth, privacy, migrations, personalization, IR metrics)
│   └── Dockerfile                    # Hardened non-root container running migrations + Uvicorn
├── frontend/
│   ├── src/app/                      # Landing, Login, Signup, Dashboard, Mood, Recommendations, History, Taste, Settings
│   ├── src/components/               # AppShell, MoodTransitionPanel, MoodMap, TrackCard, JourneyChart
│   ├── src/lib/                      # Typed API client & TypeScript models
│   └── Dockerfile                    # Multi-stage standalone Next.js production container
├── ml/
│   ├── artifacts/                    # Threshold & historical notebook manifests (large weights excluded from Git)
│   ├── scripts/                      # train_distilbert.py, tune_thresholds.py, evaluate_model.py
│   └── src/mood_ml/                  # Leakage-free 3-way splits, HF GoEmotions loader, multi-label metrics
├── docs/                             # Architecture, DB, API, ML, Recommender, Eval, Security, Deployment, Project Report & Screenshots
├── notebooks/                        # Original exploratory research notebook (PROJCPBCSE209L.ipynb)
├── scripts/                          # PowerShell setup, prefetch, catalogue & 9-step verify scripts
├── docker-compose.yml                # Full-stack local PostgreSQL + Backend + Frontend orchestration
└── render.yaml                       # Cloud deployment blueprint
```

---

## Documentation Index

| Document | Contents |
| --- | --- |
| [`docs/architecture.md`](docs/architecture.md) | System & sequence Mermaid diagrams, request lifecycle, design decisions |
| [`docs/database.md`](docs/database.md) | ER diagram, composite indexes, Alembic workflows, dev-to-prod upgrades |
| [`docs/api.md`](docs/api.md) | Complete REST API reference, headers, rate limits & privacy endpoints |
| [`docs/ml.md`](docs/ml.md) | GoEmotions runtime, Valence–Arousal math, thresholding & leakage correction |
| [`docs/recommender.md`](docs/recommender.md) | 2-stage retrieval, hybrid scoring weights, incremental MMR & personalization |
| [`docs/evaluation.md`](docs/evaluation.md) | Verified 55k-track benchmarks, speedup comparisons & offline IR protocol |
| [`docs/privacy-security.md`](docs/privacy-security.md) | Auth, Spotify OAuth Fernet encryption, redacting logs & GDPR user controls |
| [`docs/deployment.md`](docs/deployment.md) | Docker Compose, Hugging Face weight caching, Render & Vercel production guide |
| [`docs/project-report.md`](docs/project-report.md) | Final-year university technical report & interview/viva walkthrough |
| [`docs/git-workflow.md`](docs/git-workflow.md) | Branching, Conventional Commits & release tagging |

---

## Limitations & Future Work

- **Longitudinal User Feedback:** Collect ≥30 real multi-session interactions to unlock live chronological `NDCG@K` / `Precision@K` evaluation and empirical weight tuning.
- **Validation-Split Threshold Tuning:** Run `ml/scripts/tune_thresholds.py --hf-dataset` against the official GoEmotions validation split to replace uniform `0.5` thresholds with per-label optimized thresholds.
- **Multilingual Emotion Text Input:** Extend emotion inference beyond English free-text via fine-tuned multilingual transformers (e.g., XLM-RoBERTa).
- **Large-Scale Vector Retrieval:** Migrate Stage 1 retrieval to PostgreSQL `pgvector` or FAISS when scaling past 500k+ tracks.
