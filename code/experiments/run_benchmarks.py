from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from chordal_mcs.benchmarking import run_research_evaluation, run_runtime_scaling, write_runtime_scaling_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run research-grade benchmarks for the MCS end-vertex pipeline.")
    parser.add_argument(
        "--suite",
        choices=("scaling", "full"),
        default="full",
        help="Run only the scaling curve or the full evaluation suite with synthetic and bounded external validation tracks.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "benchmarks" / "runtime_scaling.csv",
        help="Destination CSV file for the scaling-only suite.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "benchmarks",
        help="Destination directory for the full evaluation suite.",
    )
    parser.add_argument(
        "--vertex-counts",
        type=int,
        nargs="+",
        default=[32, 64, 128, 256, 512, 1024, 2048],
        help="Vertex counts for the scaling artifact.",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=5,
        help="Number of benchmark repetitions per vertex count.",
    )
    parser.add_argument(
        "--baseline-repetitions",
        type=int,
        default=3,
        help="Repetitions for the baseline-comparison artifact in the full suite.",
    )
    parser.add_argument(
        "--family-sizes",
        type=int,
        nargs="+",
        default=[16, 32, 64, 128],
        help="Vertex counts for family-comparison and baseline-comparison artifacts.",
    )
    parser.add_argument(
        "--correctness-sizes",
        type=int,
        nargs="+",
        default=[6, 8],
        help="Vertex counts for exact correctness certification.",
    )
    parser.add_argument(
        "--family",
        default="random_sparse",
        help="Graph family used in the scaling-only suite.",
    )
    parser.add_argument(
        "--base-seed",
        type=int,
        default=0,
        help="Base seed for reproducible graph generation.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.suite == "scaling":
        records = run_runtime_scaling(
            args.vertex_counts,
            repetitions=args.repetitions,
            base_seed=args.base_seed,
            family=args.family,
        )
        write_runtime_scaling_csv(records, args.output)
        print(f"Saved scaling results to {args.output}")
        return

    outputs = run_research_evaluation(
        output_dir=args.output_dir,
        scaling_sizes=args.vertex_counts,
        family_sizes=args.family_sizes,
        correctness_sizes=args.correctness_sizes,
        repetitions=args.repetitions,
        baseline_repetitions=args.baseline_repetitions,
        base_seed=args.base_seed,
    )
    print(f"Saved evaluation artifacts to {args.output_dir}")
    for name, path in outputs.items():
        print(f"{name}={path}")


if __name__ == "__main__":
    main()
