"""CLI entrypoint for comprehensive, leakage-free recommender evaluation.

Separates:
  1. Engineering constraint, diversity, coverage, and latency metrics.
  2. Chronological implicit-feedback user-relevance evaluation (withheld unless
     sufficient real feedback exists).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal  # noqa: E402
from app.services.offline_evaluation import (  # noqa: E402
    evaluate_chronological_offline_relevance,
    evaluate_engineering_constraints,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run recommender evaluation suite.")
    parser.add_argument("--k", type=int, default=12, help="Cutoff K for ranking evaluation")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output file")
    args = parser.parse_args()

    with SessionLocal() as db:
        engineering = evaluate_engineering_constraints(db, k=args.k)
        relevance = evaluate_chronological_offline_relevance(db, k=min(args.k, 10))

    report = {
        "engineering_constraints": engineering,
        "offline_user_relevance": relevance,
    }
    serialized = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
