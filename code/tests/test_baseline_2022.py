from __future__ import annotations

import unittest

from chordal_mcs import Graph, path_graph, validate_mcs_ordering
from chordal_mcs.baselines_2022 import run_mcs_plus, solve_mcs_end_vertex_2022


class Baseline2022Tests(unittest.TestCase):
    def test_mcs_plus_accepts_path_leaf(self) -> None:
        graph = path_graph(5)
        result = solve_mcs_end_vertex_2022(graph, 0)
        self.assertTrue(result.is_end_vertex)
        self.assertEqual(result.second_sweep[-1], 0)
        self.assertTrue(validate_mcs_ordering(graph, result.second_sweep))

    def test_mcs_plus_rejects_non_simplicial_vertex(self) -> None:
        graph = path_graph(5)
        result = solve_mcs_end_vertex_2022(graph, 2)
        self.assertFalse(result.is_end_vertex)

    def test_mcs_plus_second_sweep_is_valid_mcs(self) -> None:
        graph = Graph.from_edges(
            [(0, 1), (0, 2), (1, 2), (2, 3), (2, 4), (3, 4)],
            vertices=range(5),
        )
        first, second = run_mcs_plus(graph, 0)
        self.assertEqual(first.ordering[0], 0)
        self.assertTrue(validate_mcs_ordering(graph, second.ordering))


if __name__ == "__main__":
    unittest.main()
