"""Contract tests for redline core schemas (Day 1)."""
import dataclasses
import unittest

from src.schemas import (
    Assessment,
    AssessmentStatus,
    Candidate,
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    Role,
    RubricDimension,
    RubricScore,
    SchemaError,
    ScoreReport,
    Severity,
    Span,
    Submission,
    TelemetryEvent,
    TelemetryKind,
    Tenant,
    from_dict,
    to_dict,
)

BODY = "Proposal: consolidate freight onto carrier X to cut cost 40%."
FLAW = PlantedFlaw(
    id="flaw-1",
    kind=FlawKind.UNIT_ERROR,
    severity=Severity.CRITICAL,
    anchor=Span(start=45, end=52),
    description="Savings figure uses wrong units (per-week vs per-year).",
    ground_truth_fix="Correct figure is ~8% annualized.",
)


def make_proposal(flaws=(FLAW,)) -> FlawedProposal:
    return FlawedProposal(
        id="prop-1",
        library_key="freight/consolidation-memo",
        version=1,
        domain=Domain.FREIGHT,
        title="Lane consolidation memo",
        body=BODY,
        flaws=flaws,
        result_tag=ResultTag.SYNTHETIC,
    )


def make_submission() -> Submission:
    return Submission(
        id="sub-1",
        tenant_id="t-1",
        assessment_id="a-1",
        submitted_at="2026-12-25T10:00:00Z",
        edits=(
            Edit(
                kind=EditKind.REPLACE,
                anchor=Span(45, 52),
                before="40%",
                after="8%",
                at="2026-12-25T09:59:00Z",
            ),
        ),
        comments=(
            Comment(anchor=Span(45, 52), text="Units look wrong here.", at="2026-12-25T09:50:00Z"),
        ),
        telemetry=(
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T09:55:00Z",
                payload_hash="b" * 64,
            ),
        ),
    )


def make_report() -> ScoreReport:
    return ScoreReport(
        id="sr-1",
        tenant_id="t-1",
        assessment_id="a-1",
        rubric_version="rubric-1.0",
        scores=(
            RubricScore(dimension=RubricDimension.QUESTIONED, score=1.0),
            RubricScore(dimension=RubricDimension.FIXED, score=0.8),
            RubricScore(dimension=RubricDimension.DIRECTED_AI, score=0.6),
        ),
        result_tag=ResultTag.SYNTHETIC,
        created_at="2026-12-25T11:00:00Z",
    )


class TestValidationContracts(unittest.TestCase):
    def test_span_requires_nonempty_range(self):
        with self.assertRaises(SchemaError):
            Span(10, 10)
        with self.assertRaises(SchemaError):
            Span(-1, 5)

    def test_proposal_requires_one_or_two_flaws(self):
        with self.assertRaises(SchemaError):
            make_proposal(flaws=())
        third = dataclasses.replace(FLAW, id="flaw-3", kind=FlawKind.LOGIC_GAP)
        with self.assertRaises(SchemaError):
            make_proposal(flaws=(FLAW, dataclasses.replace(FLAW, id="flaw-2"), third))

    def test_proposal_flaw_ids_unique(self):
        dup = dataclasses.replace(FLAW, kind=FlawKind.FACTUAL_ERROR)
        with self.assertRaises(SchemaError):
            make_proposal(flaws=(FLAW, dup))

    def test_proposal_anchor_within_body(self):
        bad = dataclasses.replace(
            FLAW, id="flaw-9", kind=FlawKind.STALE_DATA, anchor=Span(0, len(BODY) + 10)
        )
        with self.assertRaises(SchemaError):
            make_proposal(flaws=(bad,))

    def test_required_fields_reject_empty(self):
        with self.assertRaises(SchemaError):
            Tenant(id="", slug="acme", display_name="Acme", created_at="t")
        with self.assertRaises(SchemaError):
            Candidate(id="c-1", tenant_id="t-1", external_ref=" ", display_name="x")

    def test_enum_fields_reject_plain_strings(self):
        with self.assertRaises(SchemaError):
            Role(id="r-1", tenant_id="t-1", title="Ops", domain="freight", public_slug="ops")
        with self.assertRaises(SchemaError):
            Assessment(
                id="a-1",
                tenant_id="t-1",
                candidate_id="c-1",
                role_id="r-1",
                proposal_id="p-1",
                status="assigned",
                assigned_at="x",
                due_at="y",
            )

    def test_rubric_score_bounds_and_unique_dimensions(self):
        with self.assertRaises(SchemaError):
            RubricScore(dimension=RubricDimension.FIXED, score=1.5)
        with self.assertRaises(SchemaError):
            ScoreReport(
                id="sr-bad",
                tenant_id="t-1",
                assessment_id="a-1",
                rubric_version="v1",
                scores=(
                    RubricScore(dimension=RubricDimension.FIXED, score=0.5),
                    RubricScore(dimension=RubricDimension.FIXED, score=0.7),
                ),
                result_tag=ResultTag.SYNTHETIC,
                created_at="t",
            )

    def test_result_tag_values_match_methodology(self):
        self.assertEqual(
            {t.value for t in ResultTag},
            {"synthetic", "laboratory", "pilot", "production"},
        )


class TestSerializationRoundTrip(unittest.TestCase):
    def test_all_record_types_round_trip(self):
        records = [
            Tenant(id="t-1", slug="acme", display_name="Acme", created_at="2026-12-25T00:00:00Z"),
            Role(id="r-1", tenant_id="t-1", title="Ops Lead", domain=Domain.OPS, public_slug="ops-lead"),
            Candidate(id="c-1", tenant_id="t-1", external_ref="ats:42", display_name="J Doe"),
            make_proposal(),
            Assessment(
                id="a-1",
                tenant_id="t-1",
                candidate_id="c-1",
                role_id="r-1",
                proposal_id="prop-1",
                status=AssessmentStatus.SUBMITTED,
                assigned_at="2026-12-24T00:00:00Z",
                due_at="2026-12-26T00:00:00Z",
            ),
            make_submission(),
            make_report(),
        ]
        for rec in records:
            with self.subTest(type=type(rec).__name__):
                self.assertEqual(from_dict(to_dict(rec)), rec)

    def test_from_dict_rejects_unknown_type(self):
        with self.assertRaises(SchemaError):
            from_dict({"type": "Nope"})

    def test_from_dict_rejects_missing_field(self):
        data = to_dict(make_proposal())
        del data["body"]
        with self.assertRaises(SchemaError):
            from_dict(data)


if __name__ == "__main__":
    unittest.main()
