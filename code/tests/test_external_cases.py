from __future__ import annotations

import unittest

from chordal_mcs import is_chordal
from chordal_mcs.external_cases import load_external_cases


class ExternalCaseTests(unittest.TestCase):
    def test_external_cases_load_expected_fixture_set(self) -> None:
        cases = load_external_cases()
        self.assertEqual(
            {case.case_id for case in cases},
            {
                "asia",
                "child",
                "alarm",
                "insurance",
                "water",
                "hailfinder",
                "hepar2",
                "win95pts",
                "will57",
                "bcsstk03",
                "nos4",
                "ash85",
                "can_61",
                "dwt_72",
                "steam3",
                "can_73",
                "dwt_87",
                "refgene_chr17_dense80",
                "refgene_chr19_dense80",
                "refgene_chr22_dense80",
                "refgene_chrX_medium80",
                "refgene_chr6_low80",
            },
        )
        self.assertEqual({case.track for case in cases}, {"bn", "sparse", "interval"})

    def test_external_cases_are_transformed_to_chordal_graphs(self) -> None:
        for case in load_external_cases():
            self.assertTrue(case.chordal_verified)
            self.assertTrue(is_chordal(case.graph))
            self.assertGreaterEqual(case.graph.size, case.pre_chordal_graph.size)

    def test_interval_cases_remain_native_without_completion(self) -> None:
        interval_cases = [case for case in load_external_cases() if case.track == "interval"]
        self.assertEqual(len(interval_cases), 5)
        for case in interval_cases:
            self.assertEqual(case.chordal_input_origin, "native")
            self.assertEqual(case.preprocessing_edges_added, 0)
            self.assertEqual(case.completion_edges_added, 0)
            self.assertEqual(case.graph.size, case.pre_chordal_graph.size)


if __name__ == "__main__":
    unittest.main()
