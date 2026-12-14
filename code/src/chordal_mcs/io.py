from __future__ import annotations

from pathlib import Path

from .graph import Graph


def read_edge_list(path: str | Path, *, parse_integers: bool = False) -> Graph:
    file_path = Path(path)
    vertices: set[str | int] = set()
    edges: list[tuple[str | int, str | int]] = []

    def parse_token(token: str) -> str | int:
        return int(token) if parse_integers else token

    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) == 1:
            vertices.add(parse_token(parts[0]))
            continue
        if len(parts) != 2:
            raise ValueError(f"Invalid edge-list line: {raw_line!r}")
        left = parse_token(parts[0])
        right = parse_token(parts[1])
        vertices.add(left)
        vertices.add(right)
        edges.append((left, right))

    return Graph.from_edges(edges, vertices=vertices)


def write_edge_list(graph: Graph, path: str | Path) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{left} {right}" for left, right in graph.edges()]
    file_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
