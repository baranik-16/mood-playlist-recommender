# Current-State Technical Audit (Baseline Before v1.0 Completion)

**Audit Date:** 2026-12-15  
**Audited Commit:** `40481e3` (`main`, ahead of `origin/main` by 1 commit; `v0.4.0` tag at `6338f90`)  
**Application Version:** `0.5.0`

---

## 1. Baseline Health Summary

| Subsystem | Audited Status | Notes |
| --- | --- | --- |
| **Git State** | Clean working tree, branch drift | Local `main` is at `40481e3` (`feat: add feedback-driven personalized ranking`), while `origin/main` is still at `6338f90` (`v0.4.0`). No tracked secrets or binaries found. |
| **Backend Tests** | **26 passed** (54.25s) | All unit/service tests pass. Slowness was caused by `test_mood_engine.py` triggering Hugging Face network retries in offline environments. |
| **Frontend Lint** | **Passed** | `npm run lint` (`eslint .`) passed with 0 errors. |
| **Frontend Prod Build** | **Failed offline** | `next build` failed when offline because `src/app/layout.tsx` imported `Geist` via `next/font/google`, requiring live network access to `fonts.googleapis.com` at build time. |
| **Emotion Model** | **Healthy (`transformer-hub`)** | `torch 2.14.0+cpu` and `transformers 4.57.6` installed. `SamLowe/roberta-base-go_emotions` is cached locally and runs real transformer inference (`loaded: true`, `using_fallback: false`). No local fine-tuned checkpoint (`go_emotion_model_final/`) exists. |
| **Thresholding** | **Uniform default (0.5)** | `ml/artifacts/emotion_thresholds.json` honestly declares uniform `0.5` thresholds. However, `ml/scripts/tune_thresholds.py` and `evaluate_model.py` both used the same 2-way `split_goemotions` test split (potential test-set leakage). |
| **Music Catalogue** | **55,132 tracks (`using_full_catalog: true`)** | Built in `backend/data/catalog_full.csv` (excluded from Git) and imported into `backend/mood_playlist.db`. Bundled seed (`catalog_seed.csv`, ~134 tracks) present in Git. |
| **Personalization (v0.5)** | **Implemented** | `user_taste_profiles` table, recency decay (45d), exposure decay (14d), context-specific centroids, `/taste` page, and `/api/v1/personalization/*` endpoints exist. Needs stronger edge-case test coverage and centralized ranking config. |
| **Database** | **SQLite only (dev)** | Uses `Base.metadata.create_all()` on startup; no Alembic migrations yet. **Bug found:** `DATABASE_URL=sqlite:///./mood_playlist.db` is relative to CWD, which already created two separate SQLite files (`./mood_playlist.db` and `backend/mood_playlist.db`). |
| **Performance (55k catalog)** | **~160–287 ms/request** | Baseline profiling on 55,132 tracks: strict retrieval 24 ms + Python ranking 137 ms; preferred-language retrieval 162 ms + Python ranking 125 ms. Composite SQL indexes and NumPy vectorization can cut this substantially. |
| **Security & Privacy** | **Partial** | Argon2 password hashing, JWT auth, Fernet-encrypted Spotify tokens, signed OAuth state, and ownership checks exist. Missing: account deletion, mood history deletion, personal data export, rate limiting, structured non-sensitive logging, production secret guard, multi-origin CORS. |
| **CI/CD & Deployment** | **Incomplete** | No `.github/workflows/` CI pipeline. `backend/Dockerfile` omitted `data/catalog_seed.csv` (would fail container startup) and migrations. No deployment manifests. |

---

## 2. Key Technical Debt Identified

1. **Relative path bugs:** `DATABASE_URL=sqlite:///./mood_playlist.db`, `EMOTION_MODEL_LOCAL_PATH`, and `EMOTION_THRESHOLDS_PATH` resolve relative to `Path.cwd()` instead of `backend/`.
2. **Offline/CI frontend build failure:** `next/font/google` blocks offline/sandboxed/Docker builds without internet access.
3. **Database productionization:** Missing Alembic migrations, composite indexes for retrieval/history/feedback, uniqueness constraints, and production startup safety.
4. **ML split leakage risk:** `ml/scripts/tune_thresholds.py` tunes on the same 20% split that `evaluate_model.py` evaluates on.
5. **Missing offline recommender evaluation framework:** No chronological train/test evaluation harness separating engineering constraints from held-out user-relevance metrics (Precision@K, Recall@K, NDCG@K, HitRate@K, MRR).
6. **Ranking latency & scattered weights:** Pure-Python per-track scoring/MMR loop (~130 ms for 900 candidates) and hardcoded weights inside `RecommendationEngine`.
7. **Privacy & observability gaps:** No data export / history clear / account delete endpoints, no structured latency logging, no rate limiting, no production `SECRET_KEY` check.
8. **Broken Docker backend image & missing CI:** `backend/Dockerfile` misses `data/catalog_seed.csv`; no GitHub Actions workflow.

---

## 3. Execution Order

1. **Phase A (Baseline & Repairs):** Fix relative SQLite/ML path resolution, make frontend build work offline/reproducibly, reconcile Git branch/tag workflow.
2. **Phase B (Database Productionization):** Add Alembic migrations, composite indexes, uniqueness constraints, PostgreSQL/SQLite support, and migration tests.
3. **Phases C & F (Personalization Hardening & Performance):** Centralize ranking configuration, vectorize ranking/MMR with NumPy, add all 10 personalization scenario tests + latency benchmarks.
4. **Phases D & E (Recommender & ML Evaluation):** Build leakage-free chronological offline recommender evaluation and 3-way train/val/test ML evaluation & threshold tuning.
5. **Phases G, L & M (Security, Privacy, Observability & UX):** Add structured privacy-safe logging, latency instrumentation, rate limiting, CORS/secret hardening, user export/clear/delete endpoints, and frontend privacy/error/empty-state UX improvements.
6. **Phases H, I, J & K (Testing, CI/CD, Docker & Deployment):** Expand API/auth/Spotify/E2E tests, add GitHub Actions CI, fix Dockerfiles & `docker-compose.yml`, add deployment manifests.
7. **Phases N, O & P (Documentation, Report & Release):** Finalize `README.md`, all `docs/*.md` with Mermaid diagrams, final-year project report, resume bullets, full verification, and Git release tags.
