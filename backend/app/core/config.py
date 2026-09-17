from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Mood Playlist API"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "development-only-change-me-use-a-random-secret-key-32-plus-bytes"
    access_token_expire_minutes: int = 1440
    database_url: str = "sqlite:///./mood_playlist.db"
    frontend_url: str = "http://localhost:3000"
    spotify_client_id: str | None = None
    spotify_client_secret: str | None = None
    spotify_redirect_uri: str = "http://127.0.0.1:8000/api/v1/spotify/callback"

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

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
