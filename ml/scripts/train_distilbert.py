from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from datasets import Dataset, DatasetDict
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mood_ml.constants import GO_EMOTIONS_LABELS  # noqa: E402
from mood_ml.data import load_goemotions_parquet, split_goemotions, with_multilabel_targets  # noqa: E402
from mood_ml.metrics import multilabel_metrics  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a reproducible GoEmotions DistilBERT model.")
    parser.add_argument("--input-parquet", required=True, help="Path to go_emotions_combined.parquet from the original notebook.")
    parser.add_argument("--output-dir", default=str(ROOT / "artifacts" / "go_emotion_model_final"))
    parser.add_argument("--checkpoint-dir", default=str(ROOT / "artifacts" / "checkpoints"))
    parser.add_argument("--base-model", default="distilbert-base-uncased")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--train-batch-size", type=int, default=16)
    parser.add_argument("--eval-batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    frame = load_goemotions_parquet(args.input_parquet)
    train_frame, test_frame = split_goemotions(frame, seed=args.seed)
    train_targets = with_multilabel_targets(train_frame)
    test_targets = with_multilabel_targets(test_frame)

    datasets = DatasetDict(
        {
            "train": Dataset.from_pandas(train_targets, preserve_index=False),
            "test": Dataset.from_pandas(test_targets, preserve_index=False),
        }
    )

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)

    def tokenize(batch: dict) -> dict:
        return tokenizer(
            batch["text"],
            truncation=True,
            padding="max_length",
            max_length=args.max_length,
        )

    tokenized = datasets.map(tokenize, batched=True, remove_columns=["text"])
    tokenized.set_format("torch")

    id2label = {index: label for index, label in enumerate(GO_EMOTIONS_LABELS)}
    label2id = {label: index for index, label in id2label.items()}
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model,
        num_labels=len(GO_EMOTIONS_LABELS),
        problem_type="multi_label_classification",
        id2label=id2label,
        label2id=label2id,
    )

    def compute_metrics(eval_pred) -> dict[str, float]:
        logits, labels = eval_pred
        return multilabel_metrics(np.asarray(logits), np.asarray(labels), thresholds=0.5)

    training_args = TrainingArguments(
        output_dir=args.checkpoint_dir,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.train_batch_size,
        per_device_eval_batch_size=args.eval_batch_size,
        num_train_epochs=args.epochs,
        weight_decay=args.weight_decay,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="micro_f1",
        greater_is_better=True,
        save_total_limit=2,
        logging_steps=100,
        report_to="none",
        seed=args.seed,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["test"],
        processing_class=tokenizer,
        compute_metrics=compute_metrics,
    )
    trainer.train()
    metrics = trainer.evaluate(tokenized["test"])

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    trainer.save_model(output)
    tokenizer.save_pretrained(output)
    (output / "training_manifest.json").write_text(
        json.dumps(
            {
                "base_model": args.base_model,
                "labels": GO_EMOTIONS_LABELS,
                "train_rows": len(train_frame),
                "test_rows": len(test_frame),
                "max_length": args.max_length,
                "seed": args.seed,
                "metrics_threshold_0_5": metrics,
                "torch_version": torch.__version__,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    print(json.dumps(metrics, indent=2, default=str))
    print(f"Saved model to: {output}")


if __name__ == "__main__":
    main()
