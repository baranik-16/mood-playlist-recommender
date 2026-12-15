# Privacy & Security

Free-text emotional descriptions are sensitive personal data. The platform enforces defensive privacy and security controls across authentication, storage, logging, external OAuth, and user data ownership.

## 1. Authentication & Authorization

- **Password Hashing:** Argon2id (`argon2-cffi`) with per-user salts; plaintext passwords are never stored or logged.
- **JWT Access Tokens:** Signed HS256 JWTs with explicit `purpose: "access"`, `iat`, and `exp` claims (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 24h).
- **Production Secret Guard:** On startup with `ENVIRONMENT=production`, FastAPI refuses to boot if `SECRET_KEY` is still the default development string or shorter than 32 bytes.
- **Strict Ownership Enforcement:** Every feedback submission, history read, journey query, Spotify track resolution, and Spotify playlist export verifies `MoodSession.user_id == current_user.id` via SQL joins, preventing IDOR attacks across accounts.
- **SQL Injection Protection:** All database access uses parameterized SQLAlchemy ORM queries and bound statements.

## 2. Spotify OAuth Security

- **Zero Password Exposure:** Users authenticate exclusively on `accounts.spotify.com` via the OAuth 2.0 Authorization Code flow. The application never receives or stores Spotify passwords.
- **Signed OAuth State:** Short-lived (10-minute) signed JWT state tokens with random nonces prevent CSRF during OAuth callbacks.
- **Encrypted Token Storage:** Access and refresh tokens are encrypted at rest with Fernet symmetric authenticated encryption derived from `SECRET_KEY`.
  > **Important:** Rotating `SECRET_KEY` without re-encrypting stored `spotify_connections` rows will make existing OAuth tokens unreadable (requiring users to reconnect Spotify).

## 3. Privacy-Safe Logging & Observability

- `app/core/observability.py` implements `JsonLogFormatter` with a mandatory redaction blocklist (`text`, `text_input`, `password`, `password_hash`, `access_token`, `refresh_token`, `authorization`, `secret_key`, `spotify_client_secret`).
- Recommendation telemetry logs only aggregate non-sensitive metadata (`context`, `transition_intent`, `language_mode`, `model_backend`, `candidate_pool_size`, latency timings)—**never** raw mood text.

## 4. User Data Controls (GDPR-Aligned)

Available both via API and in **Settings → Privacy & your data**:

- **Data Export (`GET /api/v1/users/me/export`):** Downloads a JSON archive of the user's account profile, explicit preferences, learned taste profile, mood sessions, recommendations, and feedback—strictly excluding password hashes and encrypted Spotify tokens.
- **History Deletion (`DELETE /api/v1/users/me/history`):** Deletes all mood sessions, cascaded recommendation logs/items, Spotify resolutions, and feedback events, and resets the user's persisted taste profile.
- **Account Deletion (`DELETE /api/v1/users/me`):** Permanently removes the user and cascades deletion across every related table.

## 5. Input Validation, CORS & Rate Limiting

- **Input Bounds:** Mood text is stripped and bounded to `2–1200` characters; password length `8–128`; recommendation count `5–30`; exploration `0.0–1.0`.
- **CORS:** Explicit allowlist driven by `FRONTEND_URL` + optional comma-separated `CORS_ORIGINS`.
- **Rate Limiting:** Sliding-window per-IP rate limiting on `/auth/*` (`30/min`) and `/recommendations/generate` (`60/min`) returning `429 Too Many Requests` with `Retry-After`.
- **Git Secret Hygiene:** `.gitignore` blocks `.env`, `*.db`, `*.sqlite*`, `venv/`, `node_modules/`, `.next/`, large model weights (`*.safetensors`, `*.pt`, `*.pth`, `*.bin`), and generated `catalog_full.csv`.
