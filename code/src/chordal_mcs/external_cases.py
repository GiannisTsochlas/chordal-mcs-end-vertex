from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from .chordal import is_chordal
from .graph import Graph, Vertex, vertex_sort_key

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXTERNAL_DATA_DIR = REPO_ROOT / "data" / "external"


@dataclass(frozen=True)
class ExternalCase:
    """One bounded external case study represented as a chordal benchmark input."""

    track: str
    case_id: str
    case_label: str
    source_name: str
    provenance: str
    input_path: str
    source_kind: str
    source_size: int
    pre_chordal_kind: str
    pre_chordal_graph: Graph
    graph: Graph
    preprocessing_edges_added: int
    completion_edges_added: int
    completion_heuristic: str
    chordal_input_origin: str
    chordal_verified: bool


@dataclass(frozen=True)
class _ExternalCaseSpec:
    track: str
    case_id: str
    case_label: str
    source_name: str
    input_relpath: str
    provenance: str


def _normalized_edge(left: Vertex, right: Vertex) -> tuple[Vertex, Vertex]:
    return tuple(sorted((left, right), key=vertex_sort_key))  # type: ignore[return-value]


def _mutable_adjacency(graph: Graph) -> dict[Vertex, set[Vertex]]:
    return {vertex: set(graph.neighbors(vertex)) for vertex in graph.vertices}


def _fill_edges_needed(adjacency: dict[Vertex, set[Vertex]], vertex: Vertex) -> int:
    neighbors = sorted(adjacency[vertex], key=vertex_sort_key)
    missing = 0
    for left, right in combinations(neighbors, 2):
        if right not in adjacency[left]:
            missing += 1
    return missing


def _min_fill_choice(adjacency: dict[Vertex, set[Vertex]]) -> Vertex:
    return min(
        adjacency,
        key=lambda vertex: (
            _fill_edges_needed(adjacency, vertex),
            len(adjacency[vertex]),
            *vertex_sort_key(vertex),
        ),
    )


def _min_degree_choice(adjacency: dict[Vertex, set[Vertex]]) -> Vertex:
    return min(
        adjacency,
        key=lambda vertex: (
            len(adjacency[vertex]),
            _fill_edges_needed(adjacency, vertex),
            *vertex_sort_key(vertex),
        ),
    )


def _complete_to_chordal(
    graph: Graph,
    chooser,
) -> tuple[Graph, int]:
    adjacency = _mutable_adjacency(graph)
    completed_edges = {_normalized_edge(left, right) for left, right in graph.edges()}
    fill_edges_added = 0

    while adjacency:
        vertex = chooser(adjacency)
        neighbors = sorted(adjacency[vertex], key=vertex_sort_key)
        for left, right in combinations(neighbors, 2):
            if right in adjacency[left]:
                continue
            adjacency[left].add(right)
            adjacency[right].add(left)
            completed_edges.add(_normalized_edge(left, right))
            fill_edges_added += 1

        for neighbor in neighbors:
            adjacency[neighbor].discard(vertex)
        del adjacency[vertex]

    completed_graph = Graph.from_edges(completed_edges, vertices=graph.vertices)
    return (completed_graph, fill_edges_added)


def _read_bif_structure(path: str | Path) -> tuple[tuple[str, ...], tuple[tuple[str, str], ...]]:
    variables: list[str] = []
    arcs: list[tuple[str, str]] = []
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("variable "):
            name = line[len("variable ") :].split("{", 1)[0].strip()
            variables.append(name)
            continue
        if line.startswith("probability "):
            inner = line.partition("(")[2].partition(")")[0].strip()
            if "|" not in inner:
                continue
            child, parents = (part.strip() for part in inner.split("|", 1))
            for parent in (token.strip() for token in parents.split(",")):
                if parent:
                    arcs.append((parent, child))
    return (tuple(variables), tuple(arcs))


