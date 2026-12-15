# AI-Powered Mood-Based Music Recommendation Platform

An end-to-end machine learning and hybrid recommender platform that translates natural-language emotional descriptions into continuous valence/arousal mood targets, applies intentional mood transitions and listening contexts, retrieves and ranks tracks across a **55,132-track multilingual catalogue** (English, Tamil, Telugu, Hindi), adapts gradually via first-party feedback personalization, explains every recommendation transparently, and exports playlists to Spotify via OAuth.

---

## Key Features

- **Transformer Multi-Label Emotion Detection:** Uses Hugging Face **`SamLowe/roberta-base-go_emotions`** (or a locally exported fine-tuned checkpoint) to predict 28 GoEmotions probabilities, with a transparent, user-visible deterministic rules fallback if transformer inference is unavailable.
- **Continuous Valence–Arousal & Mood Transitions:** Maps 28 emotion probabilities onto continuous `(valence, arousal)` coordinates and transitions smoothly toward **Match my mood**, **Calm me down**, **Cheer me up**, **Energize me**, **Help me focus**, or **Surprise me**.
- **Multilingual Hard & Soft Language Controls:** Supports **English, Tamil, Telugu, and Hindi** with strict precedence: *explicit prompt language (hard) > session selector (hard) > saved language preferences (soft ≥50% quota) > full catalogue*.
- **Context-Aware Hybrid Ranking + MMR Diversity:** NumPy-vectorized ranker (`hybrid-mood-ranker-v7-vectorized`) combining target mood (`38%`), learned + saved taste (`18%`), context compatibility (`14%`), language (`8%`), Familiar ↔ Discover (`7%`), source mood continuity (`6%`), repeat freshness (`6%`), and quality (`3%`), followed by incremental Maximal Marginal Relevance diversity reranking.
- **Persistent Recency-Weighted Personalization (`/taste`):** Persists per-user positive/negative 6D audio centroids, context-specific taste centroids (separating e.g. Gym vs. Studying preferences), `tanh`-bounded artist/genre/language/context affinities (45-day half-life), and repeat-exposure suppression (14-day half-life).
- **Signal-Grounded Explanations ("Why this song?"):** Explains every recommended track directly from its real ranking breakdown and feature provenance (`dataset-derived audio features` vs. `curated development mood features`).
- **Spotify OAuth Integration:** Authorization Code flow with signed JWT state, Fernet-encrypted token storage, exact track resolution, and private playlist export (recording idempotent `save` signals). Never asks for Spotify passwords.
- **Privacy, Security & Observability:** Argon2 password hashing, JWT auth, rate limiting, structured JSON logging that redacts raw mood text and secrets, latency telemetry (`/health`, `/health/metrics`), plus one-click **Export my data (JSON)**, **Clear mood history**, and **Delete account** controls.

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 16 / React 19 / TypeScript"] -->|JWT + HTTPS| API["FastAPI Backend"]
    API --> NLP["GoEmotions Transformer<br/>(RoBERTa / Local)"]
    NLP --> VA["Valence / Arousal<br/>Transition + Context"]
    VA --> SQL["SQL Bounding-Box Retrieval<br/>(55,132 Tracks, Indexed)"]
    SQL --> RANK["NumPy Hybrid Ranker<br/>+ Incremental MMR"]
    TASTE["Persistent Taste Profile<br/>& 14d Exposure Decay"] --> RANK
    RANK --> DB[("PostgreSQL 17 / SQLite<br/>(Alembic Migrations)")]
    RANK --> SP["Spotify OAuth<br/>Resolution & Export"]
```

Detailed diagrams and subsystem docs:
- [Architecture](docs/architecture.md) · [Database & Migrations](docs/database.md) · [API Reference](docs/api.md)
- [ML & Emotion Modelling](docs/ml.md) · [Recommender & Personalization](docs/recommender.md) · [Evaluation & Benchmarks](docs/evaluation.md)
- [Privacy & Security](docs/privacy-security.md) · [Deployment Guide](docs/deployment.md) · [Git Workflow](docs/git-workflow.md)
- [Final-Year Project Technical Report](docs/project-report.md) · [Current-State Audit](docs/current-state.md)

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Motion, Lucide Icons |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, NumPy, Argon2, PyJWT, Cryptography (Fernet) |
| **Machine Learning** | PyTorch, Hugging Face Transformers (`SamLowe/roberta-base-go_emotions`), scikit-learn |
| **Databases** | PostgreSQL 17 (production/Docker), SQLite (zero-setup local dev) |
| **External APIs** | Spotify Web API (OAuth 2.0 Authorization Code flow) |
| **DevOps & CI** | Docker, Docker Compose, GitHub Actions CI (with PostgreSQL migration checks), Render/Vercel blueprints |

---

## Local Setup (Windows PowerShell / Cross-Platform)

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/baranik-16/mood-playlist-recommender.git
cd mood-playlist-recommender
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```

