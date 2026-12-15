from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mood_ml.constants import GO_EMOTIONS_LABELS  # noqa: E402
from mood_ml.data import (  # noqa: E402
    load_goemotions_hf_split,
    load_goemotions_parquet,
    split_goemotions_train_val_test,
)
from mood_ml.metrics import multilabel_metrics, sigmoid  # noqa: E402
from mood_ml.modeling import reorder_logits_to_canonical  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tune multi-label decision thresholds on a leakage-free validation split."
    )
    parser.add_argument("--model", required=True)
    parser.add_argument("--input-parquet", default=None, help="Local GoEmotions parquet path")
    parser.add_argument(
        "--hf-dataset",
        action="store_true",
        help="Use official Hugging Face google-research-datasets/go_emotions validation split",
    )
    parser.add_argument("--output", default=str(ROOT / "artifacts" / "emotion_thresholds.json"))
    parser.add_argument("--objective", choices=["per_label_f1", "global_micro_f1"], default="per_label_f1")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--min-threshold", type=float, default=0.10)
    parser.add_argument("--max-threshold", type=float, default=0.90)
    parser.add_argument("--step", type=float, default=0.05)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.hf_dataset:
        validation = load_goemotions_hf_split("validation")
        split_description = "hf:google-research-datasets/go_emotions:simplified:validation"
    elif args.input_parquet:
        frame = load_goemotions_parquet(args.input_parquet)
        # Strictly use the validation slice (never the held-out test slice)
        _, validation, _ = split_goemotions_train_val_test(frame, seed=args.seed)
        split_description = f"parquet_3way_validation(val=10%,test=20%,seed={args.seed})"
    else:
        raise SystemExit("Supply either --input-parquet PATH or --hf-dataset")

    truth = validation[GO_EMOTIONS_LABELS].to_numpy(dtype=int)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSequenceClassification.from_pretrained(args.model)
    device = (
        "cuda"
        if args.device == "auto" and torch.cuda.is_available()
        else ("cpu" if args.device == "auto" else args.device)
    )
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but not available")
    model.to(device)
    model.eval()

    loader = DataLoader(validation["text"].tolist(), batch_size=args.batch_size, shuffle=False)
    logits_parts: list[np.ndarray] = []
    for batch in loader:
        encoded = tokenizer(
            list(batch), return_tensors="pt", padding=True, truncation=True, max_length=args.max_length
        )
        encoded = {key: value.to(device) for key, value in encoded.items()}
        with torch.inference_mode():
            logits_parts.append(model(**encoded).logits.detach().cpu().numpy())
    logits = np.concatenate(logits_parts, axis=0)
    logits = reorder_logits_to_canonical(logits, model.config)
    probabilities = sigmoid(logits)

    grid = np.arange(args.min_threshold, args.max_threshold + args.step / 2, args.step)
    baseline_val = multilabel_metrics(logits, truth, thresholds=0.5)

    thresholds: dict[str, float] = {}
    best_f1: dict[str, float] = {}

    if args.objective == "global_micro_f1":
        best_t = 0.5
        best_score = -1.0
        for candidate in grid:
            score = float(f1_score(truth, (probabilities >= candidate).astype(int), average="micro", zero_division=0))
            if score > best_score:
                best_score = score
                best_t = float(candidate)
        for index, label in enumerate(GO_EMOTIONS_LABELS):
            thresholds[label] = round(best_t, 3)
            best_f1[label] = round(
                float(f1_score(truth[:, index], (probabilities[:, index] >= best_t).astype(int), zero_division=0)),
                5,
            )
    else:
        for index, label in enumerate(GO_EMOTIONS_LABELS):
            y_true = truth[:, index]
            best_threshold = 0.5
            score = -1.0
            for candidate in grid:
                y_pred = (probabilities[:, index] >= candidate).astype(int)
                candidate_f1 = f1_score(y_true, y_pred, zero_division=0)
                if candidate_f1 > score:
                    score = float(candidate_f1)
                    best_threshold = float(candidate)
            thresholds[label] = round(best_threshold, 3)
            best_f1[label] = round(score, 5)

    threshold_vector = np.array([thresholds[label] for label in GO_EMOTIONS_LABELS], dtype=float)
    tuned_val = multilabel_metrics(logits, truth, thresholds=threshold_vector)

    payload = {
        "source": f"{args.objective}-validation-tuned",
        "model": args.model,
        "dataset_split": split_description,
        "objective": args.objective,
        "grid": {
            "min": args.min_threshold,
            "max": args.max_threshold,
            "step": args.step,
        },
        "validation_rows": len(validation),
        "seed": args.seed,
        "validation_metrics_uniform_0_5": baseline_val,
        "validation_metrics_tuned": tuned_val,
        "thresholds": thresholds,
        "per_label_validation_f1": best_f1,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
