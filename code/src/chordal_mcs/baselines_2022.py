from __future__ import annotations

from dataclasses import dataclass, field

from .baselines_reference import mcs_with_reference_order
from .chordal import is_chordal
from .graph import Graph, Vertex
from .search import SearchResult, maximum_cardinality_search, validate_mcs_ordering


@dataclass(frozen=True)
class MCSPlusDecisionResult:
    """Reference-style result for the 2022 MCS+ baseline track.

    The implementation follows the two-sweep MCS+/reference-order idea
    highlighted in the 2026 paper when it summarizes the earlier polynomial
    approach. It is therefore a faithful implementation-oriented baseline, not a
    claim of being a line-by-line transcription of the 2022 paper.
    """

    target: Vertex
    is_end_vertex: bool
    reason: str
    first_sweep: tuple[Vertex, ...] = ()
    second_sweep: tuple[Vertex, ...] = ()
    witness_ordering: tuple[Vertex, ...] = ()
    metadata: dict[str, str] = field(default_factory=dict)


def _compose_full_ordering(
    graph: Graph,
    target_component: frozenset[Vertex],
    target_ordering: tuple[Vertex, ...],
) -> tuple[Vertex, ...]:
    ordering: list[Vertex] = []
    for component in graph.connected_components():
        if component == target_component:
            continue
        subgraph = graph.induced_subgraph(component)
        ordering.extend(maximum_cardinality_search(subgraph).ordering)
    ordering.extend(target_ordering)
    return tuple(ordering)


def run_mcs_plus(component: Graph, target: Vertex) -> tuple[SearchResult, SearchResult]:
    """Run the two sweeps of the MCS+ baseline on one connected component."""

    first = maximum_cardinality_search(component, start=target)
    anchor = first.end_vertex
    if anchor is None:
        raise AssertionError("Unexpected empty component in MCS+ baseline.")
    second = mcs_with_reference_order(
        component,
        first.ordering,
        start=anchor,
        prefer_later=True,
    )
    return first, second


def solve_mcs_end_vertex_2022(graph: Graph, target: Vertex) -> MCSPlusDecisionResult:
    """Baseline decision procedure inspired by the 2022 polynomial MCS+ line."""

    if target not in graph:
        raise KeyError(target)
    if not is_chordal(graph):
        raise ValueError("The 2022 baseline expects a chordal graph.")

    target_component_vertices = graph.component_containing(target)
    component = graph.induced_subgraph(target_component_vertices)

    if not component.is_simplicial(target):
        return MCSPlusDecisionResult(
            target=target,
            is_end_vertex=False,
            reason="A non-simplicial vertex cannot be an MCS end-vertex on a chordal graph.",
            metadata={"baseline": "2022-mcs-plus"},
        )

    if component.order == 1:
        witness = _compose_full_ordering(graph, target_component_vertices, (target,))
        return MCSPlusDecisionResult(
            target=target,
            is_end_vertex=True,
            reason="Singleton component: the target is trivially the final vertex.",
            witness_ordering=witness,
            metadata={"baseline": "2022-mcs-plus"},
        )

    if component.is_complete():
        component_ordering = tuple(vertex for vertex in component.vertices if vertex != target) + (target,)
        witness = _compose_full_ordering(graph, target_component_vertices, component_ordering)
        return MCSPlusDecisionResult(
            target=target,
            is_end_vertex=True,
            reason="Complete component: every ordering is an MCS ordering.",
            second_sweep=component_ordering,
            witness_ordering=witness,
            metadata={"baseline": "2022-mcs-plus", "shortcut": "complete"},
        )

    first, second = run_mcs_plus(component, target)
    decision = validate_mcs_ordering(component, second.ordering) and second.ordering[-1] == target
    witness = _compose_full_ordering(graph, target_component_vertices, second.ordering) if decision else ()

    reason = (
        "The MCS+ baseline produced a valid MCS ordering ending at the target."
        if decision
        else "The MCS+ baseline did not end at the target."
    )
    return MCSPlusDecisionResult(
        target=target,
        is_end_vertex=decision,
        reason=reason,
        first_sweep=first.ordering,
        second_sweep=second.ordering,
        witness_ordering=witness,
        metadata={
            "baseline": "2022-mcs-plus",
            "interpretation": "two-sweep reference-order implementation guided by the 2026 discussion",
        },
    )