def _moralized_graph(vertices: tuple[str, ...], arcs: tuple[tuple[str, str], ...]) -> tuple[Graph, int]:
    edge_set = {_normalized_edge(parent, child) for parent, child in arcs}
    parents_by_child: dict[str, list[str]] = {vertex: [] for vertex in vertices}
    for parent, child in arcs:
        parents_by_child.setdefault(child, []).append(parent)

    moral_edges_added = 0
    for parents in parents_by_child.values():
        unique_parents = sorted(set(parents), key=vertex_sort_key)
        for left, right in combinations(unique_parents, 2):
            edge = _normalized_edge(left, right)
            if edge in edge_set:
                continue
            edge_set.add(edge)
            moral_edges_added += 1

    return (Graph.from_edges(edge_set, vertices=vertices), moral_edges_added)


def _read_matrix_market_graph(path: str | Path) -> tuple[Graph, int]:
    rows = Path(path).read_text(encoding="utf-8").splitlines()
    if not rows:
        raise ValueError(f"Empty Matrix Market file: {path!s}")

    header = rows[0].split()
    if len(header) != 5 or header[0] != "%%MatrixMarket" or header[1] != "matrix" or header[2] != "coordinate":
        raise ValueError(f"Unsupported Matrix Market header in {path!s}.")

    data_lines = [line.strip() for line in rows[1:] if line.strip() and not line.startswith("%")]
    if not data_lines:
        raise ValueError(f"Matrix Market file has no size/data section: {path!s}")

    n_rows, n_cols, entry_count = (int(token) for token in data_lines[0].split())
    if n_rows != n_cols:
        raise ValueError("The sparse case-study loader expects square matrices.")

    edges: set[tuple[int, int]] = set()
    for raw_line in data_lines[1:]:
        tokens = raw_line.split()
        row = int(tokens[0])
        column = int(tokens[1])
        if row == column:
            continue
        edges.add((min(row, column), max(row, column)))

    return (Graph.from_edges(edges, vertices=range(1, n_rows + 1)), entry_count)


def _read_bed_intervals(path: str | Path) -> tuple[tuple[str, int, int, str], ...]:
    intervals: list[tuple[str, int, int, str]] = []
    for index, raw_line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            raise ValueError(f"Invalid BED line {index} in {path!s}: {raw_line!r}")
        chrom = parts[0]
        start = int(parts[1])
        end = int(parts[2])
        if end <= start:
            raise ValueError(f"Invalid interval with non-positive length in {path!s}: {raw_line!r}")
        label = parts[3] if len(parts) >= 4 and parts[3] else f"{chrom}:{start}-{end}"
        unique_label = f"{label}@{chrom}:{start}-{end}"
        intervals.append((chrom, start, end, unique_label))
    return tuple(intervals)


def _interval_overlap_graph(intervals: tuple[tuple[str, int, int, str], ...]) -> Graph:
    vertices = [label for _, _, _, label in intervals]
    edges: list[tuple[str, str]] = []
    for left_index, (left_chrom, left_start, left_end, left_label) in enumerate(intervals):
        for right_chrom, right_start, right_end, right_label in intervals[left_index + 1 :]:
            if left_chrom != right_chrom:
                continue
            if right_start < left_end and left_start < right_end:
                edges.append((left_label, right_label))
    return Graph.from_edges(edges, vertices=vertices)


def _load_bn_case(spec: _ExternalCaseSpec, base_dir: Path) -> ExternalCase:
    input_path = base_dir / spec.input_relpath
    vertices, arcs = _read_bif_structure(input_path)
    moral_graph, moral_edges_added = _moralized_graph(vertices, arcs)
    completed_graph, completion_edges_added = _complete_to_chordal(moral_graph, _min_fill_choice)
    return ExternalCase(
        track=spec.track,
        case_id=spec.case_id,
        case_label=spec.case_label,
        source_name=spec.source_name,
        provenance=spec.provenance,
        input_path=str(input_path.relative_to(REPO_ROOT).as_posix()),
        source_kind="bn_dag",
        source_size=len(arcs),
        pre_chordal_kind="moral_graph",
        pre_chordal_graph=moral_graph,
        graph=completed_graph,
        preprocessing_edges_added=moral_edges_added,
        completion_edges_added=completion_edges_added,
        completion_heuristic="min_fill",
        chordal_input_origin="derived",
        chordal_verified=is_chordal(completed_graph),
    )


