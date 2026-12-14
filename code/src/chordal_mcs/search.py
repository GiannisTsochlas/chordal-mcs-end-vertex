from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .buckets import ScoreBuckets
from .graph import Graph, Vertex


@dataclass(frozen=True)
class SearchResult:
    """Structured output shared by MCS, MCS-Ultra and baseline sweeps.

    The dataclass stores both the produced ordering and the score-related
    bookkeeping that is useful in experiments and theorem-to-code discussion.
    """

    ordering: tuple[Vertex, ...]
    positions: dict[Vertex, int]
    visited_neighbor_counts: dict[Vertex, int]
    total_scores: dict[Vertex, int]

    @property
    def end_vertex(self) -> Vertex | None:
        return self.ordering[-1] if self.ordering else None


def _positions_from_ordering(ordering: tuple[Vertex, ...]) -> dict[Vertex, int]:
    return {vertex: index for index, vertex in enumerate(ordering)}


def _normalize_bonus(graph: Graph, bonus: Mapping[Vertex, int] | None) -> dict[Vertex, int]:
    normalized = {vertex: 0 for vertex in graph.vertices}
    if bonus is None:
        return normalized
    extra_vertices = set(bonus).difference(graph.vertices)
    if extra_vertices:
        raise KeyError(f"Bonus specified for unknown vertices: {extra_vertices!r}")
    for vertex, score in bonus.items():
        normalized[vertex] = score
    return normalized


def _run_scored_search(
    graph: Graph,
    bonus: Mapping[Vertex, int] | None = None,
    start: Vertex | None = None,
) -> SearchResult:
    """Run the common bucket-queue search engine.

    The classical MCS corresponds to ``bonus=None``. The 2026 MCS-Ultra
    algorithm (Algorithm 3.1 in the paper) corresponds to a precomputed
    integer-valued bonus map.
    """

    if graph.order == 0:
        return SearchResult((), {}, {}, {})

    normalized_bonus = _normalize_bonus(graph, bonus)
    counts = {vertex: 0 for vertex in graph.vertices}
    visited_neighbor_counts: dict[Vertex, int] = {}
    total_scores: dict[Vertex, int] = {}
    ordering: list[Vertex] = []

    remaining = list(graph.vertices)
    if start is not None:
        if start not in graph:
            raise KeyError(start)
        # A prescribed start is handled explicitly, then the remaining vertices
        # enter the regular bucketed search loop.
        ordering.append(start)
        visited_neighbor_counts[start] = 0
        total_scores[start] = normalized_bonus[start]
        remaining = [vertex for vertex in graph.vertices if vertex != start]
        for neighbor in graph.neighbors(start):
            counts[neighbor] += 1

    queue = ScoreBuckets(
        {
            vertex: counts[vertex] + normalized_bonus[vertex]
            for vertex in remaining
        }
    )

    while queue:
        vertex, total_score = queue.pop_max()
        ordering.append(vertex)
        visited_neighbor_counts[vertex] = counts[vertex]
        total_scores[vertex] = total_score
        for neighbor in graph.neighbors(vertex):
            if neighbor in queue:
                counts[neighbor] += 1
                queue.increase(neighbor)

    ordering_tuple = tuple(ordering)
    return SearchResult(
        ordering=ordering_tuple,
        positions=_positions_from_ordering(ordering_tuple),
        visited_neighbor_counts=visited_neighbor_counts,
        total_scores=total_scores,
    )


def maximum_cardinality_search(graph: Graph, start: Vertex | None = None) -> SearchResult:
    """Run classical Maximum Cardinality Search.

    When ``start`` is provided, the first move is fixed and all later moves
    follow the standard MCS rule.
    """

    return _run_scored_search(graph, bonus=None, start=start)


def mcs_ultra(graph: Graph, bonus: Mapping[Vertex, int]) -> SearchResult:
    """Run the bonus-driven search from Algorithm 3.1 of the 2026 paper."""

    return _run_scored_search(graph, bonus=bonus, start=None)


def earlier_neighbors_map(graph: Graph, ordering: Iterable[Vertex]) -> dict[Vertex, frozenset[Vertex]]:
    ordering_tuple = tuple(ordering)
    if len(ordering_tuple) != graph.order or set(ordering_tuple) != set(graph.vertices):
        raise ValueError("Ordering must be a permutation of the graph vertices.")
    positions = _positions_from_ordering(ordering_tuple)
    return {
        vertex: frozenset(
            neighbor
            for neighbor in graph.neighbors(vertex)
            if positions[neighbor] < positions[vertex]
        )
        for vertex in ordering_tuple
    }


def validate_mcs_ordering(graph: Graph, ordering: Iterable[Vertex]) -> bool:
    """Check in O(n + m) time whether the given ordering is a valid MCS ordering.

    The verifier mirrors the bucket-based implementation of MCS itself: at each
    step the next vertex in the candidate ordering must live in the current
    maximum-score bucket. This is the implementation counterpart of the
    verification step used in Theorem 3.11 of the paper.
    """

    ordering_tuple = tuple(ordering)
    if len(ordering_tuple) != graph.order or set(ordering_tuple) != set(graph.vertices):
        return False

    queue = ScoreBuckets({vertex: 0 for vertex in graph.vertices})
    for vertex in ordering_tuple:
        if vertex not in queue:
            return False
        if queue.score_of(vertex) != queue.max_score():
            return False
        queue.remove(vertex)
        for neighbor in graph.neighbors(vertex):
            if neighbor in queue:
                queue.increase(neighbor)
    return True
