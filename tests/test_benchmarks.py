"""Reproducibility contracts for the synthetic benchmark (Day 3)."""
import unittest

from benchmarks.corpus import CASES, PROFILES, proposals
from benchmarks.run import REPORT_PATH, canonical_report, run_benchmark


class TestBenchmarkReproducibility(unittest.TestCase):
    def test_report_is_byte_for_byte_deterministic(self):
        self.assertEqual(canonical_report(), canonical_report())

    def test_committed_report_matches_fresh_run(self):
        committed = REPORT_PATH.read_bytes().rstrip(b"\n")
        self.assertEqual(
            committed,
            canonical_report(),
            "benchmarks/report.json is stale — run `python -m benchmarks.run`",
        )

    def test_every_result_tagged_synthetic(self):
        report = run_benchmark()
        self.assertEqual(report["result_tag"], "synthetic")
        for case in report["cases"]:
            self.assertEqual(case["result_tag"], "synthetic")
        for proposal in proposals():
            self.assertEqual(proposal.result_tag.value, "synthetic")

    def test_audit_chain_inside_benchmark_verifies(self):
        report = run_benchmark()
        self.assertTrue(report["audit_verified"])
        # one event per proposal registration + assign/submit/score per case
        self.assertEqual(report["audit_events"], len(proposals()) + 3 * len(CASES))

    def test_corpus_flaws_are_valid_contracts(self):
        for p in proposals():
            self.assertGreaterEqual(len(p.flaws), 1)
            self.assertLessEqual(len(p.flaws), 2)
            for f in p.flaws:
                self.assertLessEqual(f.anchor.end, len(p.body))
                self.assertTrue(p.body[f.anchor.start : f.anchor.end])

    def test_all_case_profiles_exist(self):
        for case in CASES:
            self.assertIn(case.profile, PROFILES)

    def test_scores_cover_all_rubric_dimensions(self):
        report = run_benchmark()
        for case in report["cases"]:
            self.assertEqual(
                set(case["scores"]),
                {"questioned", "fixed", "directed_ai"},
            )
            for s in case["scores"].values():
                self.assertGreaterEqual(s["score"], 0.0)
                self.assertLessEqual(s["score"], 1.0)


if __name__ == "__main__":
    unittest.main()
