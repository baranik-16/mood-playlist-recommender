# Deployment & Operations Guide

## 1. Local Docker Compose Stack (PostgreSQL + Backend + Frontend)

```powershell
# Optional: set Spotify credentials in your shell before running compose
docker compose up --build
```

Services started:
- **PostgreSQL 17:** `localhost:5432` (persisted in `moodplaylist_pg` volume)
- **FastAPI Backend:** `http://localhost:8000` (runs `python scripts/migrate.py` automatically on boot; caches Hugging Face model weights in persistent `moodplaylist_hf_cache` volume so restarts avoid re-downloading ~500 MB)
- **Next.js Frontend:** `http://localhost:3000`

### Transformer Model Strategy in Containers

`SamLowe/roberta-base-go_emotions` is ~500 MB. Rather than baking 500 MB–2 GB of weights into every Docker layer:
- The backend image installs CPU PyTorch + Transformers (`INSTALL_ML=true`) and mounts `/home/appuser/.cache/huggingface` as a persistent volume.
- On first startup (or via `scripts/prefetch-emotion-model.ps1`), weights are cached once; subsequent starts load directly from local cache in ~1–2 seconds.
- For ultra-fast cold starts in serverless environments, optionally pre-fetch weights during image build or attach a persistent disk at `HF_HOME`.

## 2. Cloud Production Deployment Blueprint

The repository includes `render.yaml` for deploying the **FastAPI Backend + Managed PostgreSQL** on Render, paired with **Vercel** for the Next.js frontend (or any container platform such as Railway, Fly.io, Cloud Run, or AWS ECS).

### Step A — Backend & PostgreSQL (Render Blueprint)

1. Connect `baranik-16/mood-playlist-recommender` in Render → **New Blueprint Instance** (uses `render.yaml`).
2. Render provisions:
   - `mood-playlist-db` (managed PostgreSQL)
   - `mood-playlist-api` (Docker web service using `backend/Dockerfile`, `healthCheckPath: /health`)
3. Set the non-synced environment variables in Render Dashboard:
   - `ENVIRONMENT=production`
   - `AUTO_CREATE_TABLES=false`
   - `SECRET_KEY` (auto-generated ≥32 bytes; keep stable once live)
   - `FRONTEND_URL=https://<your-frontend-domain>`
   - `CORS_ORIGINS=https://<your-frontend-domain>`
   - `SPOTIFY_CLIENT_ID=<your-spotify-client-id>`
   - `SPOTIFY_CLIENT_SECRET=<your-spotify-client-secret>`
   - `SPOTIFY_REDIRECT_URI=https://<your-backend-domain>/api/v1/spotify/callback`
4. Optional full catalogue import on the deployed PostgreSQL database:
   ```bash
   DATABASE_URL="postgresql+psycopg://..." python backend/scripts/build_catalog.py --download --source multilingual --import-db
   ```
   (Without this step, the backend automatically seeds the bundled 134-track multilingual catalogue so the app works immediately.)

### Step B — Frontend (Vercel)

1. Import `baranik-16/mood-playlist-recommender` in Vercel.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `NEXT_PUBLIC_API_URL=https://<your-backend-domain>/api/v1`
4. Deploy.

### Step C — Spotify Developer Dashboard

Add your production redirect URI in the Spotify Developer Dashboard:
`https://<your-backend-domain>/api/v1/spotify/callback`

## 3. Production Environment Variable Reference

| Variable | Required in Prod | Description |
| --- | --- | --- |
| `ENVIRONMENT` | Yes | Set to `production` (enables strict `SECRET_KEY` check & disables `create_all`). |
| `DATABASE_URL` | Yes | `postgresql+psycopg://user:pass@host:5432/dbname` |
| `AUTO_CREATE_TABLES` | Yes | Set to `false`; schema managed via Alembic. |
| `SECRET_KEY` | Yes | Random ≥32-byte secret for JWT signing and Fernet token encryption. |
| `FRONTEND_URL` | Yes | Primary frontend origin (used for OAuth redirect and CORS). |
| `CORS_ORIGINS` | Optional | Comma-separated additional allowed origins. |
| `SPOTIFY_CLIENT_ID` | For Spotify | Spotify Developer App Client ID. |
| `SPOTIFY_CLIENT_SECRET` | For Spotify | Spotify Developer App Client Secret. |
| `SPOTIFY_REDIRECT_URI` | For Spotify | Exact OAuth callback URL registered in Spotify Dashboard. |
| `EMOTION_MODEL_BACKEND` | Optional | `auto` (default), `transformer`, or `rules`. |
| `EMOTION_MODEL_NAME` | Optional | Default `SamLowe/roberta-base-go_emotions`. |
| `EMOTION_ALLOW_RULE_FALLBACK` | Optional | `true` (resilient fallback) or `false` (strict transformer-only). |
| `NEXT_PUBLIC_API_URL` | Yes (Frontend) | Public backend API base URL ending in `/api/v1`. |
