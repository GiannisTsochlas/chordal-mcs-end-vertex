from __future__ import annotations

from typing import Mapping

from .graph import Vertex


class ScoreBuckets:
    """Bucket queue for integer scores in the range [0, max_score]."""

    def __init__(self, initial_scores: Mapping[Vertex, int]) -> None:
        if any(score < 0 for score in initial_scores.values()):
            raise ValueError("Scores must be non-negative integers.")
        max_score = max(initial_scores.values(), default=0)
        self._buckets: list[dict[Vertex, None]] = [dict() for _ in range(max_score + 1)]
        self._scores: dict[Vertex, int] = {}
        self._active_max = -1
        for vertex, score in initial_scores.items():
            self._buckets[score][vertex] = None
            self._scores[vertex] = score
            if score > self._active_max:
                self._active_max = score

    def __bool__(self) -> bool:
        return bool(self._scores)

    def __contains__(self, vertex: Vertex) -> bool:
        return vertex in self._scores

    def _ensure_bucket(self, score: int) -> None:
        while score >= len(self._buckets):
            self._buckets.append({})

    def max_score(self) -> int:
        while self._active_max >= 0 and not self._buckets[self._active_max]:
            self._active_max -= 1
        return self._active_max

    def score_of(self, vertex: Vertex) -> int:
        return self._scores[vertex]

    def remove(self, vertex: Vertex) -> int:
        score = self._scores.pop(vertex)
        self._buckets[score].pop(vertex, None)
        return score

    def increase(self, vertex: Vertex, delta: int = 1) -> int:
        if delta < 0:
            raise ValueError("Delta must be non-negative.")
        current_score = self._scores[vertex]
        new_score = current_score + delta
        self._buckets[current_score].pop(vertex, None)
        self._ensure_bucket(new_score)
        self._buckets[new_score][vertex] = None
        self._scores[vertex] = new_score
        if new_score > self._active_max:
            self._active_max = new_score
        return new_score

    def pop_max(self) -> tuple[Vertex, int]:
        current_max = self.max_score()
        if current_max < 0:
            raise IndexError("Cannot pop from an empty bucket queue.")
        vertex, _ = self._buckets[current_max].popitem()
        self._scores.pop(vertex, None)
        return vertex, current_max
