from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import combinations
from typing import Hashable, Iterable, Iterator

Vertex = Hashable
Edge = tuple[Vertex, Vertex]


def vertex_sort_key(vertex: Vertex) -> tuple[str, str]:
    """Return a stable ordering key for heterogeneous vertex labels."""

    return (type(vertex).__name__, str(vertex))


@dataclass(frozen=True)
class Graph:
    """Simple immutable undirected graph backed by adjacency sets."""

    _adjacency: dict[Vertex, frozenset[Vertex]]

    def __post_init__(self) -> None:
        normalized: dict[Vertex, frozenset[Vertex]] = {
            vertex: frozenset(neighbors)
            for vertex, neighbors in self._adjacency.items()
        }
        for vertex, neighbors in normalized.items():
            if vertex in neighbors:
                raise ValueError("Self-loops are not supported.")
            for neighbor in neighbors:
                if neighbor not in normalized:
                    raise ValueError(f"Unknown neighbor {neighbor!r} in adjacency.")
                if vertex not in normalized[neighbor]:
                    raise ValueError("Adjacency must be symmetric.")
        ordered = dict(sorted(normalized.items(), key=lambda item: vertex_sort_key(item[0])))
        object.__setattr__(self, "_adjacency", ordered)

    @classmethod
    def from_edges(
        cls,
        edges: Iterable[Edge],
        vertices: Iterable[Vertex] | None = None,
    ) -> "Graph":
        edge_list = list(edges)
        vertex_set = set(vertices or [])
        for left, right in edge_list:
            if left == right:
                raise ValueError("Self-loops are not allowed.")
            vertex_set.add(left)
            vertex_set.add(right)

        adjacency = {
            vertex: set() for vertex in sorted(vertex_set, key=vertex_sort_key)
        }
        for left, right in edge_list:
            adjacency[left].add(right)
            adjacency[right].add(left)

        return cls({vertex: frozenset(neighbors) for vertex, neighbors in adjacency.items()})

    @property
    def vertices(self) -> tuple[Vertex, ...]:
        return tuple(self._adjacency.keys())

    @property
    def order(self) -> int:
        return len(self._adjacency)

    @property
    def size(self) -> int:
        return sum(len(neighbors) for neighbors in self._adjacency.values()) // 2

    def __contains__(self, vertex: Vertex) -> bool:
        return vertex in self._adjacency

    def __iter__(self) -> Iterator[Vertex]:
        return iter(self._adjacency)

    def __len__(self) -> int:
        return self.order

    def neighbors(self, vertex: Vertex) -> frozenset[Vertex]:
        return self._adjacency[vertex]

    def degree(self, vertex: Vertex) -> int:
        return len(self.neighbors(vertex))

    def has_edge(self, left: Vertex, right: Vertex) -> bool:
        return right in self._adjacency.get(left, frozenset())

    def edges(self) -> tuple[Edge, ...]:
        edges: list[Edge] = []
        seen: set[frozenset[Vertex]] = set()
        for left, neighbors in self._adjacency.items():
            for right in neighbors:
                key = frozenset({left, right})
                if key in seen:
                    continue
                seen.add(key)
                edge = tuple(sorted((left, right), key=vertex_sort_key))
                edges.append(edge)  # type: ignore[arg-type]
        return tuple(edges)

    def is_complete(self) -> bool:
        return self.size == self.order * (self.order - 1) // 2

    def is_clique(self, vertices: Iterable[Vertex]) -> bool:
        vertex_list = list(vertices)
        return all(self.has_edge(left, right) for left, right in combinations(vertex_list, 2))

    def is_simplicial(self, vertex: Vertex) -> bool:
        return self.is_clique(self.neighbors(vertex))

    def connected_components(self) -> tuple[frozenset[Vertex], ...]:
        remaining = set(self.vertices)
        components: list[frozenset[Vertex]] = []
        while remaining:
            start = min(remaining, key=vertex_sort_key)
            queue = deque([start])
            component: set[Vertex] = {start}
            remaining.remove(start)
            while queue:
                vertex = queue.popleft()
                for neighbor in self.neighbors(vertex):
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        component.add(neighbor)
                        queue.append(neighbor)
            components.append(frozenset(component))
        return tuple(components)

    def is_connected(self) -> bool:
        return self.order <= 1 or len(self.connected_components()) == 1

    def component_containing(self, vertex: Vertex) -> frozenset[Vertex]:
        if vertex not in self:
            raise KeyError(vertex)
        queue = deque([vertex])
        component: set[Vertex] = {vertex}
        while queue:
            current = queue.popleft()
            for neighbor in self.neighbors(current):
                if neighbor not in component:
                    component.add(neighbor)
                    queue.append(neighbor)
        return frozenset(component)

    def induced_subgraph(self, vertices: Iterable[Vertex]) -> "Graph":
        vertex_set = frozenset(vertices)
        if not vertex_set.issubset(self._adjacency):
            missing = vertex_set.difference(self._adjacency)
            raise KeyError(f"Unknown vertices in induced subgraph: {missing!r}")
        adjacency = {
            vertex: frozenset(neighbor for neighbor in self.neighbors(vertex) if neighbor in vertex_set)
            for vertex in sorted(vertex_set, key=vertex_sort_key)
        }
        return Graph(adjacency)