def _load_sparse_case(spec: _ExternalCaseSpec, base_dir: Path) -> ExternalCase:
    input_path = base_dir / spec.input_relpath
    pattern_graph, entry_count = _read_matrix_market_graph(input_path)
    completed_graph, completion_edges_added = _complete_to_chordal(pattern_graph, _min_degree_choice)
    return ExternalCase(
        track=spec.track,
        case_id=spec.case_id,
        case_label=spec.case_label,
        source_name=spec.source_name,
        provenance=spec.provenance,
        input_path=str(input_path.relative_to(REPO_ROOT).as_posix()),
        source_kind="matrix_market",
        source_size=entry_count,
        pre_chordal_kind="symmetrized_pattern_graph",
        pre_chordal_graph=pattern_graph,
        graph=completed_graph,
        preprocessing_edges_added=0,
        completion_edges_added=completion_edges_added,
        completion_heuristic="min_degree",
        chordal_input_origin="derived",
        chordal_verified=is_chordal(completed_graph),
    )


def _load_interval_case(spec: _ExternalCaseSpec, base_dir: Path) -> ExternalCase:
    input_path = base_dir / spec.input_relpath
    intervals = _read_bed_intervals(input_path)
    interval_graph = _interval_overlap_graph(intervals)
    return ExternalCase(
        track=spec.track,
        case_id=spec.case_id,
        case_label=spec.case_label,
        source_name=spec.source_name,
        provenance=spec.provenance,
        input_path=str(input_path.relative_to(REPO_ROOT).as_posix()),
        source_kind="ucsc_bed_intervals",
        source_size=len(intervals),
        pre_chordal_kind="interval_overlap_graph",
        pre_chordal_graph=interval_graph,
        graph=interval_graph,
        preprocessing_edges_added=0,
        completion_edges_added=0,
        completion_heuristic="native_interval_overlap",
        chordal_input_origin="native",
        chordal_verified=is_chordal(interval_graph),
    )


