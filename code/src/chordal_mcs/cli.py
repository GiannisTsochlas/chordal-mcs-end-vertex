from __future__ import annotations

import argparse
from pathlib import Path

from .benchmarking import run_research_evaluation, run_runtime_scaling, write_runtime_scaling_csv
from .end_vertex import solve_mcs_end_vertex
from .generators import random_chordal_graph
from .io import read_edge_list, write_edge_list


def _coerce_vertex(raw: str, parse_integers: bool) -> str | int:
    return int(raw) if parse_integers else raw


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Utilities for the MCS end-vertex problem on chordal graphs.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check_parser = subparsers.add_parser("check-end-vertex", help="Decide whether a vertex is an MCS end-vertex.")
    check_parser.add_argument("input", type=Path, help="Path to an edge-list graph file.")
    check_parser.add_argument("target", help="Target vertex label.")
    check_parser.add_argument("--integers", action="store_true", help="Parse vertex labels as integers.")
    check_parser.add_argument("--verbose", action="store_true", help="Print witness information.")

    generate_parser = subparsers.add_parser("generate-chordal", help="Generate a random chordal graph.")
    generate_parser.add_argument("--vertices", type=int, required=True, help="Number of vertices.")
    generate_parser.add_argument("--seed", type=int, default=0, help="Random seed.")
    generate_parser.add_argument("--edge-probability", type=float, default=0.35, help="Density control parameter.")
    generate_parser.add_argument("--output", type=Path, required=True, help="Destination edge-list file.")
    generate_parser.add_argument(
        "--disconnected",
        action="store_true",
        help="Allow disconnected graphs. By default the generator enforces connectedness.",
    )

    benchmark_parser = subparsers.add_parser("benchmark", help="Run the runtime benchmark harness.")
    benchmark_parser.add_argument(
        "--suite",
        choices=("scaling", "full"),
        default="full",
        help="Run only the scaling curve or the full evaluation suite with synthetic and bounded external validation tracks.",
    )
    benchmark_parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/benchmarks/runtime_scaling.csv"),
        help="Destination CSV file for the scaling-only suite.",
    )
    benchmark_parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/benchmarks"),
        help="Destination directory for the full evaluation suite.",
    )
    benchmark_parser.add_argument(
        "--vertex-counts",
        type=int,
        nargs="+",
        default=[32, 64, 128, 256, 512, 1024, 2048],
        help="Vertex counts for the scaling experiment.",
    )
    benchmark_parser.add_argument("--repetitions", type=int, default=5, help="Repetitions per size.")
    benchmark_parser.add_argument(
        "--baseline-repetitions",
        type=int,
        default=3,
        help="Repetitions for the baseline comparison artifact in the full suite.",
    )
    benchmark_parser.add_argument(
        "--family-sizes",
        type=int,
        nargs="+",
        default=[16, 32, 64, 128],
        help="Vertex counts for family-comparison and baseline-comparison artifacts.",
    )
    benchmark_parser.add_argument(
        "--correctness-sizes",
        type=int,
        nargs="+",
        default=[6, 8],
        help="Vertex counts for the exact correctness matrix.",
    )
    benchmark_parser.add_argument(
        "--family",
        default="random_sparse",
        help="Graph family used for the scaling-only suite.",
    )
    benchmark_parser.add_argument("--base-seed", type=int, default=0, help="Base seed for reproducibility.")

    return parser


def run_check_end_vertex(args: argparse.Namespace) -> int:
    graph = read_edge_list(args.input, parse_integers=args.integers)
    target = _coerce_vertex(args.target, args.integers)
    result = solve_mcs_end_vertex(graph, target)
    print(f"target={result.target}")
    print(f"is_end_vertex={result.is_end_vertex}")
    print(f"reason={result.reason}")
    if args.verbose:
        print(f"initial_ordering={result.initial_ordering}")
        print(f"ultra_ordering={result.ultra_ordering}")
        print(f"witness_ordering={result.witness_ordering}")
        print(f"bonus={result.bonus}")
    return 0


def run_generate_chordal(args: argparse.Namespace) -> int:
    graph = random_chordal_graph(
        args.vertices,
        seed=args.seed,
        connected=not args.disconnected,
        edge_probability=args.edge_probability,
    )
    write_edge_list(graph, args.output)
    print(f"Saved graph with n={graph.order}, m={graph.size} to {args.output}")
    return 0


def run_benchmark(args: argparse.Namespace) -> int:
    if args.suite == "scaling":
        records = run_runtime_scaling(
            args.vertex_counts,
            repetitions=args.repetitions,
            base_seed=args.base_seed,
            family=args.family,
        )
        write_runtime_scaling_csv(records, args.output)
        print(f"Saved scaling benchmark results to {args.output}")
        return 0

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
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "check-end-vertex":
        return run_check_end_vertex(args)
    if args.command == "generate-chordal":
        return run_generate_chordal(args)
    if args.command == "benchmark":
        return run_benchmark(args)
    parser.error(f"Unknown command: {args.command}")
    return 2
