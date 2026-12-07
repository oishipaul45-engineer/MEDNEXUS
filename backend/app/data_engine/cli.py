"""Command-line entrypoint for generating and validating MEDNEXUS synthetic datasets."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from app.data_engine.simulation import DatasetPreset, generate_dataset
from app.data_engine.validator import validate_database


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MEDNEXUS Synthetic Healthcare Supply-Chain Data Generator"
    )
    parser.add_argument(
        "--preset",
        choices=("demo", "research"),
        default="demo",
        help="Dataset size preset: 'demo' (90 days) or 'research' (365 days, 912,500 records).",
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
        help="Optional override SQLite output path.",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run full scientific validation suite immediately after generation.",
    )
    args = parser.parse_args()

    preset: DatasetPreset = args.preset
    summary = generate_dataset(preset=preset, seed=args.seed, db_path=args.db_path, reset=True)
    output: dict[str, object] = {"generation": asdict(summary)}

    if args.validate:
        report = validate_database(Path(summary.db_path))
        output["validation"] = asdict(report)

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
