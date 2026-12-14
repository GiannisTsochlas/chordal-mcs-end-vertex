from __future__ import annotations

import unittest

from chordal_mcs import (
    Graph,
    init_bonus,
    is_mcs_end_vertex,
    mcs_ultra,
    path_graph,
    random_chordal_graph,
    solve_mcs_end_vertex,
    validate_mcs_ordering,
    maximum_cardinality_search,
)


def brute_force_end_vertices(graph: Graph) -> set[int]:
    counts = {vertex: 0 for vertex in graph.vertices}
    results: set[int] = set()

    def backtrack(ordering: tuple[int, ...], remaining: set[int], current_counts: dict[int, int]) -> None:
        if not remaining:
            results.add(ordering[-1])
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
            backtrack(ordering + (vertex,), next_remaining, next_counts)

    backtrack((), set(graph.vertices), counts)
    return results


class EndVertexTests(unittest.TestCase):
    def test_path_graph_end_vertices_are_the_leaves(self) -> None:
        graph = path_graph(5)
        self.assertTrue(is_mcs_end_vertex(graph, 0))
        self.assertFalse(is_mcs_end_vertex(graph, 1))
        self.assertFalse(is_mcs_end_vertex(graph, 2))
        self.assertFalse(is_mcs_end_vertex(graph, 3))
        self.assertTrue(is_mcs_end_vertex(graph, 4))

    def test_complete_graph_accepts_every_vertex(self) -> None:
        graph = Graph.from_edges(
            [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)],
            vertices=range(4),
        )
        for vertex in graph.vertices:
            self.assertTrue(is_mcs_end_vertex(graph, vertex))

    def test_init_bonus_drives_mcs_ultra_to_a_positive_instance(self) -> None:
        graph = path_graph(5)
        initial = maximum_cardinality_search(graph, start=0)
        bonus = init_bonus(graph, 0, initial.ordering)
        ultra = mcs_ultra(graph, bonus)
        self.assertTrue(validate_mcs_ordering(graph, ultra.ordering))
        self.assertEqual(ultra.ordering[-1], 0)

    def test_disconnected_graphs_are_handled_componentwise(self) -> None:
        graph = Graph.from_edges(
            [(0, 1), (1, 2), (3, 4), (4, 5), (3, 5)],
            vertices=range(6),
        )
        result = solve_mcs_end_vertex(graph, 0)
        self.assertTrue(result.is_end_vertex)
        self.assertEqual(result.witness_ordering[-1], 0)
        self.assertTrue(validate_mcs_ordering(graph, result.witness_ordering))

    def test_random_small_chordal_graphs_match_bruteforce(self) -> None:
        for seed in range(6):
            graph = random_chordal_graph(6, seed=seed, connected=True, edge_probability=0.45)
            expected = brute_force_end_vertices(graph)
            observed = {vertex for vertex in graph.vertices if is_mcs_end_vertex(graph, vertex)}
            self.assertEqual(observed, expected)

    def test_non_chordal_graph_raises(self) -> None:
        graph = Graph.from_edges([(0, 1), (1, 2), (2, 3), (3, 0)], vertices=range(4))
        with self.assertRaises(ValueError):
            solve_mcs_end_vertex(graph, 0)


if __name__ == "__main__":
    unittest.main()
