from __future__ import annotations

from dataclasses import dataclass, field

from .bonus import init_bonus, trivial_bonus
from .chordal import is_chordal
from .graph import Graph, Vertex
from .search import maximum_cardinality_search, mcs_ultra, validate_mcs_ordering


@dataclass(frozen=True)
class EndVertexResult:
    """Structured answer returned by the end-vertex decision pipeline."""

    target: Vertex
    is_end_vertex: bool
    reason: str
    initial_ordering: tuple[Vertex, ...] = ()
    ultra_ordering: tuple[Vertex, ...] = ()
    witness_ordering: tuple[Vertex, ...] = ()
    bonus: dict[Vertex, int] = field(default_factory=dict)


def _compose_full_ordering(
    graph: Graph,
    target_component: frozenset[Vertex],
    target_ordering: tuple[Vertex, ...],
) -> tuple[Vertex, ...]:
    full_ordering: list[Vertex] = []
    for component in graph.connected_components():
        if component == target_component:
            continue
        subgraph = graph.induced_subgraph(component)
        full_ordering.extend(maximum_cardinality_search(subgraph).ordering)
    full_ordering.extend(target_ordering)
    return tuple(full_ordering)


def solve_mcs_end_vertex(graph: Graph, target: Vertex) -> EndVertexResult:
    """Decide the MCS end-vertex problem on a chordal graph.

    This is the implementation counterpart of Theorem 3.11 from the 2026
    reference paper:

    1. Run an MCS ordering starting from the target.
    2. Compute the `Init-Bonus` allocation from that witness ordering.
    3. Run `MCS-Ultra` with the resulting bonus map.
    4. Verify that the produced ordering is a valid MCS ordering ending at the
       target vertex.
    """

    if target not in graph:
        raise KeyError(target)
    if not is_chordal(graph):
        raise ValueError("The end-vertex solver expects a chordal graph.")

    target_component_vertices = graph.component_containing(target)
    component = graph.induced_subgraph(target_component_vertices)

    if not component.is_simplicial(target):
        return EndVertexResult(
            target=target,
            is_end_vertex=False,
            reason="A non-simplicial vertex cannot be the end-vertex of an MCS ordering on a chordal graph.",
        )

    if component.order == 1:
        witness = _compose_full_ordering(graph, target_component_vertices, (target,))
        return EndVertexResult(
            target=target,
            is_end_vertex=True,
            reason="The connected component of the target contains a single vertex.",
            witness_ordering=witness,
            bonus={target: 0},
        )

    if component.is_complete():
        # Complete components are a deliberate shortcut: every ordering is an
        # MCS ordering, so the target can always be pushed to the end.
        component_ordering = tuple(vertex for vertex in component.vertices if vertex != target) + (target,)
        witness = _compose_full_ordering(graph, target_component_vertices, component_ordering)
        if not validate_mcs_ordering(graph, witness):
            raise AssertionError("Complete-graph witness ordering failed validation.")
        return EndVertexResult(
            target=target,
            is_end_vertex=True,
            reason="In a complete graph every ordering is a valid MCS ordering.",
            ultra_ordering=component_ordering,
            witness_ordering=witness,
            bonus=trivial_bonus(component, target),
        )

    initial = maximum_cardinality_search(component, start=target)
    bonus = init_bonus(component, target, initial.ordering)
    ultra = mcs_ultra(component, bonus)
    is_valid = validate_mcs_ordering(component, ultra.ordering)
    decision = is_valid and ultra.end_vertex == target
    witness = _compose_full_ordering(graph, target_component_vertices, ultra.ordering) if decision else ()

    if decision and not validate_mcs_ordering(graph, witness):
        raise AssertionError("Constructed witness ordering failed validation.")

    reason = (
        "The bonus-driven search produced a valid MCS ordering ending at the target."
        if decision
        else "The bonus-driven search did not produce a valid MCS ordering that ends at the target."
    )

    return EndVertexResult(
        target=target,
        is_end_vertex=decision,
        reason=reason,
        initial_ordering=initial.ordering,
        ultra_ordering=ultra.ordering,
        witness_ordering=witness,
        bonus=bonus,
    )


def is_mcs_end_vertex(graph: Graph, target: Vertex) -> bool:
    return solve_mcs_end_vertex(graph, target).is_end_vertex
