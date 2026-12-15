from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from mood_ml.constants import GO_EMOTIONS_LABELS


def load_goemotions_parquet(path: str | Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    required = {"text", *GO_EMOTIONS_LABELS}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"GoEmotions parquet is missing columns: {missing}")
    frame = frame[["text", *GO_EMOTIONS_LABELS]].copy()
    frame["text"] = frame["text"].fillna("").astype(str)
    for label in GO_EMOTIONS_LABELS:
        frame[label] = frame[label].fillna(0).astype(int)
    return frame


def load_goemotions_hf_split(split: str) -> pd.DataFrame:
    """Load an official split (`train`, `validation`, or `test`) from Hugging Face GoEmotions."""
    from datasets import load_dataset

    ds = load_dataset("google-research-datasets/go_emotions", "simplified", split=split)
    rows: list[dict] = []
    for item in ds:
        label_ids = set(item["labels"])
        row: dict = {"text": str(item["text"])}
        for idx, label in enumerate(GO_EMOTIONS_LABELS):
            row[label] = 1 if idx in label_ids else 0
        rows.append(row)
    return pd.DataFrame(rows)


def split_goemotions(
    frame: pd.DataFrame,
    *,
    test_size: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replicate the uploaded notebook's random 80/20 split for metric continuity."""
    train, test = train_test_split(frame, test_size=test_size, random_state=seed)
    return train.reset_index(drop=True), test.reset_index(drop=True)


def split_goemotions_train_val_test(
    frame: pd.DataFrame,
    *,
    val_size: float = 0.1,
    test_size: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Leakage-free 3-way split: train for fitting, validation for threshold tuning, test for final reporting."""
    if val_size <= 0 or test_size <= 0 or (val_size + test_size) >= 1.0:
        raise ValueError("val_size and test_size must be positive and sum to less than 1.0")
    train_val, test = train_test_split(frame, test_size=test_size, random_state=seed)
    relative_val = val_size / (1.0 - test_size)
    train, val = train_test_split(train_val, test_size=relative_val, random_state=seed)
    return (
        train.reset_index(drop=True),
        val.reset_index(drop=True),
        test.reset_index(drop=True),
    )


def with_multilabel_targets(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame[["text", *GO_EMOTIONS_LABELS]].copy()
    output["labels"] = output[GO_EMOTIONS_LABELS].apply(
        lambda row: [float(value) for value in row.tolist()], axis=1
    )
    return output[["text", "labels"]]
