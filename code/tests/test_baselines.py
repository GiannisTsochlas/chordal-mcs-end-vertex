from __future__ import annotations

import unittest

from chordal_mcs import Graph, is_mcs_end_vertex, path_graph, random_chordal_graph, validate_mcs_ordering
from chordal_mcs.baselines_exact import exact_end_vertex_witness, exact_end_vertices
from chordal_mcs.baselines_reference import run_reference_ablation_suite


class ExactAndReferenceBaselineTests(unittest.TestCase):
    def test_exact_end_vertices_match_solver_on_small_random_chordal_graphs(self) -> None:
        for seed in range(5):
            graph = random_chordal_graph(6, seed=seed, connected=True, edge_probability=0.45)
            expected = exact_end_vertices(graph)
            observed = {vertex for vertex in graph.vertices if is_mcs_end_vertex(graph, vertex)}
            self.assertEqual(observed, expected)

    def test_exact_witness_returns_full_ordering_for_positive_target(self) -> None:
        graph = path_graph(5)
        witness = exact_end_vertex_witness(graph, 0)
        self.assertTrue(witness.is_end_vertex)
        self.assertEqual(witness.witness_ordering[-1], 0)
        self.assertTrue(validate_mcs_ordering(graph, witness.witness_ordering))

    def test_reference_ablation_suite_returns_valid_mcs_orderings(self) -> None:
        graph = Graph.from_edges(
            [(0, 1), (1, 2), (2, 3), (0, 2), (1, 3)],
            vertices=range(4),
        )
        ablations = run_reference_ablation_suite(graph, 0)
        self.assertGreaterEqual(len(ablations), 4)
        for result in ablations:
            self.assertTrue(validate_mcs_ordering(graph, result.ordering))


if __name__ == "__main__":
    unittest.main()
