from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Protocol

from app.core.config import resolve_backend_path, settings
from app.ml.constants import GO_EMOTIONS_LABELS
from app.schemas.mood import EmotionScore

logger = logging.getLogger(__name__)


class EmotionModel(Protocol):
    @property
    def backend(self) -> str: ...

    @property
    def version(self) -> str: ...

    def predict(self, text: str) -> list[EmotionScore]: ...

    def status(self) -> dict: ...


def _resolve_path(value: str | None) -> Path | None:
    return resolve_backend_path(value)


def load_thresholds(path: str | None) -> dict[str, float]:
    resolved = _resolve_path(path)
    if not resolved or not resolved.exists():
        return {label: settings.emotion_default_threshold for label in GO_EMOTIONS_LABELS}

    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read emotion threshold file %s: %s", resolved, exc)
        return {label: settings.emotion_default_threshold for label in GO_EMOTIONS_LABELS}

    if isinstance(payload, dict) and isinstance(payload.get("thresholds"), dict):
        payload = payload["thresholds"]

    output: dict[str, float] = {}
    for label in GO_EMOTIONS_LABELS:
        raw = payload.get(label, settings.emotion_default_threshold) if isinstance(payload, dict) else settings.emotion_default_threshold
        try:
            output[label] = min(0.99, max(0.01, float(raw)))
        except (TypeError, ValueError):
            output[label] = settings.emotion_default_threshold
    return output


@dataclass(frozen=True)
class RulePrototype:
    label: str
    terms: tuple[str, ...]


RULE_PROTOTYPES: tuple[RulePrototype, ...] = (
    RulePrototype("joy", ("happy", "joy", "great", "amazing", "delighted")),
    RulePrototype("excitement", ("excited", "thrilled", "pumped", "energetic")),
    RulePrototype("relief", ("relieved", "relief", "finally", "finished", "done")),
    RulePrototype("gratitude", ("grateful", "thankful", "appreciate", "blessed")),
    RulePrototype("sadness", ("sad", "down", "heartbroken", "lonely", "unhappy", "cry")),
    RulePrototype("anger", ("angry", "furious", "mad", "frustrated", "annoyed", "hate")),
    RulePrototype("fear", ("afraid", "fear", "scared", "terrified", "worried", "anxious")),
    RulePrototype("nervousness", ("nervous", "anxious", "uneasy", "tense")),
    RulePrototype("disappointment", ("disappointed", "let down", "failed", "failure")),
    RulePrototype("surprise", ("surprised", "surprise", "shocked", "unexpected", "wow")),
)


class RuleEmotionModel:
    """Deterministic fallback used only when transformer inference is unavailable."""

    backend = "rules"
    version = "dev-lexicon-v2-fallback"

    @staticmethod
    def _contains(text: str, term: str) -> bool:
        import re

        return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text) is not None

    def predict(self, text: str) -> list[EmotionScore]:
        import re

        normalized = re.sub(r"\s+", " ", text.lower()).strip()
        matches: list[EmotionScore] = []
        for prototype in RULE_PROTOTYPES:
            hits = sum(1 for term in prototype.terms if self._contains(normalized, term))
            if hits:
                matches.append(
                    EmotionScore(
                        label=prototype.label,
                        probability=min(0.92, 0.46 + 0.18 * hits),
                    )
                )
        if not matches:
            return [EmotionScore(label="neutral", probability=0.62)]
        matches.sort(key=lambda item: item.probability, reverse=True)
        return matches[: settings.emotion_max_labels]

    def status(self) -> dict:
        # When this backend is selected explicitly it is not a fallback.
        # ResilientEmotionModel marks it as a fallback only when the transformer
        # actually fails and control is delegated here.
        return {
            "backend": self.backend,
            "version": self.version,
            "loaded": True,
            "using_fallback": False,
            "last_error": None,
        }


