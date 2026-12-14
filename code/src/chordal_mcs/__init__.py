"""Public API for the chordal-MCS research package.

The exports are intentionally grouped in four layers:

1. Graph primitives and structural helpers.
2. Classical MCS and MCS-Ultra search procedures.
3. End-vertex decision routines.
4. Input/output and synthetic instance generators.

Research-only evaluation helpers and baselines live in dedicated modules and are
not re-exported from here by default. This keeps the public surface focused on
the core algorithmic artifact described in the thesis.
"""

from .bonus import init_bonus, trivial_bonus
from .chordal import (
    CliqueTree,
    build_clique_tree,
    is_chordal,
    is_peo,
    maximal_cliques_from_peo,
    perfect_elimination_ordering,
    simplicial_vertices,
)
from .end_vertex import EndVertexResult, is_mcs_end_vertex, solve_mcs_end_vertex
from .generators import complete_graph, path_graph, random_chordal_graph
from .graph import Graph, Vertex
from .io import read_edge_list, write_edge_list
from .search import SearchResult, earlier_neighbors_map, maximum_cardinality_search, mcs_ultra, validate_mcs_ordering

__all__ = [
    # Graph primitives and structure.
    "CliqueTree",
    "EndVertexResult",
    "Graph",
    "SearchResult",
    "Vertex",
    "build_clique_tree",
    "complete_graph",
    "earlier_neighbors_map",
    "init_bonus",
    "is_chordal",
    "is_mcs_end_vertex",
    "is_peo",
    "maximal_cliques_from_peo",
    # Search procedures.
    "maximum_cardinality_search",
    "mcs_ultra",
    # Synthetic instances and I/O.
    "path_graph",
    "perfect_elimination_ordering",
    "random_chordal_graph",
    "read_edge_list",
    "simplicial_vertices",
    "solve_mcs_end_vertex",
    "trivial_bonus",
    "validate_mcs_ordering",
    "write_edge_list",
]