Edit `backend/.env` to set a strong `SECRET_KEY` (and optional `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI=http://127.0.0.1:8000/api/v1/spotify/callback`).

### 2. Backend, Migrations, ML & Full Catalogue Setup

```powershell
.\scripts\setup-backend.ps1
.\scripts\setup-ml.ps1
.\scripts\prefetch-emotion-model.ps1

# Apply Alembic database migrations
cd backend
.\venv\Scripts\python.exe scripts\migrate.py
cd ..

# Optional (recommended): build & import the 55,132-track multilingual catalogue
.\scripts\setup-catalog.ps1
```

*(Without `setup-catalog.ps1`, the backend automatically seeds the bundled 134-track multilingual catalogue so the app runs immediately.)*

### 3. Frontend Setup & Launch

```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend (http://localhost:3000)
cd frontend
npm install
npm run dev
```

### 4. Docker Compose (PostgreSQL + Backend + Frontend)

```powershell
docker compose up --build
```

---

## Verification, Testing & Evaluation

Run the complete 9-step fail-fast verification suite from the repository root:

```powershell
.\scripts\verify.ps1
```

Checks executed:
1. Python syntax compilation (`backend` + `ml`)
2. Alembic database migrations (`scripts/migrate.py`)
3. Full backend pytest suite (44 tests covering auth, authorization, E2E flow, privacy export/delete, Spotify mocking, migrations, personalization edge cases, IR metrics, and latency budgets)
4. Offline recommender constraint, diversity, coverage, and latency evaluation (`scripts/evaluate_offline_recommender.py`)
5. Synthetic personalization engineering sanity evaluation (`scripts/evaluate_personalization.py`)
6. PyTorch + Transformers dependency verification
7. Frontend ESLint (`npm run lint`)
8. Frontend TypeScript check (`npx tsc --noEmit`)
9. Frontend production build (`npm run build`)

### Verified Engineering Metrics (55,132-Track Catalogue)

- **Language constraint precision:** `1.0000` across Tamil, Hindi, Telugu, and English scenarios
- **Artist diversity:** `100%` unique artists (`12/12`, max 1 track per artist) across all 6 benchmark scenarios
- **Context separation:** Gym mean energy `0.8813` vs. Studying mean energy `0.2405`
- **Retrieval + Ranking Latency:** Retrieval p50 `27.65 ms` (p95 `62.86 ms`), vectorized NumPy ranking + MMR p50 `11.04 ms` (p95 `12.05 ms`) — an **11.5× ranking speedup** over the v0.5 Python baseline
- **Offline User Relevance (`Precision@K`, `Recall@K`, `NDCG@K`, `MAP@K`, `MRR@K`):** Implemented with leakage-free chronological train/test splits; explicitly reports `insufficient_data` until ≥30 real first-party user feedback events exist rather than fabricating scores.

### ML Integrity Note

- Currently deployed emotion model: **`SamLowe/roberta-base-go_emotions`** (`active_backend: "transformer-hub"`, uniform `0.5` thresholds in `ml/artifacts/emotion_thresholds.json`; leakage-free validation tuning script provided in `ml/scripts/tune_thresholds.py`).
- Historical Colab DistilBERT GoEmotions run (`micro F1: 0.3650`, `precision: 0.6143`, `recall: 0.2597`) is tracked separately in `ml/artifacts/notebook_baseline_manifest.json` and never conflated with the deployed RoBERTa model.
- Early notebook 99–100% audio-mood classifier scores were caused by target leakage (`valence`/`energy` used to derive labels and reused as features) and are explicitly excluded; corrected non-leaky baselines scored ~68–69% accuracy (GMM silhouette `0.0596`), motivating continuous valence/arousal modelling.

---

## Limitations & Future Work

- Real multi-user feedback collection to unlock held-out chronological `NDCG@K` / `Precision@K` evaluation and offline weight optimization.
- Executing `ml/scripts/tune_thresholds.py` against the official GoEmotions validation split to replace uniform `0.5` thresholds with empirically tuned per-label thresholds.
- Expanding multilingual emotion inference beyond English mood text using fine-tuned multilingual transformers (e.g., XLM-RoBERTa).
- Scaling retrieval beyond 500k+ tracks using PostgreSQL `pgvector` or FAISS approximate nearest-neighbor indexing.
