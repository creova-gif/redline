"""Held-out eval runner for redline (Day 3).

Executes each labeled case in a fresh ``Engine`` and compares detected
flaw coverage against expert labels. Emits detection metrics per rubric
dimension. Deterministic: re-runs produce identical bytes; the
committed ``evals/report.json`` is the oracle.

Usage: ``python -m evals.run`` regenerates ``evals/report.json``.
"""
import json
from pathlib import Path
from typing import Any

from evals.suite import cases
from src.engine import Engine
from src.schemas import SCHEMA_VERSION, ResultTag, RubricDimension

REPORT_PATH = Path(__file__).with_name("report.json")
REPORT_FORMAT = "redline-eval-report/1"
RUBRIC_VERSION = "rubric-1.0"
T = "2026-12-25T09:00:00Z"


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }


def run_eval() -> dict[str, Any]:
    case_docs: list[dict[str, Any]] = []
    tp = fp = fn = 0  # flaw-detection counts over both dimensions
    ai_errors: list[float] = []

    for case in cases():
        engine = Engine()
        engine.register_proposal(case.proposal, at=T, actor="eval")
        edits, comments, telemetry = case.spec
        assessment = engine.assign(
            tenant_id="eval-tenant",
            candidate_id=f"cand-{case.name}",
            role_id=f"role-{case.proposal.domain.value}",
            proposal_id=case.proposal.id,
            assigned_at=T,
            due_at="2026-12-26T09:00:00Z",
            actor="eval",
        )
        engine.submit(
            assessment.id,
            edits=edits,
            comments=comments,
            telemetry=telemetry,
            submitted_at="2026-12-25T11:10:00Z",
            actor="candidate",
        )
        report = engine.score(
            assessment.id,
            rubric_version=RUBRIC_VERSION,
            created_at="2026-12-25T12:00:00Z",
            actor="eval",
            result_tag=ResultTag.SYNTHETIC,
        )
        scores = {s.dimension: s for s in report.scores}
        got_q = frozenset(scores[RubricDimension.QUESTIONED].evidence)
        got_f = frozenset(scores[RubricDimension.FIXED].evidence)
        got_ai = scores[RubricDimension.DIRECTED_AI].score

        for label_set, detected in (
            (case.expected_questioned, got_q),
            (case.expected_fixed, got_f),
        ):
            tp += len(label_set & detected)
            fp += len(detected - label_set)
            fn += len(label_set - detected)
        ai_errors.append(abs(got_ai - case.expected_directed_ai))

        case_docs.append(
            {
                "case": case.name,
                "proposal_id": case.proposal.id,
                "expected": {
                    "questioned": sorted(case.expected_questioned),
                    "fixed": sorted(case.expected_fixed),
                    "directed_ai": case.expected_directed_ai,
                },
                "detected": {
                    "questioned": sorted(got_q),
                    "fixed": sorted(got_f),
                    "directed_ai": got_ai,
                },
                "questioned_match": got_q == case.expected_questioned,
                "fixed_match": got_f == case.expected_fixed,
                "directed_ai_match": got_ai == case.expected_directed_ai,
            }
        )

    exact = sum(
        1
        for c in case_docs
        if c["questioned_match"] and c["fixed_match"] and c["directed_ai_match"]
    )
    return {
        "format": REPORT_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "result_tag": ResultTag.SYNTHETIC.value,
        "suite": "held-out",
        "cases": case_docs,
        "metrics": {
            "flaw_detection": _prf(tp, fp, fn),
            "directed_ai_mae": round(sum(ai_errors) / len(ai_errors), 6),
            "exact_match_rate": round(exact / len(case_docs), 6),
            "n_cases": len(case_docs),
        },
    }


def canonical_report() -> bytes:
    return json.dumps(
        run_eval(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def main() -> None:
    REPORT_PATH.write_bytes(canonical_report() + b"\n")
    print(f"wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
