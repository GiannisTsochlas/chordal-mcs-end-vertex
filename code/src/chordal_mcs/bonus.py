from __future__ import annotations

from typing import Iterable

from .graph import Graph, Vertex
from .search import earlier_neighbors_map, validate_mcs_ordering


def trivial_bonus(graph: Graph, target: Vertex) -> dict[Vertex, int]:
    """Bonus scheme for complete graphs, where every ordering is an MCS ordering."""

    if target not in graph:
        raise KeyError(target)
    return {vertex: 0 if vertex == target else 1 for vertex in graph.vertices}


def init_bonus(graph: Graph, target: Vertex, ordering: Iterable[Vertex]) -> dict[Vertex, int]:
    """Implement Algorithm 3.2 (`Init-Bonus`) from the 2026 paper.

    The function consumes an MCS ordering that starts at the target vertex and
    reconstructs the fragment hierarchy implicitly, using only the ordering and
    the corresponding visited-neighbor counts. The resulting integer-valued map
    is designed for direct use by Algorithm 3.1 (`MCS-Ultra`).
    """

    ordering_tuple = tuple(ordering)
    if len(ordering_tuple) != graph.order or set(ordering_tuple) != set(graph.vertices):
        raise ValueError("Ordering must be a permutation of the graph vertices.")
    if not ordering_tuple or ordering_tuple[0] != target:
        raise ValueError("Init-Bonus expects an MCS ordering that starts from the target vertex.")
    if not validate_mcs_ordering(graph, ordering_tuple):
        raise ValueError("Init-Bonus expects a valid MCS ordering.")

    if graph.order <= 1 or graph.is_complete():
        return trivial_bonus(graph, target)

    earlier = earlier_neighbors_map(graph, ordering_tuple)
    counts = [len(earlier[vertex]) for vertex in ordering_tuple]

    # Detect the last visited vertex of each maximal clique encountered by the
    # pick-and-visit interpretation of MCS. The non-increase condition comes
    # directly from Lemma 3.7 in the paper.
    clique_end_vertices: list[Vertex] = []
    crossing_weights: list[int] = []
    for index in range(graph.order - 1):
        if counts[index + 1] <= counts[index]:
            clique_end_vertices.append(ordering_tuple[index])
            crossing_weights.append(counts[index + 1])
    clique_end_vertices.append(ordering_tuple[-1])

    if len(clique_end_vertices) == 1:
        return trivial_bonus(graph, target)

    # Group clique ends by descending crossing-weight bands. Each group acts as
    # a proxy for one fragment level in the implicit decomposition around the
    # target clique.
    fragment_groups: list[list[Vertex]] = [[clique_end_vertices[0]], [clique_end_vertices[1]]]
    current_group = fragment_groups[1]
    current_min_weight = crossing_weights[0]

    for clique_index in range(2, len(clique_end_vertices)):
        weight = crossing_weights[clique_index - 1]
        if weight < current_min_weight:
            current_group = [clique_end_vertices[clique_index]]
            fragment_groups.append(current_group)
            current_min_weight = weight
        else:
            current_group.append(clique_end_vertices[clique_index])

    t_value = len(fragment_groups) - 1
    fragment_vertices: list[frozenset[Vertex]] = []
    for offset in range(t_value + 1):
        group = fragment_groups[t_value - offset]
        vertices: set[Vertex] = set()
        for vertex in group:
            # The paper defines fragment vertex sets through clique content. In
            # code we recover that content as N^-(u, sigma) ∪ {u}.
            vertices.update(earlier[vertex])
            vertices.add(vertex)
        fragment_vertices.append(frozenset(vertices))

    bonus: dict[Vertex, int] = {}
    for index in range(t_value + 1, 0, -1):
        for vertex in fragment_vertices[index - 1]:
            bonus[vertex] = t_value + 2 - index

    bonus[target] = 0
    bonus[ordering_tuple[-1]] = t_value + 2

    uncovered = set(graph.vertices).difference(bonus)
    if uncovered:
        raise ValueError(
            "Init-Bonus did not assign every vertex. This indicates that the "
            "ordering does not fit the assumptions of the algorithm."
        )

    return bonus
