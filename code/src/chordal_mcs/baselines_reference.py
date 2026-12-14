from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

from .graph import Graph, Vertex, vertex_sort_key
from .search import SearchResult, maximum_cardinality_search, validate_mcs_ordering

PriorityKey = Callable[[Vertex], tuple[int, str, str]]


@dataclass(frozen=True)
class ReferenceAblationResult:
    """Outcome of a pragmatic, non-theorem baseline run."""

    name: str
    ordering: tuple[Vertex, ...]
    ends_at_target: bool
    is_valid_mcs: bool


def _positions(ordering: tuple[Vertex, ...]) -> dict[Vertex, int]:
    return {vertex: index for index, vertex in enumerate(ordering)}


def _normalize_bonus(graph: Graph, bonus: Mapping[Vertex, int] | None) -> dict[Vertex, int]:
    normalized = {vertex: 0 for vertex in graph.vertices}
    if bonus is None:
        return normalized
    for vertex, score in bonus.items():
        normalized[vertex] = score
    return normalized


def _stable_priority(index: int, vertex: Vertex) -> tuple[int, str, str]:
    type_name, text = vertex_sort_key(vertex)
    return (index, type_name, text)


def priority_scored_search(
    graph: Graph,
    *,
    start: Vertex | None = None,
    bonus: Mapping[Vertex, int] | None = None,
    priority_key: PriorityKey | None = None,
) -> SearchResult:
    """Run an MCS-like search with deterministic priority inside score ties.

    This helper is intentionally simpler than the bucket-based core solver. It
    exists for ablation studies and pragmatic baselines where deterministic
    tie-breaking matters more than asymptotic optimality.
    """

    if graph.order == 0:
        return SearchResult((), {}, {}, {})

    counts = {vertex: 0 for vertex in graph.vertices}
    normalized_bonus = _normalize_bonus(graph, bonus)
    ordering: list[Vertex] = []
    visited_counts: dict[Vertex, int] = {}
    total_scores: dict[Vertex, int] = {}
    remaining = set(graph.vertices)

    def default_priority(vertex: Vertex) -> tuple[int, str, str]:
        type_name, text = vertex_sort_key(vertex)
        return (0, type_name, text)

    chooser = priority_key or default_priority

    if start is not None:
        if start not in graph:
            raise KeyError(start)
        ordering.append(start)
        visited_counts[start] = 0
        total_scores[start] = normalized_bonus[start]
        remaining.remove(start)
        for neighbor in graph.neighbors(start):
            if neighbor in remaining:
                counts[neighbor] += 1

    while remaining:
        best_score = max(counts[vertex] + normalized_bonus[vertex] for vertex in remaining)
        candidates = [vertex for vertex in remaining if counts[vertex] + normalized_bonus[vertex] == best_score]
        vertex = max(candidates, key=chooser)
        ordering.append(vertex)
        visited_counts[vertex] = counts[vertex]
        total_scores[vertex] = counts[vertex] + normalized_bonus[vertex]
        remaining.remove(vertex)
        for neighbor in graph.neighbors(vertex):
            if neighbor in remaining:
                counts[neighbor] += 1

    ordering_tuple = tuple(ordering)
    return SearchResult(
        ordering=ordering_tuple,
        positions=_positions(ordering_tuple),
        visited_neighbor_counts=visited_counts,
        total_scores=total_scores,
    )


def make_reference_priority(
    reference_ordering: tuple[Vertex, ...],
    *,
    prefer_later: bool,
) -> PriorityKey:
    """Create a stable priority key induced by a reference ordering."""

    positions = _positions(reference_ordering)

    def key(vertex: Vertex) -> tuple[int, str, str]:
        index = positions[vertex]
        stable = _stable_priority(index, vertex)
        if prefer_later:
            return stable
        return (-stable[0], stable[1], stable[2])

    return key


def mcs_with_reference_order(
    graph: Graph,
    reference_ordering: tuple[Vertex, ...],
    *,
    start: Vertex | None = None,
    prefer_later: bool = True,
) -> SearchResult:
    """Run MCS with a deterministic tie-break induced by a prior ordering."""

    return priority_scored_search(
        graph,
        start=start,
        priority_key=make_reference_priority(reference_ordering, prefer_later=prefer_later),
    )


def plain_target_sweep(graph: Graph, target: Vertex, *, prefer_max_label: bool) -> SearchResult:
    """Run plain MCS from the target with a deterministic label-based tie-break."""

    label_positions = {vertex: index for index, vertex in enumerate(graph.vertices)}
    if prefer_max_label:
        priority_key = lambda vertex: (label_positions[vertex],) + vertex_sort_key(vertex)
    else:
        priority_key = lambda vertex: (-label_positions[vertex],) + vertex_sort_key(vertex)
    return priority_scored_search(graph, start=target, priority_key=priority_key)


def reference_anchor_sweep(graph: Graph, target: Vertex, *, prefer_later: bool) -> SearchResult:
    """Run a bonus-free second sweep anchored at the end of a witness MCS run."""

    witness = maximum_cardinality_search(graph, start=target)
    anchor = witness.end_vertex
    if anchor is None:
        return SearchResult((), {}, {}, {})
    return mcs_with_reference_order(
        graph,
        witness.ordering,
        start=anchor,
        prefer_later=prefer_later,
    )


def run_reference_ablation_suite(graph: Graph, target: Vertex) -> tuple[ReferenceAblationResult, ...]:
    """Run deterministic non-bonus ablations used in the evaluation section."""

    min_label = plain_target_sweep(graph, target, prefer_max_label=False)
    max_label = plain_target_sweep(graph, target, prefer_max_label=True)
    later_reference = reference_anchor_sweep(graph, target, prefer_later=True)
    earlier_reference = reference_anchor_sweep(graph, target, prefer_later=False)

    ablations = (
        ("plain_from_target_min_label", min_label),
        ("plain_from_target_max_label", max_label),
        ("reference_late_from_anchor", later_reference),
        ("reference_early_from_anchor", earlier_reference),
    )
    return tuple(
        ReferenceAblationResult(
            name=name,
            ordering=result.ordering,
            ends_at_target=bool(result.ordering) and result.ordering[-1] == target,
            is_valid_mcs=validate_mcs_ordering(graph, result.ordering),
        )
        for name, result in ablations
    )
