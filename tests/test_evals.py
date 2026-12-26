"""Contracts for the held-out eval suite (Day 3)."""
import unittest

from benchmarks.corpus import proposals as bench_proposals
from evals.run import REPORT_PATH, canonical_report, run_eval
from evals.suite import cases, held_out_proposals


class TestHeldOutIsolation(unittest.TestCase):
    def test_eval_proposals_not_in_benchmark_corpus(self):
        bench_keys = {p.library_key for p in bench_proposals()}
        for p in held_out_proposals():
            self.assertNotIn(p.library_key, bench_keys)
        self.assertEqual(
            len({p.library_key for p in held_out_proposals()}),
            len(held_out_proposals()),
        )

    def test_labels_cover_every_planted_flaw_domain(self):
        for case in cases():
            flaw_ids = {f.id for f in case.proposal.flaws}
            self.assertTrue(case.expected_questioned <= flaw_ids)
            self.assertTrue(case.expected_fixed <= flaw_ids)


class TestEvalReproducibility(unittest.TestCase):
    def test_report_is_byte_for_byte_deterministic(self):
        self.assertEqual(canonical_report(), canonical_report())

    def test_committed_report_matches_fresh_run(self):
        committed = REPORT_PATH.read_bytes().rstrip(b"\n")
        self.assertEqual(
            committed,
            canonical_report(),
            "evals/report.json is stale — run `python -m evals.run`",
        )

    def test_report_tagged_and_metrics_bounded(self):
        report = run_eval()
        self.assertEqual(report["result_tag"], "synthetic")
        self.assertEqual(report["suite"], "held-out")
        m = report["metrics"]
        for v in m["flaw_detection"].values():
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)
        self.assertGreaterEqual(m["directed_ai_mae"], 0.0)
        self.assertLessEqual(m["exact_match_rate"], 1.0)

    def test_suite_catches_detection_regressions(self):
        # The suite contains a labeled miss: if every case trivially
        # matched, the eval would not be exercising detection.
        labels = [
            (c.expected_questioned, c.expected_fixed) for c in cases()
        ]
        self.assertTrue(any(q == frozenset() for q, _ in labels))


if __name__ == "__main__":
    unittest.main()
