from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from chordal_mcs import is_chordal
from chordal_mcs.benchmarking import run_research_evaluation, run_runtime_scaling
from chordal_mcs.evaluation_families import generate_family_instance


class EvaluationSuiteTests(unittest.TestCase):
    def test_named_families_generate_chordal_instances(self) -> None:
        for family in (
            "path",
            "complete",
            "split",
            "clique_chain",
            "random_sparse",
            "random_dense",
            "disconnected_mixed",
        ):
            graph = generate_family_instance(family, 8, seed=3).graph
            self.assertTrue(is_chordal(graph))

    def test_runtime_scaling_returns_nonempty_records(self) -> None:
        records = run_runtime_scaling([8, 12], repetitions=2, base_seed=1)
        self.assertEqual(len(records), 2)
        self.assertTrue(all(record.mean_total_ms >= 0.0 for record in records))

    def test_research_evaluation_writes_expected_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = Path(temporary_directory)
            outputs = run_research_evaluation(
                output_dir=output_dir,
                scaling_sizes=[8, 12],
                family_sizes=[8],
                correctness_sizes=[6],
                repetitions=2,
                baseline_repetitions=1,
                base_seed=2,
            )
            self.assertEqual(
                set(outputs),
                {
                    "runtime_scaling",
                    "runtime_breakdown",
                    "family_comparison",
                    "baseline_comparison",
                    "correctness_matrix",
                    "correctness_summary",
                    "correctness_target_summary",
                    "correctness_summary_display",
                    "baseline_speedup_summary",
                    "baseline_speedup_random_sparse",
                    "family_target_summary",
                    "family_target_128",
                    "family_target_128_display",
                    "external_case_summary",
                    "external_transformation_summary",
                    "external_track_summary",
                    "environment",
                },
            )
            for path in outputs.values():
                self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