class TransformerEmotionModel:
    """Lazy Hugging Face multi-label GoEmotions inference adapter.

    It can load either the user's locally exported notebook model directory or a
    configured public Hugging Face model. Heavy ML dependencies are imported
    lazily so the API can still run in fallback mode without PyTorch installed.
    """

    def __init__(
        self,
        *,
        model_name: str,
        local_path: str | None,
        thresholds_path: str | None,
        device: str,
        max_length: int,
    ) -> None:
        self.model_name = model_name
        self.local_path = _resolve_path(local_path)
        self.thresholds = load_thresholds(thresholds_path)
        self.device_setting = device
        self.max_length = max_length
        self._tokenizer = None
        self._model = None
        self._torch = None
        self._loaded_source: str | None = None
        self._last_error: str | None = None
        self._lock = Lock()

    @property
    def backend(self) -> str:
        local_available = bool(self.local_path and (self.local_path / "config.json").exists())
        if self._loaded_source == "local" or (self._loaded_source is None and local_available):
            return "transformer-local"
        return "transformer-hub"

    @property
    def version(self) -> str:
        local_available = bool(self.local_path and (self.local_path / "config.json").exists())
        if self._loaded_source == "local" or (self._loaded_source is None and local_available):
            # Do not expose an absolute filesystem path through the public model
            # status endpoint or frontend diagnostics.
            artifact_name = self.local_path.name if self.local_path else "local-artifact"
            return f"goemotions:local:{artifact_name}"
        return f"goemotions:hub:{self.model_name}"

    def _source(self) -> tuple[str, str]:
        if self.local_path and (self.local_path / "config.json").exists():
            return str(self.local_path), "local"
        return self.model_name, "hub"

    def _ensure_loaded(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return
        with self._lock:
            if self._model is not None and self._tokenizer is not None:
                return
            try:
                import torch
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                source, source_kind = self._source()
                if source_kind == "local":
                    tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True)
                    model = AutoModelForSequenceClassification.from_pretrained(
                        source, local_files_only=True
                    )
                else:
                    # Prefer local Hugging Face cache first so offline/CI/restarts
                    # load immediately without waiting on hub network retries.
                    try:
                        tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True)
                        model = AutoModelForSequenceClassification.from_pretrained(
                            source, local_files_only=True
                        )
                    except OSError:
                        tokenizer = AutoTokenizer.from_pretrained(source)
                        model = AutoModelForSequenceClassification.from_pretrained(source)
                model.eval()

                requested = self.device_setting.lower().strip()
                if requested == "cuda" and not torch.cuda.is_available():
                    raise RuntimeError("EMOTION_MODEL_DEVICE=cuda but CUDA is not available")
                if requested == "auto":
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                else:
                    device = requested
                model.to(device)

                self._torch = torch
                self._tokenizer = tokenizer
                self._model = model
                self._loaded_source = source_kind
                self._last_error = None
                logger.info("Loaded emotion transformer %s on %s", source, device)
            except Exception as exc:  # lazy load errors are surfaced to resilient wrapper
                self._last_error = f"{type(exc).__name__}: {exc}"
                raise

    def _label_for_index(self, index: int) -> str:
        config = getattr(self._model, "config", None)
        mapping = getattr(config, "id2label", None) if config is not None else None
        if isinstance(mapping, dict):
            raw = mapping.get(index, mapping.get(str(index)))
            if isinstance(raw, str):
                candidate = raw.lower().strip()
                if candidate in GO_EMOTIONS_LABELS:
                    return candidate
        if 0 <= index < len(GO_EMOTIONS_LABELS):
            return GO_EMOTIONS_LABELS[index]
        return f"label_{index}"

    def predict(self, text: str) -> list[EmotionScore]:
        self._ensure_loaded()
        assert self._torch is not None
        assert self._tokenizer is not None
        assert self._model is not None

        device = next(self._model.parameters()).device
        encoded = self._tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=self.max_length,
        )
        encoded = {key: value.to(device) for key, value in encoded.items()}
        with self._torch.inference_mode():
            logits = self._model(**encoded).logits[0]
            probabilities = self._torch.sigmoid(logits).detach().cpu().tolist()

        scored = [
            EmotionScore(label=self._label_for_index(index), probability=float(probability))
            for index, probability in enumerate(probabilities)
        ]
        scored.sort(key=lambda item: item.probability, reverse=True)

        selected = [
            item
            for item in scored
            if item.probability >= self.thresholds.get(item.label, settings.emotion_default_threshold)
        ]
        # Multi-label models can be conservative. Returning the highest-scoring
        # label when no threshold is crossed avoids silently manufacturing a
        # neutral prediction while preserving the model's ranking.
        if not selected and scored:
            selected = [scored[0]]
        return selected[: settings.emotion_max_labels]

    def status(self) -> dict:
        return {
            "backend": self.backend,
            "version": self.version,
            "loaded": self._model is not None,
            "using_fallback": False,
            "last_error": self._last_error,
            "model_name": self.model_name,
            "local_path": str(self.local_path) if self.local_path else None,
        }


class ResilientEmotionModel:
    """Try transformer inference first and fall back only when explicitly allowed."""

    def __init__(self, primary: TransformerEmotionModel, fallback: RuleEmotionModel, allow_fallback: bool) -> None:
        self.primary = primary
        self.fallback = fallback
        self.allow_fallback = allow_fallback
        self._fallback_active = False
        self._last_error: str | None = None

    @property
    def backend(self) -> str:
        return self.fallback.backend if self._fallback_active else self.primary.backend

    @property
    def version(self) -> str:
        return self.fallback.version if self._fallback_active else self.primary.version

    def predict(self, text: str) -> list[EmotionScore]:
        if self._fallback_active:
            return self.fallback.predict(text)
        try:
            return self.primary.predict(text)
        except Exception as exc:
            self._last_error = f"{type(exc).__name__}: {exc}"
            if not self.allow_fallback:
                raise
            logger.warning("Transformer emotion inference unavailable; using rule fallback: %s", self._last_error)
            self._fallback_active = True
            return self.fallback.predict(text)

    def status(self) -> dict:
        payload = self.primary.status()
        payload.update(
            {
                "active_backend": self.backend,
                "active_version": self.version,
                # `loaded` describes the active inference backend. If the
                # transformer failed but rules are serving requests, inference
                # is still operational and should not be shown as pending.
                "loaded": True if self._fallback_active else bool(payload.get("loaded", False)),
                "using_fallback": self._fallback_active,
                "last_error": self._last_error or payload.get("last_error"),
            }
        )
        return payload


def build_emotion_model() -> EmotionModel:
    backend = settings.emotion_model_backend.lower().strip()
    fallback = RuleEmotionModel()
    if backend == "rules":
        return fallback

    primary = TransformerEmotionModel(
        model_name=settings.emotion_model_name,
        local_path=settings.emotion_model_local_path,
        thresholds_path=settings.emotion_thresholds_path,
        device=settings.emotion_model_device,
        max_length=settings.emotion_model_max_length,
    )
    if backend == "transformer":
        return ResilientEmotionModel(primary, fallback, settings.emotion_allow_rule_fallback)
    if backend == "auto":
        return ResilientEmotionModel(primary, fallback, True)
    raise ValueError(f"Unsupported EMOTION_MODEL_BACKEND: {settings.emotion_model_backend}")
