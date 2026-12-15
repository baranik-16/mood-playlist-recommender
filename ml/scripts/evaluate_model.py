from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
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
from mood_ml.metrics import multilabel_metrics  # noqa: E402
from mood_ml.modeling import reorder_logits_to_canonical  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate a local or Hugging Face GoEmotions model on a held-out test split."
    )
    parser.add_argument("--model", required=True)
    parser.add_argument("--input-parquet", default=None)
    parser.add_argument(
        "--hf-dataset",
        action="store_true",
        help="Evaluate on official Hugging Face google-research-datasets/go_emotions test split",
    )
    parser.add_argument("--thresholds-file", default=None, help="Optional JSON file with per-label thresholds")
    parser.add_argument("--output", default=str(ROOT / "artifacts" / "evaluation.json"))
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    return parser.parse_args()


def _load_threshold_vector(path: str | None, default_threshold: float) -> tuple[np.ndarray | float, str]:
    if not path:
        return default_threshold, f"uniform:{default_threshold}"
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    mapping = data.get("thresholds", data) if isinstance(data, dict) else {}
    vec = np.array(
        [float(mapping.get(label, default_threshold)) for label in GO_EMOTIONS_LABELS],
        dtype=float,
    )
    return vec, f"file:{Path(path).name}"


def main() -> None:
    args = parse_args()
    if args.hf_dataset:
        test_frame = load_goemotions_hf_split("test")
        split_description = "hf:google-research-datasets/go_emotions:simplified:test"
    elif args.input_parquet:
        frame = load_goemotions_parquet(args.input_parquet)
        _, _, test_frame = split_goemotions_train_val_test(frame, seed=args.seed)
        split_description = f"parquet_3way_test(val=10%,test=20%,seed={args.seed})"
    else:
        raise SystemExit("Supply either --input-parquet PATH or --hf-dataset")

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSequenceClassification.from_pretrained(args.model)
    requested = args.device
    device = (
        "cuda"
        if requested == "auto" and torch.cuda.is_available()
        else ("cpu" if requested == "auto" else requested)
    )
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but not available")
    model.to(device)
    model.eval()

    texts = test_frame["text"].tolist()
    truth = test_frame[GO_EMOTIONS_LABELS].to_numpy(dtype=int)
    loader = DataLoader(texts, batch_size=args.batch_size, shuffle=False)
    all_logits: list[np.ndarray] = []

    for batch in loader:
        encoded = tokenizer(
            list(batch),
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=args.max_length,
        )
        encoded = {key: value.to(device) for key, value in encoded.items()}
        with torch.inference_mode():
            logits = model(**encoded).logits.detach().cpu().numpy()
        all_logits.append(logits)

    logits = np.concatenate(all_logits, axis=0)
    logits = reorder_logits_to_canonical(logits, model.config)

    uniform_metrics = multilabel_metrics(logits, truth, thresholds=args.threshold, include_per_label=True)
    threshold_vec, threshold_source = _load_threshold_vector(args.thresholds_file, args.threshold)
    configured_metrics = (
        multilabel_metrics(logits, truth, thresholds=threshold_vec, include_per_label=True)
        if args.thresholds_file
        else uniform_metrics
    )

    payload = {
        "model": args.model,
        "dataset_split": split_description,
        "rows": len(test_frame),
        "threshold_strategy": threshold_source,
        "metrics_uniform_0_5": uniform_metrics,
        "metrics": configured_metrics,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
