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


def split_goemotions(
    frame: pd.DataFrame,
    *,
    test_size: float = 0.2,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replicate the uploaded notebook's random 80/20 split.

    This is intentionally kept available for metric continuity. For published
    benchmarking, consider additionally evaluating on the official GoEmotions
    split and clearly label the two protocols separately.
    """

    train, test = train_test_split(frame, test_size=test_size, random_state=seed)
    return train.reset_index(drop=True), test.reset_index(drop=True)


def with_multilabel_targets(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame[["text", *GO_EMOTIONS_LABELS]].copy()
    output["labels"] = output[GO_EMOTIONS_LABELS].apply(
        lambda row: [float(value) for value in row.tolist()], axis=1
    )
    return output[["text", "labels"]]