def load_external_cases(base_dir: str | Path = DEFAULT_EXTERNAL_DATA_DIR) -> tuple[ExternalCase, ...]:
    """Load the small, fixed external case studies used by the evaluation suite."""

    root = Path(base_dir)
    specs = (
        _ExternalCaseSpec(
            track="bn",
            case_id="asia",
            case_label="asia",
            source_name="Asia",
            input_relpath="bn/asia.bif",
            provenance="bnlearn repository entry for the Lauritzen-Spiegelhalter Asia network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="child",
            case_label="child",
            source_name="Child",
            input_relpath="bn/child.bif",
            provenance="bnlearn repository entry for the CHILD benchmark network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="alarm",
            case_label="alarm",
            source_name="ALARM",
            input_relpath="bn/alarm.bif",
            provenance="bnlearn repository entry for the ALARM monitoring network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="insurance",
            case_label="insurance",
            source_name="INSURANCE",
            input_relpath="bn/insurance.bif",
            provenance="bnlearn repository entry for the INSURANCE benchmark network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="water",
            case_label="water",
            source_name="WATER",
            input_relpath="bn/water.bif",
            provenance="bnlearn repository entry for the WATER wastewater-treatment network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="hailfinder",
            case_label="hailfinder",
            source_name="HAILFINDER",
            input_relpath="bn/hailfinder.bif",
            provenance="bnlearn repository entry for the HAILFINDER severe-weather network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="hepar2",
            case_label="hepar2",
            source_name="HEPAR2",
            input_relpath="bn/hepar2.bif",
            provenance="bnlearn repository entry for the HEPAR2 liver-disorders network.",
        ),
        _ExternalCaseSpec(
            track="bn",
            case_id="win95pts",
            case_label="win95pts",
            source_name="WIN95PTS",
            input_relpath="bn/win95pts.bif",
            provenance="bnlearn repository entry for the WIN95PTS troubleshooting network.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="will57",
            case_label="WILL57",
            source_name="WILL57",
            input_relpath="sparse/will57.mtx",
            provenance="NIST Matrix Market SMTAPE case: Jacobian of an emitter-follower-current switch circuit.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="bcsstk03",
            case_label="BCSSTK03",
            source_name="BCSSTK03",
            input_relpath="sparse/bcsstk03.mtx",
            provenance="NIST Matrix Market BCSSTRUC1 case: small structural-engineering test matrix.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="nos4",
            case_label="NOS4",
            source_name="NOS4",
            input_relpath="sparse/nos4.mtx",
            provenance="NIST Matrix Market LANPRO case: finite-element beam-structure approximation.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="ash85",
            case_label="ASH85",
            source_name="ASH85",
            input_relpath="sparse/ash85.mtx",
            provenance="NIST Matrix Market SMTAPE case: Holland survey least-squares matrix.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="can_61",
            case_label="CAN-61",
            source_name="CAN 61",
            input_relpath="sparse/can_61.mtx",
            provenance="NIST Matrix Market CANNES case: finite-element aircraft-design structure problem.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="dwt_72",
            case_label="DWT-72",
            source_name="DWT 72",
            input_relpath="sparse/dwt_72.mtx",
            provenance="NIST Matrix Market DWT case: grillage finite-element model.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="steam3",
            case_label="STEAM3",
            source_name="STEAM3",
            input_relpath="sparse/steam3.mtx",
            provenance="NIST Matrix Market STEAM case: steam-turbine control problem.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="can_73",
            case_label="CAN-73",
            source_name="CAN 73",
            input_relpath="sparse/can_73.mtx",
            provenance="NIST Matrix Market CANNES case: finite-element aircraft-design structure problem.",
        ),
        _ExternalCaseSpec(
            track="sparse",
            case_id="dwt_87",
            case_label="DWT-87",
            source_name="DWT 87",
            input_relpath="sparse/dwt_87.mtx",
            provenance="NIST Matrix Market DWT case: grillage finite-element model.",
        ),
        _ExternalCaseSpec(
            track="interval",
            case_id="refgene_chr17_dense80",
            case_label="refgene-chr17",
            source_name="UCSC refGene chr17 dense slice",
            input_relpath="interval/refgene_chr17_dense80.bed",
            provenance="Derived from the UCSC hg38 refGene transcript table by taking the densest fixed-size 80-transcript sliding window on chr17.",
        ),
        _ExternalCaseSpec(
            track="interval",
            case_id="refgene_chr19_dense80",
            case_label="refgene-chr19",
            source_name="UCSC refGene chr19 dense slice",
            input_relpath="interval/refgene_chr19_dense80.bed",
            provenance="Derived from the UCSC hg38 refGene transcript table by taking the densest fixed-size 80-transcript sliding window on chr19.",
        ),
        _ExternalCaseSpec(
            track="interval",
            case_id="refgene_chr22_dense80",
            case_label="refgene-chr22",
            source_name="UCSC refGene chr22 dense slice",
            input_relpath="interval/refgene_chr22_dense80.bed",
            provenance="Derived from the UCSC hg38 refGene transcript table by taking the densest fixed-size 80-transcript sliding window on chr22.",
        ),
        _ExternalCaseSpec(
            track="interval",
            case_id="refgene_chrX_medium80",
            case_label="refgene-chrX-medium",
            source_name="UCSC refGene chrX medium-overlap slice",
            input_relpath="interval/refgene_chrX_medium80.bed",
            provenance="Derived from the UCSC hg38 refGene transcript table by taking a fixed-size 80-transcript sliding window on chrX with medium overlap density.",
        ),
        _ExternalCaseSpec(
            track="interval",
            case_id="refgene_chr6_low80",
            case_label="refgene-chr6-low",
            source_name="UCSC refGene chr6 low-overlap slice",
            input_relpath="interval/refgene_chr6_low80.bed",
            provenance="Derived from the UCSC hg38 refGene transcript table by taking a fixed-size 80-transcript sliding window on chr6 with low but non-trivial overlap density.",
        ),
    )

    cases: list[ExternalCase] = []
    for spec in specs:
        if spec.track == "bn":
            cases.append(_load_bn_case(spec, root))
        elif spec.track == "sparse":
            cases.append(_load_sparse_case(spec, root))
        else:
            cases.append(_load_interval_case(spec, root))

    return tuple(cases)
