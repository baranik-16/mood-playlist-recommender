from __future__ import annotations

from typing import Any

import numpy as np

from mood_ml.constants import GO_EMOTIONS_LABELS


def canonical_logit_indices(config: Any, *, output_width: int) -> list[int]:
    """Return model-output indexes in canonical GoEmotions label order.

    Hugging Face checkpoints normally expose ``config.id2label``. The user's
    original notebook checkpoint can instead contain generic ``LABEL_0`` ...
    ``LABEL_27`` names, in which case the notebook's canonical index order is
    the only valid mapping. A checkpoint with named labels but a different
    order is reordered explicitly before metrics/threshold tuning.
    """

    if output_width != len(GO_EMOTIONS_LABELS):
        raise ValueError(
            f"Expected {len(GO_EMOTIONS_LABELS)} GoEmotions outputs, got {output_width}."
        )

    mapping = getattr(config, "id2label", None)
    if not isinstance(mapping, dict):
        return list(range(output_width))

    normalized: dict[str, int] = {}
    generic = True
    for raw_index, raw_label in mapping.items():
        try:
            index = int(raw_index)
        except (TypeError, ValueError):
            continue
        if not isinstance(raw_label, str):
            continue
        label = raw_label.strip().lower()
        normalized[label] = index
        if label in GO_EMOTIONS_LABELS:
            generic = False

    # Generic labels are what the original notebook produces unless id2label
    # was set manually. Preserve that notebook index contract.
    if generic:
        return list(range(output_width))

    missing = [label for label in GO_EMOTIONS_LABELS if label not in normalized]
    if missing:
        raise ValueError(
            "Checkpoint label mapping is not compatible with canonical GoEmotions labels; "
            f"missing: {missing}"
        )
    return [normalized[label] for label in GO_EMOTIONS_LABELS]


def reorder_logits_to_canonical(logits: np.ndarray, config: Any) -> np.ndarray:
    values = np.asarray(logits)
    if values.ndim != 2:
        raise ValueError(f"Expected 2-D logits array, got shape {values.shape}.")
    indices = canonical_logit_indices(config, output_width=values.shape[1])
    return values[:, indices]
