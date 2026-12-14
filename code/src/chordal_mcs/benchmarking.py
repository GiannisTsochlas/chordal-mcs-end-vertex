from __future__ import annotations

import csv
import json
import platform
import statistics
import sys
import time
import tracemalloc
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from .baselines_2022 import solve_mcs_end_vertex_2022
from .baselines_exact import exact_end_vertices
from .baselines_reference import plain_target_sweep, reference_anchor_sweep
from .bonus import init_bonus
from .end_vertex import solve_mcs_end_vertex
from .evaluation_families import generate_family_instance
from .external_cases import ExternalCase, load_external_cases
from .graph import Graph, Vertex, vertex_sort_key
from .search import maximum_cardinality_search, mcs_ultra, validate_mcs_ordering

DEFAULT_FAMILIES = (
    "path",
    "complete",
    "split",
    "clique_chain",
    "random_sparse",
    "random_dense",
    "disconnected_mixed",
)


@dataclass(frozen=True)
class BenchmarkRecord:
    n: int
    mean_m: float
    mean_n_plus_m: float
    repetitions: int
    mean_mcs_ms: float
    median_mcs_ms: float
    std_mcs_ms: float
    mean_bonus_ms: float
    median_bonus_ms: float
    std_bonus_ms: float
    mean_ultra_ms: float
    median_ultra_ms: float
    std_ultra_ms: float
    mean_validation_ms: float
    median_validation_ms: float
    std_validation_ms: float
    mean_total_ms: float
    median_total_ms: float
    std_total_ms: float
    mean_peak_kib: float
    mean_ms_per_unit: float


@dataclass(frozen=True)
class FamilyComparisonRecord:
    family: str
    n: int
    mean_m: float
    target_kind: str
    repetitions: int
    decision_rate: float
    mean_runtime_ms: float
    median_runtime_ms: float
    std_runtime_ms: float
    mean_peak_kib: float


@dataclass(frozen=True)
class BaselineComparisonRecord:
    family: str
    n: int
    mean_m: float
    target_kind: str
    solver_name: str
    repetitions: int
    success_rate: float
    mean_runtime_ms: float
    median_runtime_ms: float
    std_runtime_ms: float
    mean_peak_kib: float


@dataclass(frozen=True)
class CorrectnessRecord:
    family: str
    n: int
    seed: int
    target: str
    target_kind: str
    is_simplicial: bool
    exact_decision: bool
    solver_2026_decision: bool
    baseline_2022_decision: bool
    plain_min_decision: bool
    plain_max_decision: bool
    reference_late_decision: bool
    reference_early_decision: bool


@dataclass(frozen=True)
class CorrectnessSummaryRecord:
    solver_name: str
    total_cases: int
    agreement_rate: float
    positive_recall: float
    negative_specificity: float


@dataclass(frozen=True)
class CorrectnessTargetSummaryRecord:
    solver_name: str
    solver_label: str
    target_kind: str
    target_label: str
    total_cases: int
    agreement_rate: float
    decision_rate: float


@dataclass(frozen=True)
class BaselineSpeedupRecord:
    family: str
    n: int
    solver_name: str
    target_kind: str
    mean_runtime_ms: float
    relative_to_mcs_ultra: float


@dataclass(frozen=True)
class FamilyTargetSummaryRecord:
    family: str
    n: int
    positive_runtime_ms: float
    negative_runtime_ms: float
    positive_decision_rate: float
    negative_decision_rate: float


@dataclass(frozen=True)
class ExternalCaseSummaryRecord:
    track: str
    case_id: str
    case_label: str
    source_name: str
    n: int
    m: int
    target: str
    target_kind: str
    target_label: str
    solver_2026_decision: bool
    baseline_2022_decision: bool
    reference_late_decision: bool
    solver_2026_runtime_ms: float
    baseline_2022_runtime_ms: float
    reference_late_runtime_ms: float


@dataclass(frozen=True)
class ExternalTransformationRecord:
    track: str
    case_id: str
    case_label: str
    source_name: str
    input_path: str
    source_kind: str
    n: int
    source_size: int
    pre_chordal_kind: str
    pre_chordal_m: int
    derived_m: int
    preprocessing_edges_added: int
    completion_edges_added: int
    completion_heuristic: str
    chordal_input_origin: str
    chordal_verified: bool
    provenance: str


@dataclass(frozen=True)
class ExternalTrackSummaryRecord:
    track: str
    track_label: str
    chordal_input_origin: str
    case_count: int
    n_range: str
    mean_pre_chordal_m: float
    mean_derived_m: float
    mean_preprocessing_edges_added: float
    mean_completion_edges_added: float
    positive_runtime_ms: float
    negative_runtime_ms: float


@dataclass(frozen=True)
class TimedDecision:
    decision: bool
    runtime_ms: float
    peak_kib: float


