from __future__ import annotations

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

from mood_ml.constants import GO_EMOTIONS_LABELS


def sigmoid(values: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(values, -60.0, 60.0)))


def multilabel_metrics(
    logits: np.ndarray,
    labels: np.ndarray,
    thresholds: float | np.ndarray = 0.5,
    *,
    include_per_label: bool = False,
) -> dict:
    probabilities = sigmoid(np.asarray(logits))
    predictions = (probabilities >= thresholds).astype(int)
    truth = np.asarray(labels).astype(int)
    result: dict = {
        "micro_f1": float(f1_score(truth, predictions, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(truth, predictions, average="macro", zero_division=0)),
        "micro_precision": float(precision_score(truth, predictions, average="micro", zero_division=0)),
        "micro_recall": float(recall_score(truth, predictions, average="micro", zero_division=0)),
        "subset_accuracy": float(accuracy_score(truth, predictions)),
    }
    if include_per_label:
        per_label: dict[str, dict[str, float | int]] = {}
        for idx, label in enumerate(GO_EMOTIONS_LABELS[: truth.shape[1]]):
            y_true = truth[:, idx]
            y_pred = predictions[:, idx]
            per_label[label] = {
                "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
                "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
                "support": int(y_true.sum()),
            }
        result["per_label"] = per_label
    return result
