from __future__ import annotations

import random
from itertools import combinations

from .graph import Graph


def complete_graph(order: int) -> Graph:
    vertices = list(range(order))
    return Graph.from_edges(combinations(vertices, 2), vertices=vertices)


def path_graph(order: int) -> Graph:
    vertices = list(range(order))
    edges = [(vertex, vertex + 1) for vertex in range(max(order - 1, 0))]
    return Graph.from_edges(edges, vertices=vertices)


def random_chordal_graph(
    order: int,
    *,
    seed: int | None = None,
    connected: bool = True,
    edge_probability: float = 0.35,
) -> Graph:
    """Generate a random chordal graph through a random perfect elimination order."""

    if order < 0:
        raise ValueError("Graph order must be non-negative.")
    if not 0.0 <= edge_probability <= 1.0:
        raise ValueError("edge_probability must lie in [0, 1].")
    if order == 0:
        return Graph.from_edges([], vertices=[])

    rng = random.Random(seed)
    permutation = list(range(order))
    rng.shuffle(permutation)

    later_cliques: dict[int, set[int]] = {permutation[-1]: set()}
    edges: set[tuple[int, int]] = set()

    for index in range(order - 2, -1, -1):
        vertex = permutation[index]
        later_vertices = permutation[index + 1 :]

        choose_parent = connected or (later_vertices and rng.random() < edge_probability)
        if choose_parent and later_vertices:
            parent = rng.choice(later_vertices)
            clique = {parent}
            allowed = later_cliques[parent] | {parent}
            for candidate in allowed:
                if candidate == parent:
                    continue
                if rng.random() < edge_probability:
                    clique.add(candidate)
        else:
            clique = set()

        later_cliques[vertex] = clique
        for neighbor in clique:
            left, right = sorted((vertex, neighbor))
            edges.add((left, right))

    return Graph.from_edges(edges, vertices=range(order))
