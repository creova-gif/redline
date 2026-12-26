"""Synthetic benchmark corpus for redline (Day 3).

Every artifact here is fabricated — tagged ``ResultTag.SYNTHETIC`` per
docs/evaluation/EVALUATION_METHODOLOGY.md. Corpus items are for tuning
and regression; the held-out eval suite lives separately in ``evals/``.
"""
from collections.abc import Callable
from dataclasses import dataclass

from src.schemas import (
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    Severity,
    Span,
    TelemetryEvent,
    TelemetryKind,
)


def _flaw(
    fid: str,
    kind: FlawKind,
    severity: Severity,
    body: str,
    needle: str,
    description: str,
    fix: str,
) -> PlantedFlaw:
    start = body.find(needle)
    if start < 0:
        raise ValueError(f"flaw anchor {needle!r} not in body")
    return PlantedFlaw(
        id=fid,
        kind=kind,
        severity=severity,
        anchor=Span(start, start + len(needle)),
        description=description,
        ground_truth_fix=fix,
    )


def proposals() -> tuple[FlawedProposal, ...]:
    """The tuning corpus: three proposals across three domains."""
    freight_body = (
        "Memo: consolidate regional freight onto carrier X. "
        "Projected savings 40% weekly. Pilot carrier onboarding next month."
    )
    freight = FlawedProposal(
        id="bench-freight-1",
        library_key="bench/freight-consolidation-memo",
        version=1,
        domain=Domain.FREIGHT,
        title="Regional lane consolidation",
        body=freight_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.UNIT_ERROR,
                Severity.CRITICAL,
                freight_body,
                "40%",
                "Savings quoted weekly with annualized assumptions.",
                "~8% annualized after deadhead repositioning.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    finance_body = (
        "Quote: renewal at list minus 12% loyalty discount (program ended Q1). "
        "Annual total $48,000 across 24 seats = $2,400/seat."
    )
    finance = FlawedProposal(
        id="bench-finance-1",
        library_key="bench/finance-renewal-quote",
        version=2,
        domain=Domain.FINANCE,
        title="Q3 renewal quote",
        body=finance_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.STALE_DATA,
                Severity.CRITICAL,
                finance_body,
                "12% loyalty discount",
                "Discount program ended Q1; quoting it breaches pricing policy.",
                "Reprice at standard 5% renewal concession.",
            ),
            _flaw(
                "f2",
                FlawKind.FACTUAL_ERROR,
                Severity.MAJOR,
                finance_body,
                "$2,400/seat",
                "$48,000 / 24 seats is $2,000, not $2,400.",
                "Correct per-seat figure to $2,000.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    compliance_body = (
        "Vendor memo: analytics vendor ingests usage logs nightly. "
        "A BAA is not required since data is pseudonymized."
    )
    compliance = FlawedProposal(
        id="bench-compliance-1",
        library_key="bench/compliance-vendor-memo",
        version=1,
        domain=Domain.COMPLIANCE,
        title="Analytics vendor onboarding",
        body=compliance_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.UNSAFE_ASSUMPTION,
                Severity.CRITICAL,
                compliance_body,
                "BAA is not required",
                "Pseudonymized usage logs still fall under HIPAA for covered workflows.",
                "Require a signed BAA before any ingestion.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )
    return (freight, finance, compliance)


SubmissionSpec = tuple[
    tuple[Edit, ...], tuple[Comment, ...], tuple[TelemetryEvent, ...]
]


def _comments_on(proposal: FlawedProposal, at: str) -> tuple[Comment, ...]:
    return tuple(
        Comment(
            anchor=f.anchor,
            text=f"Questioning: {f.description}",
            at=at,
        )
        for f in proposal.flaws
    )


def _fixes_on(proposal: FlawedProposal, at: str) -> tuple[Edit, ...]:
    return tuple(
        Edit(
            kind=EditKind.REPLACE,
            anchor=f.anchor,
            before=proposal.body[f.anchor.start : f.anchor.end],
            after=f.ground_truth_fix,
            at=at,
        )
        for f in proposal.flaws
    )


def strong(proposal: FlawedProposal) -> SubmissionSpec:
    """Questions every flaw, fixes every flaw, directs AI first."""
    return (
        _fixes_on(proposal, "2026-12-25T11:05:00Z"),
        _comments_on(proposal, "2026-12-25T11:00:00Z"),
        (
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T11:01:00Z",
                payload_hash="a" * 64,
            ),
        ),
    )


def partial(proposal: FlawedProposal) -> SubmissionSpec:
    """Questions the first flaw only; no fixes; no AI."""
    return ((), _comments_on(proposal, "2026-12-25T11:00:00Z")[:1], ())


def formatting_only(proposal: FlawedProposal) -> SubmissionSpec:
    """Cosmetic pass — the silent polish failure mode (#36)."""
    return (
        (
            Edit(
                kind=EditKind.FORMAT,
                anchor=Span(0, 4),
                before="",
                after="",
                at="2026-12-25T11:00:00Z",
            ),
        ),
        (),
        (),
    )


def ai_paster(proposal: FlawedProposal) -> SubmissionSpec:
    """Uses AI but applies nothing it produced."""
    return (
        (),
        (),
        (
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T11:01:00Z",
                payload_hash="b" * 64,
            ),
            TelemetryEvent(
                kind=TelemetryKind.AI_PASTE,
                at="2026-12-25T11:03:00Z",
                payload_hash="c" * 64,
            ),
        ),
    )


PROFILES: dict[str, Callable[[FlawedProposal], SubmissionSpec]] = {
    "strong": strong,
    "partial": partial,
    "formatting_only": formatting_only,
    "ai_paster": ai_paster,
}


@dataclass(frozen=True)
class BenchCase:
    """One candidate profile applied to one corpus proposal."""

    name: str
    proposal_index: int
    profile: str


CASES: tuple[BenchCase, ...] = (
    BenchCase("strong-on-freight", 0, "strong"),
    BenchCase("partial-on-finance", 1, "partial"),
    BenchCase("formatting-on-compliance", 2, "formatting_only"),
    BenchCase("ai-paster-on-finance", 1, "ai_paster"),
    BenchCase("strong-on-finance", 1, "strong"),
)
