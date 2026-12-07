"""Command-line entrypoint to train and evaluate Phase 3 predictive stockout models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.modules.predictive_stockout.models import (
    TrainingMode,
    train_and_evaluate_models,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MEDNEXUS Phase 3 Predictive Stockout Model Trainer & Evaluator"
    )
    parser.add_argument(
        "--mode",
        choices=("demo", "research"),
        default="demo",
        help="Training & evaluation mode: 'demo' or 'research'.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic random seed (default: 42).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="Optional SQLite database path.",
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=None,
        help="Optional output directory for trained model bundles.",
    )
    args = parser.parse_args()

    mode: TrainingMode = args.mode
    bundle, saved_path = train_and_evaluate_models(
        db_path=args.db_path,
        models_dir=args.models_dir,
        mode=mode,
        seed=args.seed,
        save_artifact=True,
    )

    artifact_bytes = saved_path.stat().st_size if saved_path and saved_path.exists() else 0
    summary = {
        "mode": bundle.mode,
        "dataset_preset": bundle.dataset_preset,
        "seed": bundle.seed,
        "selected_model_name": bundle.selected_model_name,
        "selection_criterion": bundle.selection_criterion,
        "training_duration_seconds": bundle.training_duration_seconds,
        "evaluation_duration_seconds": bundle.evaluation_duration_seconds,
        "artifact_path": str(saved_path) if saved_path else None,
        "artifact_bytes": artifact_bytes,
        "split_metadata": bundle.split_metadata,
        "validation_overall": {
            name: m["overall"] for name, m in bundle.validation_report["models"].items()
        },
        "validation_quantile_overall": bundle.validation_report["quantile_uncertainty"]["overall"],
        "test_overall": {
            name: m["overall"] for name, m in bundle.test_report["models"].items()
        },
        "test_quantile_overall": bundle.test_report["quantile_uncertainty"]["overall"],
        "top_10_features": dict(list(bundle.feature_importances.items())[:10]),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