def _series_stats(values: Iterable[float]) -> tuple[float, float, float]:
    numbers = tuple(values)
    if not numbers:
        return (0.0, 0.0, 0.0)
    if len(numbers) == 1:
        return (numbers[0], numbers[0], 0.0)
    return (
        statistics.mean(numbers),
        statistics.median(numbers),
        statistics.stdev(numbers),
    )


def _write_dataclass_csv(records: Iterable[object], output_path: str | Path) -> None:
    records = tuple(records)
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if not records:
        return

    fieldnames = [field.name for field in fields(records[0])]
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(getattr(record, "__dict__"))


def _solver_display_name(solver_name: str) -> str:
    return {
        "solver_2026": "solver-2026",
        "mcs_ultra_2026": "solver-2026",
        "baseline_2022": "baseline-2022",
        "mcs_plus_2022": "baseline-2022",
        "plain_min": "plain-min",
        "plain_max": "plain-max",
        "plain_target_min_label": "plain-min",
        "plain_target_max_label": "plain-max",
        "reference_late": "reference-late",
        "reference_early": "reference-early",
        "reference_anchor_late": "reference-anchor-late",
        "reference_anchor_early": "reference-anchor-early",
    }.get(solver_name, solver_name.replace("_", "-"))


def _target_display_name(target_kind: str) -> str:
    return {
        "positive_end_vertex": "positive-end-vertex",
        "negative_simplicial": "negative-simplicial",
        "negative_non_simplicial": "negative-non-simplicial",
        "negative_non_end_vertex": "negative-non-end-vertex",
    }.get(target_kind, target_kind.replace("_", "-"))


def _family_display_name(family: str) -> str:
    return {
        "clique_chain": "clique-chain",
        "random_sparse": "rand-sparse",
        "random_dense": "rand-dense",
        "disconnected_mixed": "disconnected",
    }.get(family, family)


def _external_track_display_name(track: str, chordal_input_origin: str) -> str:
    labels = {
        "bn": "BN-derived",
        "sparse": "Sparse-derived",
        "interval": "Interval-native",
    }
    if track in labels:
        return labels[track]
    suffix = "native" if chordal_input_origin == "native" else "derived"
    return f"{track}-{suffix}"


def _baseline_solver_specs() -> tuple[tuple[str, Callable[[Graph, Vertex], bool]], ...]:
    return (
        (
            "mcs_ultra_2026",
            lambda graph, target: solve_mcs_end_vertex(graph, target).is_end_vertex,
        ),
        (
            "mcs_plus_2022",
            lambda graph, target: solve_mcs_end_vertex_2022(graph, target).is_end_vertex,
        ),
        (
            "plain_target_min_label",
            lambda graph, target: _search_result_decision(
                graph,
                target,
                plain_target_sweep(graph, target, prefer_max_label=False).ordering,
            ),
        ),
        (
            "plain_target_max_label",
            lambda graph, target: _search_result_decision(
                graph,
                target,
                plain_target_sweep(graph, target, prefer_max_label=True).ordering,
            ),
        ),
        (
            "reference_anchor_late",
            lambda graph, target: _search_result_decision(
                graph,
                target,
                reference_anchor_sweep(graph, target, prefer_later=True).ordering,
            ),
        ),
        (
            "reference_anchor_early",
            lambda graph, target: _search_result_decision(
                graph,
                target,
                reference_anchor_sweep(graph, target, prefer_later=False).ordering,
            ),
        ),
    )


def _measure_decision(decider: Callable[[Graph, Vertex], bool], graph: Graph, target: Vertex) -> TimedDecision:
    tracemalloc.start()
    start = time.perf_counter()
    decision = decider(graph, target)
    runtime_ms = (time.perf_counter() - start) * 1_000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return TimedDecision(decision=decision, runtime_ms=runtime_ms, peak_kib=peak_bytes / 1024.0)


def _search_result_decision(graph: Graph, target: Vertex, ordering: tuple[Vertex, ...]) -> bool:
    return bool(ordering) and ordering[-1] == target and validate_mcs_ordering(graph, ordering)


def _positive_target(graph: Graph) -> Vertex:
    target = maximum_cardinality_search(graph).end_vertex
    if target is None:
        raise AssertionError("Unexpected empty graph in benchmark.")
    return target


def _benchmark_targets(graph: Graph, *, exact_threshold: int = 8) -> tuple[tuple[str, Vertex], ...]:
    targets: list[tuple[str, Vertex]] = [("positive_end_vertex", _positive_target(graph))]

    if graph.order <= exact_threshold:
        positives = exact_end_vertices(graph)
        simplicial_negative = [vertex for vertex in graph.vertices if graph.is_simplicial(vertex) and vertex not in positives]
        if simplicial_negative:
            targets.append(("negative_simplicial", simplicial_negative[0]))

        non_simplicial_negative = [
            vertex for vertex in graph.vertices if vertex not in positives and not graph.is_simplicial(vertex)
        ]
        if non_simplicial_negative:
            targets.append(("negative_non_simplicial", non_simplicial_negative[0]))
            return tuple(targets)

        general_negative = [vertex for vertex in graph.vertices if vertex not in positives]
        if general_negative:
            targets.append(("negative_non_end_vertex", general_negative[0]))
            return tuple(targets)

    non_simplicial = [vertex for vertex in graph.vertices if not graph.is_simplicial(vertex)]
    if non_simplicial:
        targets.append(("negative_non_simplicial", non_simplicial[0]))
    return tuple(targets)


