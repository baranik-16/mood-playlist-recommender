from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_SECRET_KEY = "development-only-change-me-use-a-random-secret-key-32-plus-bytes"


def resolve_backend_path(value: str | None) -> Path | None:
    """Resolve a configured filesystem path deterministically relative to backend/."""
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (BACKEND_DIR / path).resolve()
    return path


def normalize_database_url(url: str) -> str:
    """Anchor relative SQLite paths to backend/ so CWD differences never split DBs."""
    if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
        raw_path = url[len("sqlite:///") :]
        if raw_path and not Path(raw_path).is_absolute():
            resolved = (BACKEND_DIR / raw_path).resolve()
            return f"sqlite:///{resolved.as_posix()}"
    return url


class Settings(BaseSettings):
    app_name: str = "Mood Playlist API"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = DEFAULT_SECRET_KEY
    access_token_expire_minutes: int = 1440
    database_url: str = "sqlite:///./mood_playlist.db"
    auto_create_tables: bool = True
    frontend_url: str = "http://localhost:3000"
    cors_origins: str = ""
    spotify_client_id: str | None = None
    spotify_client_secret: str | None = None
    spotify_redirect_uri: str = "http://127.0.0.1:8000/api/v1/spotify/callback"

    # Rate limiting (in-memory per-client sliding window)
    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 30
    rate_limit_recommendations_per_minute: int = 60

    # ML inference. `auto` tries a real transformer first, preferring a local
    # notebook-exported model directory when present, and falls back to the
    # deterministic rules engine only if transformer inference is unavailable.
    emotion_model_backend: str = "auto"
    emotion_model_name: str = "SamLowe/roberta-base-go_emotions"
    emotion_model_local_path: str | None = "../ml/artifacts/go_emotion_model_final"
    emotion_thresholds_path: str | None = "../ml/artifacts/emotion_thresholds.json"
    emotion_default_threshold: float = 0.5
    emotion_max_labels: int = 5
    emotion_model_device: str = "auto"
    emotion_model_max_length: int = 128
    emotion_allow_rule_fallback: bool = True

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        extra="ignore",
    )

    @property
    def resolved_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def is_production(self) -> bool:
        return self.environment.lower().strip() == "production"

    @property
    def allowed_cors_origins(self) -> list[str]:
        origins: list[str] = []
        for candidate in [self.frontend_url, *(self.cors_origins.split(",") if self.cors_origins else [])]:
            cleaned = candidate.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
