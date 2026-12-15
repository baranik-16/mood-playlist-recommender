"""Lightweight privacy-safe structured logging and latency metrics."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Any


class JsonLogFormatter(logging.Formatter):
    """Formats application logs as structured JSON without leaking sensitive fields."""

    REDACTED_KEYS = frozenset(
        {
            "text",
            "text_input",
            "password",
            "password_hash",
            "access_token",
            "refresh_token",
            "authorization",
            "secret_key",
            "spotify_client_secret",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "structured", None)
        if isinstance(extra, dict):
            for key, value in extra.items():
                if key.lower() in self.REDACTED_KEYS:
                    payload[key] = "[REDACTED]"
                else:
                    payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("mood_playlist")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


app_logger = configure_logging()


@dataclass
class _RunningStat:
    count: int = 0
    total_ms: float = 0.0
    last_ms: float | None = None
    max_ms: float = 0.0

    def record(self, elapsed_ms: float) -> None:
        self.count += 1
        self.total_ms += elapsed_ms
        self.last_ms = elapsed_ms
        if elapsed_ms > self.max_ms:
            self.max_ms = elapsed_ms

    def snapshot(self) -> dict[str, float | int | None]:
        return {
            "count": self.count,
            "avg_ms": round(self.total_ms / self.count, 2) if self.count else None,
            "last_ms": round(self.last_ms, 2) if self.last_ms is not None else None,
            "max_ms": round(self.max_ms, 2) if self.count else None,
        }


class ObservabilityMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._http_requests = 0
        self._http_errors = 0
        self._emotion_inference = _RunningStat()
        self._catalog_retrieval = _RunningStat()
        self._ranking = _RunningStat()
        self._recommendation_total = _RunningStat()

    def record_http(self, status_code: int) -> None:
        with self._lock:
            self._http_requests += 1
            if status_code >= 500:
                self._http_errors += 1

    def record_emotion_inference(self, elapsed_ms: float) -> None:
        with self._lock:
            self._emotion_inference.record(elapsed_ms)

    def record_recommendation(
        self,
        *,
        retrieval_ms: float,
        ranking_ms: float,
        total_ms: float,
    ) -> None:
        with self._lock:
            self._catalog_retrieval.record(retrieval_ms)
            self._ranking.record(ranking_ms)
            self._recommendation_total.record(total_ms)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "http_requests_total": self._http_requests,
                "http_5xx_errors_total": self._http_errors,
                "emotion_inference_ms": self._emotion_inference.snapshot(),
                "catalog_retrieval_ms": self._catalog_retrieval.snapshot(),
                "ranking_ms": self._ranking.snapshot(),
                "recommendation_total_ms": self._recommendation_total.snapshot(),
            }


metrics_registry = ObservabilityMetrics()
