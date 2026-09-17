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
from mood_ml.data import load_goemotions_parquet, split_goemotions  # noqa: E402
from mood_ml.metrics import multilabel_metrics  # noqa: E402
from mood_ml.modeling import reorder_logits_to_canonical  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a local or Hugging Face GoEmotions model.")
    parser.add_argument("--model", required=True)
    parser.add_argument("--input-parquet", required=True)
    parser.add_argument("--output", default=str(ROOT / "artifacts" / "evaluation.json"))
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    frame = load_goemotions_parquet(args.input_parquet)
    _, test_frame = split_goemotions(frame, seed=args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSequenceClassification.from_pretrained(args.model)
    requested = args.device
    device = "cuda" if requested == "auto" and torch.cuda.is_available() else ("cpu" if requested == "auto" else requested)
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
    metrics = multilabel_metrics(logits, truth, thresholds=args.threshold)
    payload = {
        "model": args.model,
        "rows": len(test_frame),
        "threshold": args.threshold,
        "metrics": metrics,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
