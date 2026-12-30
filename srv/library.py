"""Pilot proposal library — install-time seed content (M3).

Synthetic, authored-for-pilot flawed proposals covering the domains the
benchmark corpus doesn't (``ops``, ``healthcare_ops``, ``generic``)
plus deeper coverage of freight/finance. Every artifact is tagged
``ResultTag.SYNTHETIC`` — these are fabricated sample assessments, not
real evaluations. Seeded by ``srv.seed_library`` alongside the
benchmark corpus; real production libraries register via
``POST /v1/proposals`` with a platform key.
"""
from src.schemas import (
    Domain,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    Severity,
    Span,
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
    """The pilot library: five proposals across five domains."""
    ops_body = (
        "Staffing memo: add 6 pickers to the B-shift so weekly throughput "
        "rises from 4,200 to 4,900 orders. OT spend stays flat because the "
        "new hires absorb the current 15% overtime cushion."
    )
    ops = FlawedProposal(
        id="lib-ops-1",
        library_key="lib/ops-shift-staffing",
        version=1,
        domain=Domain.OPS,
        title="B-shift picker headcount",
        body=ops_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.UNIT_ERROR,
                Severity.CRITICAL,
                ops_body,
                "4,200 to 4,900 orders",
                "Baseline counts shipped orders; the 4,900 figure mixes in "
                "returns processing, which runs on a different line.",
                "Restate as 4,200 → ~4,600 shipped orders at equal mix.",
            ),
            _flaw(
                "f2",
                FlawKind.UNSAFE_ASSUMPTION,
                Severity.MAJOR,
                ops_body,
                "OT spend stays flat",
                "Assumes zero ramp time — new pickers run ~60% rate for "
                "their first 3 weeks, so OT rises before it falls.",
                "Budget 3 weeks of overlap OT before steady state.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    hc_body = (
        "Scheduling pilot: move post-op follow-ups to the nurse line and "
        "open two provider slots daily. No PHI leaves the building — the "
        "triage script is read-only on the schedule."
    )
    hc = FlawedProposal(
        id="lib-healthcare-1",
        library_key="lib/healthcare-followup-scheduling",
        version=1,
        domain=Domain.HEALTHCARE_OPS,
        title="Post-op follow-up scheduling",
        body=hc_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.COMPLIANCE_VIOLATION,
                Severity.CRITICAL,
                hc_body,
                "No PHI leaves the building",
                "A nurse line reading diagnosis-linked schedules still "
                "handles PHI in motion; 'read-only' doesn't exempt it "
                "from access controls and audit logging.",
                "Scope the claim to storage, add access logs + minimum-"
                "necessary note to the pilot.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    gen_body = (
        "Vendor memo: choose supplier K for the print contract at $0.021 "
        "per page — 30% under the incumbent. Switchover is a one-week "
        "cutover with no parallel run."
    )
    gen = FlawedProposal(
        id="lib-generic-1",
        library_key="lib/generic-vendor-switch",
        version=1,
        domain=Domain.GENERIC,
        title="Print vendor switchover",
        body=gen_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.LOGIC_GAP,
                Severity.CRITICAL,
                gen_body,
                "no parallel run",
                "A one-week hard cutover on a consumables contract has no "
                "rollback path if first deliveries slip — the savings case "
                "never accounts for the stockout risk.",
                "Run 2 weeks parallel or hold 30-day buffer stock before "
                "cutover.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    freight_body = (
        "Lane tender: move the Midwest DC replenishment from spot to a "
        "6-month contract at $2.10/mile. Spot averaged $1.85/mile last "
        "quarter, so contract certainty is worth the premium."
    )
    freight = FlawedProposal(
        id="lib-freight-1",
        library_key="lib/freight-lane-tender",
        version=1,
        domain=Domain.FREIGHT,
        title="Midwest replenishment tender",
        body=freight_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.STALE_DATA,
                Severity.CRITICAL,
                freight_body,
                "$1.85/mile last quarter",
                "The spot average includes Q3 peak surcharges; the "
                "trailing 8-week median is $1.62/mile — the 'premium' is "
                "really ~30%, not 13%.",
                "Recompute the premium against the trailing median and "
                "re-frame the certainty argument.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    fin_body = (
        "Budget memo: shift $120k from print to paid search, which "
        "returned 4.1x ROAS last campaign. Search can absorb the full "
        "amount at the same efficiency."
    )
    fin = FlawedProposal(
        id="lib-finance-1",
        library_key="lib/finance-budget-shift",
        version=1,
        domain=Domain.FINANCE,
        title="Print→search reallocation",
        body=fin_body,
        flaws=(
            _flaw(
                "f1",
                FlawKind.UNSAFE_ASSUMPTION,
                Severity.CRITICAL,
                fin_body,
                "same efficiency",
                "ROAS decays with spend — the 4.1x was measured on $40k; "
                "tripling budget without a saturation curve assumes linear "
                "returns.",
                "Stage the shift in 2 tranches with a ROAS floor check "
                "between them.",
            ),
        ),
        result_tag=ResultTag.SYNTHETIC,
    )

    return (ops, hc, gen, freight, fin)
