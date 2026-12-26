"""Deterministic benchmark runner for redline (Day 3).

Runs the full engine pipeline over the synthetic corpus and emits a
canonical JSON report. Re-running must produce identical bytes — the
committed ``report.json`` is the regression oracle. All results are
tagged ``synthetic``: this corpus is fabricated, never real candidate
data.

Usage: ``python -m benchmarks.run`` regenerates ``benchmarks/report.json``.
"""
import json
from pathlib import Path
from typing import Any

from benchmarks.corpus import CASES, PROFILES, proposals
from src.engine import Engine
from src.schemas import SCHEMA_VERSION, ResultTag, RubricDimension

REPORT_PATH = Path(__file__).with_name("report.json")
REPORT_FORMAT = "redline-benchmark-report/1"
RUBRIC_VERSION = "rubric-1.0"

# Fixed clock: determinism comes from injected timestamps, matching the
# engine's no-clock contract.
ASSIGNED_AT = "2026-12-25T09:00:00Z"
DUE_AT = "2026-12-26T09:00:00Z"
SUBMITTED_AT = "2026-12-25T11:10:00Z"
SCORED_AT = "2026-12-25T12:00:00Z"


def run_benchmark() -> dict[str, Any]:
    """Execute every bench case and return the report document."""
    engine = Engine()
    corpus = proposals()
    for p in corpus:
        engine.register_proposal(p, at=ASSIGNED_AT, actor="benchmark")

    case_docs: list[dict[str, Any]] = []
    for case in CASES:
        proposal = corpus[case.proposal_index]
        edits, comments, telemetry = PROFILES[case.profile](proposal)
        assessment = engine.assign(
            tenant_id="bench-tenant",
            candidate_id=f"cand-{case.name}",
            role_id=f"role-{proposal.domain.value}",
            proposal_id=proposal.id,
            assigned_at=ASSIGNED_AT,
            due_at=DUE_AT,
            actor="benchmark",
        )
        submission = engine.submit(
            assessment.id,
            edits=edits,
            comments=comments,
            telemetry=telemetry,
            submitted_at=SUBMITTED_AT,
            actor="candidate",
        )
        report = engine.score(
            assessment.id,
            rubric_version=RUBRIC_VERSION,
            created_at=SCORED_AT,
            actor="benchmark",
            result_tag=ResultTag.SYNTHETIC,
        )
        case_docs.append(
            {
                "case": case.name,
                "profile": case.profile,
                "proposal_id": proposal.id,
                "library_key": proposal.library_key,
                "domain": proposal.domain.value,
                "assessment_id": assessment.id,
                "submission_id": submission.id,
                "report_id": report.id,
                "result_tag": report.result_tag.value,
                "scores": {
                    s.dimension.value: {
                        "score": s.score,
                        "evidence": list(s.evidence),
                    }
                    for s in report.scores
                },
            }
        )

    dims = [d.value for d in RubricDimension]
    aggregates = {
        d: round(
            sum(c["scores"][d]["score"] for c in case_docs) / len(case_docs), 6
        )
        for d in dims
    }
    head = engine.audit.head
    return {
        "format": REPORT_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "result_tag": ResultTag.SYNTHETIC.value,
        "corpus": [
            {
                "proposal_id": p.id,
                "library_key": p.library_key,
                "version": p.version,
                "domain": p.domain.value,
                "flaws": [f.id for f in p.flaws],
            }
            for p in corpus
        ],
        "cases": case_docs,
        "aggregate_mean_scores": aggregates,
        "audit_events": len(engine.audit),
        "audit_head_digest": head.digest if head else None,
        "audit_verified": engine.audit.verify(),
    }


def canonical_report() -> bytes:
    return json.dumps(
        run_benchmark(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def main() -> None:
    REPORT_PATH.write_bytes(canonical_report() + b"\n")
    print(f"wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
