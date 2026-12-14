from __future__ import annotations

import random
from dataclasses import dataclass
from itertools import combinations

from .generators import complete_graph, path_graph, random_chordal_graph
from .graph import Graph


@dataclass(frozen=True)
class FamilyInstance:
    """One generated graph family instance used by the evaluation suite."""

    family: str
    graph: Graph


def _disjoint_union(*graphs: Graph) -> Graph:
    edges: list[tuple[int, int]] = []
    offset = 0
    for graph in graphs:
        mapping = {vertex: offset + index for index, vertex in enumerate(graph.vertices)}
        for left, right in graph.edges():
            edges.append((mapping[left], mapping[right]))
        offset += graph.order
    return Graph.from_edges(edges, vertices=range(offset))


def split_graph(order: int, *, seed: int | None = None, clique_fraction: float = 0.55) -> Graph:
    """Generate a split graph, which is always chordal."""

    if order < 0:
        raise ValueError("Graph order must be non-negative.")
    if order == 0:
        return Graph.from_edges([], vertices=[])

    rng = random.Random(seed)
    clique_size = max(1, min(order, int(round(order * clique_fraction))))
    clique_vertices = list(range(clique_size))
    independent_vertices = list(range(clique_size, order))

    edges = list(combinations(clique_vertices, 2))
    for vertex in independent_vertices:
        neighborhood = [candidate for candidate in clique_vertices if rng.random() < 0.6]
        if not neighborhood and clique_vertices:
            neighborhood = [rng.choice(clique_vertices)]
        for neighbor in neighborhood:
            edges.append((vertex, neighbor))

    return Graph.from_edges(edges, vertices=range(order))


def clique_chain_graph(
    order: int,
    *,
    clique_size: int = 4,
    overlap_size: int = 2,
) -> Graph:
    """Generate a chordal graph as a chain of overlapping cliques."""

    if order < 0:
        raise ValueError("Graph order must be non-negative.")
    if order == 0:
        return Graph.from_edges([], vertices=[])
    if clique_size < 2:
        raise ValueError("clique_size must be at least 2.")
    if overlap_size < 1 or overlap_size >= clique_size:
        raise ValueError("overlap_size must be in [1, clique_size).")

    clique_size = min(clique_size, order)
    vertices_used = clique_size
    cliques: list[list[int]] = [list(range(clique_size))]
    step = clique_size - overlap_size

    while vertices_used < order:
        previous = cliques[-1]
        shared = previous[-overlap_size:]
        remaining = order - vertices_used
        new_vertices = list(range(vertices_used, vertices_used + min(step, remaining)))
        clique = shared + new_vertices
        cliques.append(clique)
        vertices_used += len(new_vertices)

    edges: set[tuple[int, int]] = set()
    for clique in cliques:
        for left, right in combinations(clique, 2):
            edges.add((min(left, right), max(left, right)))
    return Graph.from_edges(edges, vertices=range(order))


def disconnected_mixed_graph(order: int, *, seed: int | None = None) -> Graph:
    """Generate a disconnected chordal graph by unioning two chordal families."""

    if order < 2:
        return path_graph(order)
    split_point = max(1, order // 2)
    left = path_graph(split_point)
    right = split_graph(order - split_point, seed=seed)
    return _disjoint_union(left, right)


def generate_family_instance(family: str, order: int, *, seed: int | None = None) -> FamilyInstance:
    """Generate one named graph family used in the empirical evaluation."""

    family = family.lower()
    if family == "path":
        return FamilyInstance(family=family, graph=path_graph(order))
    if family == "complete":
        return FamilyInstance(family=family, graph=complete_graph(order))
    if family == "split":
        return FamilyInstance(family=family, graph=split_graph(order, seed=seed))
    if family == "clique_chain":
        return FamilyInstance(family=family, graph=clique_chain_graph(order))
    if family == "random_sparse":
        return FamilyInstance(
            family=family,
            graph=random_chordal_graph(order, seed=seed, connected=True, edge_probability=0.18),
        )
    if family == "random_dense":
        return FamilyInstance(
            family=family,
            graph=random_chordal_graph(order, seed=seed, connected=True, edge_probability=0.62),
        )
    if family == "disconnected_mixed":
        return FamilyInstance(family=family, graph=disconnected_mixed_graph(order, seed=seed))
    raise ValueError(f"Unknown evaluation family: {family}")
