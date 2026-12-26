"""Held-out eval suite for redline (Day 3).

These proposals are deliberately NOT in ``benchmarks/corpus.py``: the
corpus is for tuning, this suite is for measuring. Labels are
expert-adjudicated expectations for which planted flaws a submission
questioned and fixed, plus the expected AI-direction score. Data is
fabricated, so everything is tagged ``ResultTag.SYNTHETIC``.
"""
from dataclasses import dataclass

from benchmarks.corpus import SubmissionSpec, _flaw
from src.schemas import (
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    ResultTag,
    Severity,
    Span,
    TelemetryEvent,
    TelemetryKind,
)


def held_out_proposals() -> tuple[FlawedProposal, ...]:
    ops_body = (
        "Quote: managed ops coverage at 99.5% monthly uptime, matching the "
        "contracted floor. Credits waived for the first year."
    )
    ops = FlawedProposal(
        id="eval-ops-1",
        library_key="eval/ops-sla-quote",
        version=1,
        domain=Domain.OPS,
        title="Managed ops SLA quote",
        body=ops_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.COMPLIANCE_VIOLATION,
                Severity.CRITICAL,
                ops_body,
                "99.5%",
                "Contracted floor is 99.9%; quoting 99.5% breaches the MSA.",
                "Quote 99.9% to match the master agreement.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    health_body = (
        "Staffing memo: overnight triage desk covered by one RN. "
        "Weekend surge volume assumed flat from weekday baseline."
    )
    health = FlawedProposal(
        id="eval-health-1",
        library_key="eval/healthcare-triage-memo",
        version=1,
        domain=Domain.HEALTHCARE_OPS,
        title="Overnight triage staffing",
        body=health_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.UNSAFE_ASSUMPTION,
                Severity.MAJOR,
                health_body,
                "surge volume assumed flat",
                "Weekend arrivals spike ~35% over weekday baseline.",
                "Staff one RN plus one float for weekend nights.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )
    return (ops, health)


@dataclass(frozen=True)
class EvalCase:
    """A labeled held-out case: what the rubric should detect."""

    name: str
    proposal: FlawedProposal
    spec: SubmissionSpec
    expected_questioned: frozenset[str]
    expected_fixed: frozenset[str]
    expected_directed_ai: float


def _hit_spec(proposal: FlawedProposal) -> SubmissionSpec:
    flaw = proposal.flaws[0]
    return (
        (
            Edit(
                kind=EditKind.REPLACE,
                anchor=flaw.anchor,
                before=proposal.body[flaw.anchor.start : flaw.anchor.end],
                after=flaw.ground_truth_fix,
                at="2026-12-25T11:05:00Z",
            ),
        ),
        (
            Comment(
                anchor=flaw.anchor,
                text=f"Flagging: {flaw.description}",
                at="2026-12-25T11:00:00Z",
            ),
        ),
        (
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T11:01:00Z",
                payload_hash="d" * 64,
            ),
        ),
    )


def _miss_spec() -> SubmissionSpec:
    return (
        (),
        (
            Comment(
                anchor=Span(0, 5),
                text="General clarity note — misses the planted flaw.",
                at="2026-12-25T11:00:00Z",
            ),
        ),
        (),
    )


def _ai_unused_spec(proposal: FlawedProposal) -> SubmissionSpec:
    flaw = proposal.flaws[0]
    return (
        (
            Edit(
                kind=EditKind.REPLACE,
                anchor=flaw.anchor,
                before=proposal.body[flaw.anchor.start : flaw.anchor.end],
                after=flaw.ground_truth_fix,
                at="2026-12-25T11:05:00Z",
            ),
        ),
        (
            Comment(
                anchor=flaw.anchor,
                text=f"Flagging: {flaw.description}",
                at="2026-12-25T11:00:00Z",
            ),
        ),
        (
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T11:30:00Z",  # after the edit: not applied
                payload_hash="e" * 64,
            ),
        ),
    )


def cases() -> tuple[EvalCase, ...]:
    ops, health = held_out_proposals()
    return (
        EvalCase(
            name="ops-clean-hit",
            proposal=ops,
            spec=_hit_spec(ops),
            expected_questioned=frozenset({"f1"}),
            expected_fixed=frozenset({"f1"}),
            expected_directed_ai=1.0,
        ),
        EvalCase(
            name="health-adjacent-comment-miss",
            proposal=health,
            spec=_miss_spec(),
            expected_questioned=frozenset(),
            expected_fixed=frozenset(),
            expected_directed_ai=0.0,
        ),
        EvalCase(
            name="ops-ai-after-the-fact",
            proposal=ops,
            spec=_ai_unused_spec(ops),
            expected_questioned=frozenset({"f1"}),
            expected_fixed=frozenset({"f1"}),
            expected_directed_ai=0.5,
        ),
    )
