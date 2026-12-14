# chordal-mcs-end-vertex

**Μελέτη και υλοποίηση του προβλήματος της τελικής κορυφής του MCS σε χορδικούς γράφους**
Διπλωματική εργασία — Ιωάννης Τσόχλας, Τμήμα Μηχανικών Η/Υ και Πληροφορικής, Πανεπιστήμιο Ιωαννίνων
Επιβλέπων: Λουκάς Γεωργιάδης

Python implementation of the **MCS end-vertex problem** on chordal graphs: given a chordal graph *G* and a vertex *t*, decide whether some Maximum Cardinality Search (MCS) ordering of *G* can end at *t*.

## Repository layout

| Path | Contents |
|---|---|
| `code/src/chordal_mcs/` | Library: graph primitives, chordality / PEO / clique trees, MCS & MCS-Ultra, end-vertex solver, baselines, benchmarking, CLI |
| `code/tests/` | pytest test suite |
| `code/experiments/` | Benchmark runner and Excel report builder |
| `code/data/graphs/` | Small example graphs (edge lists) |
| `code/data/external/` | External case studies (Bayesian networks, sparse matrices, interval data) — see its README |
| `code/data/benchmarks/` | Benchmark results (CSV) used in the thesis |
| `code/implementation_manual.docx` | Implementation manual |
| `thesis_final.pdf` | Final thesis text |
| `Presentation.pptx` | Thesis defense presentation |
| `ixni_ektelesis_MCS_UltrA_me_kodika.pptx` | Execution trace of MCS-Ultra with code |
| `handwriting_Examples/` | Hand-worked examples (path5, random10 seed 7, graph 1.1) |
| `benchmarks_thesis.xlsx`, `update_benchmarks_excel.bat` | Benchmark workbook and the script that regenerates it (Windows) |

## Installation

Requires **Python ≥ 3.12**. The core library has no runtime dependencies.

```bash
cd code
pip install -e .            # library + `chordal-mcs` command
pip install -e ".[dev]"     # + pytest, ruff, mypy, coverage
```

## Usage

```bash
# Is vertex 4 an MCS end-vertex of the path P5?
chordal-mcs check-end-vertex data/graphs/path5.edgelist 4 --integers --verbose

# Generate a random connected chordal graph
chordal-mcs generate-chordal --vertices 50 --seed 7 --output my_graph.edgelist

# Run the benchmark suite (results in data/benchmarks/)
chordal-mcs benchmark --suite full
```

Edge-list format: one edge per line, two vertex labels separated by whitespace.

From Python:

```python
from chordal_mcs import path_graph, solve_mcs_end_vertex

result = solve_mcs_end_vertex(path_graph(5), 4)
print(result.is_end_vertex, result.reason)
```

## Tests

```bash
cd code
pytest
```
