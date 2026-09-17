from __future__ import annotations

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score


def sigmoid(values: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-values))


def multilabel_metrics(
    logits: np.ndarray,
    labels: np.ndarray,
    thresholds: float | np.ndarray = 0.5,
) -> dict[str, float]:
    probabilities = sigmoid(np.asarray(logits))
    predictions = (probabilities >= thresholds).astype(int)
    truth = np.asarray(labels).astype(int)
    return {
        "micro_f1": float(f1_score(truth, predictions, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(truth, predictions, average="macro", zero_division=0)),
        "micro_precision": float(precision_score(truth, predictions, average="micro", zero_division=0)),
        "micro_recall": float(recall_score(truth, predictions, average="micro", zero_division=0)),
        "subset_accuracy": float(accuracy_score(truth, predictions)),
    }
