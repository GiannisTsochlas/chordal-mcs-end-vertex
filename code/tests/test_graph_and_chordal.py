from __future__ import annotations

import unittest

from chordal_mcs import (
    Graph,
    build_clique_tree,
    is_chordal,
    is_peo,
    maximal_cliques_from_peo,
    maximum_cardinality_search,
    path_graph,
    simplicial_vertices,
)


class GraphAndChordalTests(unittest.TestCase):
    def test_connected_components_are_detected(self) -> None:
        graph = Graph.from_edges([(0, 1), (1, 2), (3, 4)], vertices=range(5))
        self.assertEqual(
            graph.connected_components(),
            (frozenset({0, 1, 2}), frozenset({3, 4})),
        )

    def test_cycle_of_length_four_is_not_chordal(self) -> None:
        graph = Graph.from_edges([(0, 1), (1, 2), (2, 3), (3, 0)], vertices=range(4))
        self.assertFalse(is_chordal(graph))

    def test_mcs_yields_peo_on_a_tree(self) -> None:
        graph = path_graph(5)
        result = maximum_cardinality_search(graph)
        self.assertTrue(is_peo(graph, result.ordering))
        self.assertEqual(set(simplicial_vertices(graph)), {0, 4})

    def test_maximal_cliques_and_clique_tree(self) -> None:
        graph = Graph.from_edges(
            [(0, 1), (1, 2), (0, 2), (2, 3), (2, 4), (3, 4)],
            vertices=range(5),
        )
        peo = maximum_cardinality_search(graph).ordering
        self.assertTrue(is_peo(graph, peo))

        cliques = {frozenset(clique) for clique in maximal_cliques_from_peo(graph, peo)}
        self.assertEqual(cliques, {frozenset({0, 1, 2}), frozenset({2, 3, 4})})

        clique_tree = build_clique_tree(graph, peo)
        self.assertEqual(len(clique_tree.edges), 1)
        self.assertEqual(clique_tree.edges[0][2], 1)


if __name__ == "__main__":
    unittest.main()
