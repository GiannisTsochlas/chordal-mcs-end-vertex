from __future__ import annotations

import heapq
from dataclasses import dataclass
from typing import Iterable

from .graph import Graph, Vertex
from .search import earlier_neighbors_map, maximum_cardinality_search


@dataclass(frozen=True)
class CliqueTree:
    cliques: tuple[frozenset[Vertex], ...]
    edges: tuple[tuple[int, int, int], ...]


def simplicial_vertices(graph: Graph) -> tuple[Vertex, ...]:
    return tuple(vertex for vertex in graph.vertices if graph.is_simplicial(vertex))


def is_peo(graph: Graph, ordering: Iterable[Vertex]) -> bool:
    ordering_tuple = tuple(ordering)
    if len(ordering_tuple) != graph.order or set(ordering_tuple) != set(graph.vertices):
        return False

    earlier = earlier_neighbors_map(graph, ordering_tuple)
    positions = {vertex: index for index, vertex in enumerate(ordering_tuple)}

    for vertex in ordering_tuple:
        earlier_neighbors = list(earlier[vertex])
        if len(earlier_neighbors) <= 1:
            continue
        parent = max(earlier_neighbors, key=positions.get)
        parent_neighbors = graph.neighbors(parent)
        for neighbor in earlier_neighbors:
            if neighbor == parent:
                continue
            if neighbor not in parent_neighbors:
                return False
    return True


def is_chordal(graph: Graph) -> bool:
    return is_peo(graph, maximum_cardinality_search(graph).ordering)


def perfect_elimination_ordering(graph: Graph) -> tuple[Vertex, ...]:
    result = maximum_cardinality_search(graph)
    if not is_peo(graph, result.ordering):
        raise ValueError("The input graph is not chordal.")
    return result.ordering


def maximal_cliques_from_peo(graph: Graph, ordering: Iterable[Vertex]) -> tuple[frozenset[Vertex], ...]:
    ordering_tuple = tuple(ordering)
    if not is_peo(graph, ordering_tuple):
        raise ValueError("The supplied ordering is not a perfect elimination ordering.")

    earlier = earlier_neighbors_map(graph, ordering_tuple)
    candidates: list[frozenset[Vertex]] = []
    for vertex in ordering_tuple:
        clique = frozenset({vertex, *earlier[vertex]})
        if clique not in candidates:
            candidates.append(clique)

    maximal = [
        clique
        for clique in candidates
        if not any(clique < other for other in candidates)
    ]
    return tuple(maximal)


def build_clique_tree(graph: Graph, ordering: Iterable[Vertex] | None = None) -> CliqueTree:
    if not graph.is_connected():
        raise ValueError("This helper expects a connected chordal graph.")

    peo = tuple(ordering) if ordering is not None else perfect_elimination_ordering(graph)
    cliques = maximal_cliques_from_peo(graph, peo)
    if len(cliques) <= 1:
        return CliqueTree(cliques=cliques, edges=())

    visited = {0}
    heap: list[tuple[int, int, int]] = []
    edges: list[tuple[int, int, int]] = []

    def push_edges(source: int) -> None:
        for target in range(len(cliques)):
            if target in visited or target == source:
                continue
            weight = len(cliques[source].intersection(cliques[target]))
            if weight > 0:
                heapq.heappush(heap, (-weight, source, target))

    push_edges(0)
    while heap and len(visited) < len(cliques):
        neg_weight, source, target = heapq.heappop(heap)
        if target in visited:
            continue
        visited.add(target)
        edges.append((source, target, -neg_weight))
        push_edges(target)

    if len(visited) != len(cliques):
        raise ValueError("Failed to build a clique tree; the clique graph appears disconnected.")

    return CliqueTree(cliques=cliques, edges=tuple(edges))
