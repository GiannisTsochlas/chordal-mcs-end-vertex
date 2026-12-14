from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .graph import Graph, Vertex


@dataclass(frozen=True)
class ExactEndVertexWitness:
    """Exact small-instance certificate produced by exhaustive MCS enumeration."""

    target: Vertex
    is_end_vertex: bool
    witness_ordering: tuple[Vertex, ...] = ()


def enumerate_mcs_orderings(graph: Graph, limit: int | None = None) -> tuple[tuple[Vertex, ...], ...]:
    """Enumerate every valid MCS ordering of a graph.

    This routine is intentionally exponential and is only meant for correctness
    certification on small instances. It is kept outside the core solver
    because it belongs to the evaluation layer rather than to the main
    algorithmic artifact.
    """

    counts = {vertex: 0 for vertex in graph.vertices}
    orderings: list[tuple[Vertex, ...]] = []

    def backtrack(
        prefix: tuple[Vertex, ...],
        remaining: set[Vertex],
        current_counts: dict[Vertex, int],
    ) -> None:
        if limit is not None and len(orderings) >= limit:
            return
        if not remaining:
            orderings.append(prefix)
            return

        max_count = max(current_counts[vertex] for vertex in remaining)
        candidates = [vertex for vertex in remaining if current_counts[vertex] == max_count]
        for vertex in candidates:
            next_remaining = set(remaining)
            next_remaining.remove(vertex)
            next_counts = current_counts.copy()
            for neighbor in graph.neighbors(vertex):
                if neighbor in next_remaining:
                    next_counts[neighbor] += 1
            backtrack(prefix + (vertex,), next_remaining, next_counts)

    backtrack((), set(graph.vertices), counts)
    return tuple(orderings)


def exact_end_vertices(graph: Graph, limit: int | None = None) -> frozenset[Vertex]:
    """Return the exact set of MCS end-vertices by exhaustive enumeration."""

    return frozenset(ordering[-1] for ordering in enumerate_mcs_orderings(graph, limit=limit))


def exact_is_end_vertex(graph: Graph, target: Vertex, limit: int | None = None) -> bool:
    """Decide the end-vertex question exactly on small instances."""

    return target in exact_end_vertices(graph, limit=limit)


def exact_end_vertex_witness(
    graph: Graph,
    target: Vertex,
    limit: int | None = None,
) -> ExactEndVertexWitness:
    """Return an exact witness ordering when the target is an end-vertex."""

    for ordering in enumerate_mcs_orderings(graph, limit=limit):
        if ordering[-1] == target:
            return ExactEndVertexWitness(target=target, is_end_vertex=True, witness_ordering=ordering)
    return ExactEndVertexWitness(target=target, is_end_vertex=False)


def exact_decision_map(
    graph: Graph,
    targets: Iterable[Vertex] | None = None,
    limit: int | None = None,
) -> dict[Vertex, bool]:
    """Return the exact end-vertex decision for each requested target."""

    target_vertices = tuple(graph.vertices if targets is None else targets)
    end_vertices = exact_end_vertices(graph, limit=limit)
    return {vertex: vertex in end_vertices for vertex in target_vertices}