def _negative_target(graph: Graph, *, exact_threshold: int = 8) -> tuple[str, Vertex] | None:
    for target_kind, vertex in _benchmark_targets(graph, exact_threshold=exact_threshold):
        if target_kind.startswith("negative"):
            return (target_kind, vertex)
    return None


def _mean_timed_decision(decider: Callable[[Graph, Vertex], bool], graph: Graph, target: Vertex, repetitions: int) -> TimedDecision:
    samples = tuple(_measure_decision(decider, graph, target) for _ in range(repetitions))
    mean_runtime, _, _ = _series_stats(sample.runtime_ms for sample in samples)
    mean_peak_kib = statistics.mean(sample.peak_kib for sample in samples)
    decision = all(sample.decision for sample in samples)
    return TimedDecision(decision=decision, runtime_ms=mean_runtime, peak_kib=mean_peak_kib)


def benchmark_positive_target(graph: Graph, target: Vertex) -> dict[str, float]:
    """Collect stage timings for a known positive end-vertex instance."""

    tracemalloc.start()

    mcs_start = time.perf_counter()
    initial = maximum_cardinality_search(graph, start=target)
    mcs_elapsed = (time.perf_counter() - mcs_start) * 1_000.0

    bonus_start = time.perf_counter()
    bonus = init_bonus(graph, target, initial.ordering)
    bonus_elapsed = (time.perf_counter() - bonus_start) * 1_000.0

    ultra_start = time.perf_counter()
    ultra = mcs_ultra(graph, bonus)
    ultra_elapsed = (time.perf_counter() - ultra_start) * 1_000.0

    validation_start = time.perf_counter()
    is_valid = validate_mcs_ordering(graph, ultra.ordering)
    validation_elapsed = (time.perf_counter() - validation_start) * 1_000.0

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    if not is_valid or ultra.ordering[-1] != target:
        raise AssertionError("Benchmark instance failed the positive-target expectation.")

    total_elapsed = mcs_elapsed + bonus_elapsed + ultra_elapsed + validation_elapsed
    return {
        "m": float(graph.size),
        "n_plus_m": float(graph.order + graph.size),
        "mcs_ms": mcs_elapsed,
        "bonus_ms": bonus_elapsed,
        "ultra_ms": ultra_elapsed,
        "validation_ms": validation_elapsed,
        "total_ms": total_elapsed,
        "peak_kib": peak_bytes / 1024.0,
    }


def run_runtime_scaling(
    vertex_counts: Iterable[int],
    *,
    repetitions: int = 5,
    base_seed: int = 0,
    family: str = "random_sparse",
) -> list[BenchmarkRecord]:
    """Run the positive-target scaling experiment for the main 2026 solver."""

    records: list[BenchmarkRecord] = []
    for offset, vertex_count in enumerate(vertex_counts):
        samples: list[dict[str, float]] = []
        for repetition in range(repetitions):
            seed = base_seed + offset * 101 + repetition
            graph = generate_family_instance(family, vertex_count, seed=seed).graph
            target = _positive_target(graph)
            samples.append(benchmark_positive_target(graph, target))

        mean_m = statistics.mean(sample["m"] for sample in samples)
        mean_n_plus_m = statistics.mean(sample["n_plus_m"] for sample in samples)
        mean_total_ms, median_total_ms, std_total_ms = _series_stats(sample["total_ms"] for sample in samples)
        mean_mcs_ms, median_mcs_ms, std_mcs_ms = _series_stats(sample["mcs_ms"] for sample in samples)
        mean_bonus_ms, median_bonus_ms, std_bonus_ms = _series_stats(sample["bonus_ms"] for sample in samples)
        mean_ultra_ms, median_ultra_ms, std_ultra_ms = _series_stats(sample["ultra_ms"] for sample in samples)
        mean_validation_ms, median_validation_ms, std_validation_ms = _series_stats(
            sample["validation_ms"] for sample in samples
        )
        mean_peak_kib = statistics.mean(sample["peak_kib"] for sample in samples)

        records.append(
            BenchmarkRecord(
                n=vertex_count,
                mean_m=mean_m,
                mean_n_plus_m=mean_n_plus_m,
                repetitions=repetitions,
                mean_mcs_ms=mean_mcs_ms,
                median_mcs_ms=median_mcs_ms,
                std_mcs_ms=std_mcs_ms,
                mean_bonus_ms=mean_bonus_ms,
                median_bonus_ms=median_bonus_ms,
                std_bonus_ms=std_bonus_ms,
                mean_ultra_ms=mean_ultra_ms,
                median_ultra_ms=median_ultra_ms,
                std_ultra_ms=std_ultra_ms,
                mean_validation_ms=mean_validation_ms,
                median_validation_ms=median_validation_ms,
                std_validation_ms=std_validation_ms,
                mean_total_ms=mean_total_ms,
                median_total_ms=median_total_ms,
                std_total_ms=std_total_ms,
                mean_peak_kib=mean_peak_kib,
                mean_ms_per_unit=mean_total_ms / mean_n_plus_m,
            )
        )
    return records


def write_runtime_scaling_csv(records: Iterable[BenchmarkRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def write_runtime_breakdown_csv(records: Iterable[BenchmarkRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def run_family_comparison(
    *,
    families: Iterable[str] = DEFAULT_FAMILIES,
    vertex_counts: Iterable[int] = (16, 32, 64, 128),
    repetitions: int = 4,
    base_seed: int = 0,
) -> list[FamilyComparisonRecord]:
    """Measure the 2026 solver across graph families and target classes."""

    records: list[FamilyComparisonRecord] = []
    for family in families:
        for size_offset, vertex_count in enumerate(vertex_counts):
            target_samples: dict[str, list[TimedDecision]] = {}
            edge_counts: list[int] = []
            for repetition in range(repetitions):
                seed = base_seed + size_offset * 313 + repetition
                graph = generate_family_instance(family, vertex_count, seed=seed).graph
                edge_counts.append(graph.size)

                for target_kind, vertex in _benchmark_targets(graph):
                    timed_target = _measure_decision(
                        lambda current_graph, current_target: solve_mcs_end_vertex(current_graph, current_target).is_end_vertex,
                        graph,
                        vertex,
                    )
                    target_samples.setdefault(target_kind, []).append(timed_target)

            mean_m = statistics.mean(edge_counts)
            for target_kind, samples in target_samples.items():
                mean_runtime, median_runtime, std_runtime = _series_stats(sample.runtime_ms for sample in samples)
                records.append(
                    FamilyComparisonRecord(
                        family=family,
                        n=vertex_count,
                        mean_m=mean_m,
                        target_kind=target_kind,
                        repetitions=len(samples),
                        decision_rate=statistics.mean(1.0 if sample.decision else 0.0 for sample in samples),
                        mean_runtime_ms=mean_runtime,
                        median_runtime_ms=median_runtime,
                        std_runtime_ms=std_runtime,
                        mean_peak_kib=statistics.mean(sample.peak_kib for sample in samples),
                    )
                )
    return records


def write_family_comparison_csv(records: Iterable[FamilyComparisonRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def run_baseline_comparison(
    *,
    families: Iterable[str] = ("path", "split", "clique_chain", "random_sparse"),
    vertex_counts: Iterable[int] = (16, 32, 64, 128),
    repetitions: int = 3,
    base_seed: int = 0,
) -> list[BaselineComparisonRecord]:
    """Compare the 2026 solver against 2022-style and pragmatic baselines."""

    solver_specs = _baseline_solver_specs()

    records: list[BaselineComparisonRecord] = []
    for family in families:
        for size_offset, vertex_count in enumerate(vertex_counts):
            per_solver_samples: dict[tuple[str, str], list[TimedDecision]] = {}
            edge_counts: list[int] = []

            for repetition in range(repetitions):
                seed = base_seed + size_offset * 419 + repetition
                graph = generate_family_instance(family, vertex_count, seed=seed).graph
                edge_counts.append(graph.size)

                for target_kind, target in _benchmark_targets(graph):
                    for solver_name, decider in solver_specs:
                        timed = _measure_decision(decider, graph, target)
                        per_solver_samples.setdefault((target_kind, solver_name), []).append(timed)

            mean_m = statistics.mean(edge_counts)
            for (target_kind, solver_name), samples in per_solver_samples.items():
                mean_runtime, median_runtime, std_runtime = _series_stats(sample.runtime_ms for sample in samples)
                records.append(
                    BaselineComparisonRecord(
                        family=family,
                        n=vertex_count,
                        mean_m=mean_m,
                        target_kind=target_kind,
                        solver_name=solver_name,
                        repetitions=len(samples),
                        success_rate=statistics.mean(1.0 if sample.decision else 0.0 for sample in samples),
                        mean_runtime_ms=mean_runtime,
                        median_runtime_ms=median_runtime,
                        std_runtime_ms=std_runtime,
                        mean_peak_kib=statistics.mean(sample.peak_kib for sample in samples),
                    )
                )
    return records


def write_baseline_comparison_csv(records: Iterable[BaselineComparisonRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def run_correctness_matrix(
    *,
    families: Iterable[str] = DEFAULT_FAMILIES,
    vertex_counts: Iterable[int] = (6, 8),
    seeds: Iterable[int] = (0, 1, 2),
) -> list[CorrectnessRecord]:
    """Build an exact-vs-approximate correctness matrix on small instances."""

    records: list[CorrectnessRecord] = []
    for family in families:
        for vertex_count in vertex_counts:
            for seed in seeds:
                graph = generate_family_instance(family, vertex_count, seed=seed).graph
                exact = exact_end_vertices(graph)
                for target in graph.vertices:
                    exact_decision = target in exact
                    if exact_decision:
                        target_kind = "positive_end_vertex"
                    elif graph.is_simplicial(target):
                        target_kind = "negative_simplicial"
                    else:
                        target_kind = "negative_non_simplicial"

                    records.append(
                        CorrectnessRecord(
                            family=family,
                            n=vertex_count,
                            seed=seed,
                            target=str(target),
                            target_kind=target_kind,
                            is_simplicial=graph.is_simplicial(target),
                            exact_decision=exact_decision,
                            solver_2026_decision=solve_mcs_end_vertex(graph, target).is_end_vertex,
                            baseline_2022_decision=solve_mcs_end_vertex_2022(graph, target).is_end_vertex,
                            plain_min_decision=_search_result_decision(
                                graph,
                                target,
                                plain_target_sweep(graph, target, prefer_max_label=False).ordering,
                            ),
                            plain_max_decision=_search_result_decision(
                                graph,
                                target,
                                plain_target_sweep(graph, target, prefer_max_label=True).ordering,
                            ),
                            reference_late_decision=_search_result_decision(
                                graph,
                                target,
                                reference_anchor_sweep(graph, target, prefer_later=True).ordering,
                            ),
                            reference_early_decision=_search_result_decision(
                                graph,
                                target,
                                reference_anchor_sweep(graph, target, prefer_later=False).ordering,
                            ),
                        )
                    )
    return records


def write_correctness_matrix_csv(records: Iterable[CorrectnessRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def _correctness_solver_getters() -> tuple[tuple[str, Callable[[CorrectnessRecord], bool]], ...]:
    return (
        ("solver_2026", lambda record: record.solver_2026_decision),
        ("baseline_2022", lambda record: record.baseline_2022_decision),
        ("plain_min", lambda record: record.plain_min_decision),
        ("plain_max", lambda record: record.plain_max_decision),
        ("reference_late", lambda record: record.reference_late_decision),
        ("reference_early", lambda record: record.reference_early_decision),
    )


def summarize_correctness(records: Iterable[CorrectnessRecord]) -> list[CorrectnessSummaryRecord]:
    records = tuple(records)
    summaries: list[CorrectnessSummaryRecord] = []
    positives = [record for record in records if record.exact_decision]
    negatives = [record for record in records if not record.exact_decision]
    for solver_name, getter in _correctness_solver_getters():
        total_cases = len(records)
        agreement_rate = statistics.mean(1.0 if getter(record) == record.exact_decision else 0.0 for record in records)
        positive_recall = statistics.mean(1.0 if getter(record) else 0.0 for record in positives) if positives else 0.0
        negative_specificity = (
            statistics.mean(1.0 if not getter(record) else 0.0 for record in negatives) if negatives else 0.0
        )
        summaries.append(
            CorrectnessSummaryRecord(
                solver_name=solver_name,
                total_cases=total_cases,
                agreement_rate=agreement_rate,
                positive_recall=positive_recall,
                negative_specificity=negative_specificity,
            )
        )
    return summaries


def write_correctness_summary_csv(records: Iterable[CorrectnessSummaryRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def summarize_correctness_by_target(records: Iterable[CorrectnessRecord]) -> list[CorrectnessTargetSummaryRecord]:
    records = tuple(records)
    summaries: list[CorrectnessTargetSummaryRecord] = []
    for solver_name, getter in _correctness_solver_getters():
        for target_kind in ("positive_end_vertex", "negative_simplicial", "negative_non_simplicial"):
            bucket = [record for record in records if record.target_kind == target_kind]
            if not bucket:
                continue
            summaries.append(
                CorrectnessTargetSummaryRecord(
                    solver_name=solver_name,
                    solver_label=_solver_display_name(solver_name),
                    target_kind=target_kind,
                    target_label=_target_display_name(target_kind),
                    total_cases=len(bucket),
                    agreement_rate=statistics.mean(
                        1.0 if getter(record) == record.exact_decision else 0.0 for record in bucket
                    ),
                    decision_rate=statistics.mean(1.0 if getter(record) else 0.0 for record in bucket),
                )
            )
    return summaries


def write_correctness_target_summary_csv(
    records: Iterable[CorrectnessTargetSummaryRecord],
    output_path: str | Path,
) -> None:
    _write_dataclass_csv(records, output_path)


def summarize_baseline_speedups(records: Iterable[BaselineComparisonRecord]) -> list[BaselineSpeedupRecord]:
    grouped: dict[tuple[str, int, str], dict[str, BaselineComparisonRecord]] = {}
    for record in records:
        if record.target_kind != "positive_end_vertex":
            continue
        grouped.setdefault((record.family, record.n, record.target_kind), {})[record.solver_name] = record

    summaries: list[BaselineSpeedupRecord] = []
    for (family, n, target_kind), group in grouped.items():
        anchor = group.get("mcs_ultra_2026")
        if anchor is None or anchor.mean_runtime_ms == 0:
            continue
        for solver_name, record in group.items():
            summaries.append(
                BaselineSpeedupRecord(
                    family=family,
                    n=n,
                    solver_name=solver_name,
                    target_kind=target_kind,
                    mean_runtime_ms=record.mean_runtime_ms,
                    relative_to_mcs_ultra=record.mean_runtime_ms / anchor.mean_runtime_ms,
                )
            )
    return summaries


def write_baseline_speedup_csv(records: Iterable[BaselineSpeedupRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def summarize_family_targets(records: Iterable[FamilyComparisonRecord]) -> list[FamilyTargetSummaryRecord]:
    grouped: dict[tuple[str, int], dict[str, FamilyComparisonRecord]] = {}
    for record in records:
        grouped.setdefault((record.family, record.n), {})[record.target_kind] = record

    summaries: list[FamilyTargetSummaryRecord] = []
    for (family, n), group in grouped.items():
        positive = group.get("positive_end_vertex")
        negative = next(
            (candidate for kind, candidate in group.items() if kind.startswith("negative")),
            None,
        )
        if positive is None or negative is None:
            continue
        summaries.append(
            FamilyTargetSummaryRecord(
                family=family,
                n=n,
                positive_runtime_ms=positive.mean_runtime_ms,
                negative_runtime_ms=negative.mean_runtime_ms,
                positive_decision_rate=positive.decision_rate,
                negative_decision_rate=negative.decision_rate,
            )
        )
    return summaries


def write_family_target_summary_csv(records: Iterable[FamilyTargetSummaryRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def _write_rows_csv(fieldnames: Iterable[str], rows: Iterable[dict[str, object]], output_path: str | Path) -> None:
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=tuple(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_correctness_summary_display_csv(records: Iterable[CorrectnessSummaryRecord], output_path: str | Path) -> None:
    rows = (
        {
            "solver": _solver_display_name(record.solver_name),
            "agreement_rate": record.agreement_rate,
            "positive_recall": record.positive_recall,
            "negative_specificity": record.negative_specificity,
        }
        for record in records
    )
    _write_rows_csv(
        ("solver", "agreement_rate", "positive_recall", "negative_specificity"),
        rows,
        output_path,
    )


def write_baseline_speedup_random_sparse_csv(
    records: Iterable[BaselineSpeedupRecord],
    output_path: str | Path,
) -> None:
    filtered = [record for record in records if record.family == "random_sparse"]
    grouped: dict[int, dict[str, float]] = {}
    for record in filtered:
        grouped.setdefault(record.n, {"n": float(record.n)})[record.solver_name] = record.relative_to_mcs_ultra

    solver_columns = ("mcs_ultra_2026", "mcs_plus_2022", "reference_anchor_late", "plain_target_max_label")
    rows = []
    for n in sorted(grouped):
        row: dict[str, object] = {"n": n}
        for solver_name in solver_columns:
            row[solver_name] = grouped[n].get(solver_name, "")
        rows.append(row)

    _write_rows_csv(("n", *solver_columns), rows, output_path)


def write_family_target_slice_csv(
    records: Iterable[FamilyTargetSummaryRecord],
    output_path: str | Path,
    *,
    n: int,
    display_labels: bool,
) -> None:
    rows = []
    for record in sorted((record for record in records if record.n == n), key=lambda item: item.family):
        rows.append(
            {
                "family": _family_display_name(record.family) if display_labels else record.family,
                "positive_runtime_ms": record.positive_runtime_ms,
                "negative_runtime_ms": record.negative_runtime_ms,
            }
        )
    _write_rows_csv(("family", "positive_runtime_ms", "negative_runtime_ms"), rows, output_path)


def run_external_case_studies(
    *,
    cases: Iterable[ExternalCase] | None = None,
    repetitions: int = 3,
) -> tuple[list[ExternalCaseSummaryRecord], list[ExternalTransformationRecord]]:
    loaded_cases = tuple(load_external_cases() if cases is None else cases)
    summary_records: list[ExternalCaseSummaryRecord] = []
    transformation_records: list[ExternalTransformationRecord] = []

    for case in loaded_cases:
        transformation_records.append(
            ExternalTransformationRecord(
                track=case.track,
                case_id=case.case_id,
                case_label=case.case_label,
                source_name=case.source_name,
                input_path=case.input_path,
                source_kind=case.source_kind,
                n=case.graph.order,
                source_size=case.source_size,
                pre_chordal_kind=case.pre_chordal_kind,
                pre_chordal_m=case.pre_chordal_graph.size,
                derived_m=case.graph.size,
                preprocessing_edges_added=case.preprocessing_edges_added,
                completion_edges_added=case.completion_edges_added,
                completion_heuristic=case.completion_heuristic,
                chordal_input_origin=case.chordal_input_origin,
                chordal_verified=case.chordal_verified,
                provenance=case.provenance,
            )
        )

        for target_kind, target in _benchmark_targets(case.graph):
            solver_2026 = _mean_timed_decision(
                lambda graph, current_target: solve_mcs_end_vertex(graph, current_target).is_end_vertex,
                case.graph,
                target,
                repetitions,
            )
            baseline_2022 = _mean_timed_decision(
                lambda graph, current_target: solve_mcs_end_vertex_2022(graph, current_target).is_end_vertex,
                case.graph,
                target,
                repetitions,
            )
            reference_late = _mean_timed_decision(
                lambda graph, current_target: _search_result_decision(
                    graph,
                    current_target,
                    reference_anchor_sweep(graph, current_target, prefer_later=True).ordering,
                ),
                case.graph,
                target,
                repetitions,
            )
            summary_records.append(
                ExternalCaseSummaryRecord(
                    track=case.track,
                    case_id=case.case_id,
                    case_label=case.case_label,
                    source_name=case.source_name,
                    n=case.graph.order,
                    m=case.graph.size,
                    target=str(target),
                    target_kind=target_kind,
                    target_label=_target_display_name(target_kind),
                    solver_2026_decision=solver_2026.decision,
                    baseline_2022_decision=baseline_2022.decision,
                    reference_late_decision=reference_late.decision,
                    solver_2026_runtime_ms=solver_2026.runtime_ms,
                    baseline_2022_runtime_ms=baseline_2022.runtime_ms,
                    reference_late_runtime_ms=reference_late.runtime_ms,
                )
            )

    return (summary_records, transformation_records)


def write_external_case_summary_csv(records: Iterable[ExternalCaseSummaryRecord], output_path: str | Path) -> None:
    _write_dataclass_csv(records, output_path)


def write_external_transformation_summary_csv(
    records: Iterable[ExternalTransformationRecord],
    output_path: str | Path,
) -> None:
    _write_dataclass_csv(records, output_path)


def summarize_external_tracks(
    case_records: Iterable[ExternalCaseSummaryRecord],
    transformation_records: Iterable[ExternalTransformationRecord],
) -> list[ExternalTrackSummaryRecord]:
    cases = tuple(case_records)
    transforms = tuple(transformation_records)
    summaries: list[ExternalTrackSummaryRecord] = []

    for track in sorted({record.track for record in transforms}):
        track_transforms = [record for record in transforms if record.track == track]
        track_cases = [record for record in cases if record.track == track]
        if not track_transforms or not track_cases:
            continue

        positive_cases = [record for record in track_cases if record.target_kind == "positive_end_vertex"]
        negative_cases = [record for record in track_cases if record.target_kind.startswith("negative")]
        chordal_input_origin = track_transforms[0].chordal_input_origin
        n_values = [record.n for record in track_transforms]
        summaries.append(
            ExternalTrackSummaryRecord(
                track=track,
                track_label=_external_track_display_name(track, chordal_input_origin),
                chordal_input_origin=chordal_input_origin,
                case_count=len(track_transforms),
                n_range=f"{min(n_values)}-{max(n_values)}",
                mean_pre_chordal_m=statistics.mean(record.pre_chordal_m for record in track_transforms),
                mean_derived_m=statistics.mean(record.derived_m for record in track_transforms),
                mean_preprocessing_edges_added=statistics.mean(
                    record.preprocessing_edges_added for record in track_transforms
                ),
                mean_completion_edges_added=statistics.mean(record.completion_edges_added for record in track_transforms),
                positive_runtime_ms=statistics.mean(record.solver_2026_runtime_ms for record in positive_cases)
                if positive_cases
                else 0.0,
                negative_runtime_ms=statistics.mean(record.solver_2026_runtime_ms for record in negative_cases)
                if negative_cases
                else 0.0,
            )
        )

    return summaries


def write_external_track_summary_csv(
    records: Iterable[ExternalTrackSummaryRecord],
    output_path: str | Path,
) -> None:
    _write_dataclass_csv(records, output_path)


def write_environment_metadata(output_path: str | Path, *, config: dict[str, object]) -> None:
    target_path = Path(output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "config": config,
    }
    target_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_research_evaluation(
    *,
    output_dir: str | Path,
    scaling_sizes: Iterable[int] = (32, 64, 128, 256, 512, 1024, 2048),
    family_sizes: Iterable[int] = (16, 32, 64, 128),
    correctness_sizes: Iterable[int] = (6, 8),
    repetitions: int = 5,
    baseline_repetitions: int = 3,
    base_seed: int = 0,
) -> dict[str, Path]:
    """Run the full research-grade evaluation suite and write all artifacts."""

    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    scaling_records = run_runtime_scaling(scaling_sizes, repetitions=repetitions, base_seed=base_seed)
    runtime_scaling_path = output_root / "runtime_scaling.csv"
    runtime_breakdown_path = output_root / "runtime_breakdown.csv"
    write_runtime_scaling_csv(scaling_records, runtime_scaling_path)
    write_runtime_breakdown_csv(scaling_records, runtime_breakdown_path)

    family_records = run_family_comparison(
        vertex_counts=family_sizes,
        repetitions=repetitions,
        base_seed=base_seed,
    )
    family_comparison_path = output_root / "family_comparison.csv"
    write_family_comparison_csv(family_records, family_comparison_path)

    baseline_records = run_baseline_comparison(
        vertex_counts=family_sizes,
        repetitions=baseline_repetitions,
        base_seed=base_seed,
    )
    baseline_comparison_path = output_root / "baseline_comparison.csv"
    write_baseline_comparison_csv(baseline_records, baseline_comparison_path)

    correctness_records = run_correctness_matrix(
        vertex_counts=correctness_sizes,
        seeds=tuple(range(min(repetitions, 4))),
    )
    correctness_summaries = summarize_correctness(correctness_records)
    correctness_target_summaries = summarize_correctness_by_target(correctness_records)
    correctness_matrix_path = output_root / "correctness_matrix.csv"
    write_correctness_matrix_csv(correctness_records, correctness_matrix_path)
    correctness_summary_path = output_root / "correctness_summary.csv"
    write_correctness_summary_csv(correctness_summaries, correctness_summary_path)
    correctness_target_summary_path = output_root / "correctness_target_summary.csv"
    write_correctness_target_summary_csv(correctness_target_summaries, correctness_target_summary_path)
    correctness_summary_display_path = output_root / "correctness_summary_display.csv"
    write_correctness_summary_display_csv(correctness_summaries, correctness_summary_display_path)

    baseline_speedup_summaries = summarize_baseline_speedups(baseline_records)
    baseline_speedup_path = output_root / "baseline_speedup_summary.csv"
    write_baseline_speedup_csv(baseline_speedup_summaries, baseline_speedup_path)
    baseline_speedup_random_sparse_path = output_root / "baseline_speedup_random_sparse.csv"
    write_baseline_speedup_random_sparse_csv(baseline_speedup_summaries, baseline_speedup_random_sparse_path)

    family_target_summaries = summarize_family_targets(family_records)
    family_target_summary_path = output_root / "family_target_summary.csv"
    write_family_target_summary_csv(family_target_summaries, family_target_summary_path)
    family_target_128_path = output_root / "family_target_128.csv"
    family_target_128_display_path = output_root / "family_target_128_display.csv"
    write_family_target_slice_csv(family_target_summaries, family_target_128_path, n=128, display_labels=False)
    write_family_target_slice_csv(family_target_summaries, family_target_128_display_path, n=128, display_labels=True)

    external_case_records, external_transformation_records = run_external_case_studies(
        repetitions=max(1, min(baseline_repetitions, 3))
    )
    external_case_summary_path = output_root / "external_case_summary.csv"
    external_transformation_summary_path = output_root / "external_transformation_summary.csv"
    external_track_summary_path = output_root / "external_track_summary.csv"
    write_external_case_summary_csv(external_case_records, external_case_summary_path)
    write_external_transformation_summary_csv(external_transformation_records, external_transformation_summary_path)
    write_external_track_summary_csv(
        summarize_external_tracks(external_case_records, external_transformation_records),
        external_track_summary_path,
    )

    environment_path = output_root / "environment.json"
    write_environment_metadata(
        environment_path,
        config={
            "scaling_sizes": list(scaling_sizes),
            "family_sizes": list(family_sizes),
            "correctness_sizes": list(correctness_sizes),
            "repetitions": repetitions,
            "baseline_repetitions": baseline_repetitions,
            "base_seed": base_seed,
            "families": list(DEFAULT_FAMILIES),
            "external_case_ids": [case.case_id for case in load_external_cases()],
        },
    )

    return {
        "runtime_scaling": runtime_scaling_path,
        "runtime_breakdown": runtime_breakdown_path,
        "family_comparison": family_comparison_path,
        "baseline_comparison": baseline_comparison_path,
        "correctness_matrix": correctness_matrix_path,
        "correctness_summary": correctness_summary_path,
        "correctness_target_summary": correctness_target_summary_path,
        "correctness_summary_display": correctness_summary_display_path,
        "baseline_speedup_summary": baseline_speedup_path,
        "baseline_speedup_random_sparse": baseline_speedup_random_sparse_path,
        "family_target_summary": family_target_summary_path,
        "family_target_128": family_target_128_path,
        "family_target_128_display": family_target_128_display_path,
        "external_case_summary": external_case_summary_path,
        "external_transformation_summary": external_transformation_summary_path,
        "external_track_summary": external_track_summary_path,
        "environment": environment_path,
    }
