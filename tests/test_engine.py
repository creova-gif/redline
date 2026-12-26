"""Contract tests for the redline execution engine (Day 2)."""
import unittest

from src.engine import Engine, EngineError, stable_id
from src.schemas import (
    AssessmentStatus,
    Comment,
    Domain,
    Edit,
    EditKind,
    FlawedProposal,
    FlawKind,
    PlantedFlaw,
    ResultTag,
    RubricDimension,
    Severity,
    Span,
    TelemetryEvent,
    TelemetryKind,
)

BODY = (
    "Memo: consolidate regional freight onto carrier X. "
    "Projected savings 40% weekly. Compliance sign-off assumed."
)
FLAW = PlantedFlaw(
    id="flaw-1",
    kind=FlawKind.UNIT_ERROR,
    severity=Severity.CRITICAL,
    anchor=Span(69, 72),  # "40%"
    description="Savings figure uses wrong units.",
    ground_truth_fix="~8% annualized.",
)

T = "2026-12-25T10:00:00Z"


def make_proposal() -> FlawedProposal:
    return FlawedProposal(
        id="prop-1",
        library_key="freight/consolidation-memo",
        version=1,
        domain=Domain.FREIGHT,
        title="Lane consolidation memo",
        body=BODY,
        flaws=(FLAW,),
    )


def make_engine() -> Engine:
    engine = Engine()
    engine.register_proposal(make_proposal(), at=T, actor="system")
    return engine


def assign(engine: Engine):
    return engine.assign(
        tenant_id="t-1",
        candidate_id="c-1",
        role_id="r-1",
        proposal_id="prop-1",
        assigned_at=T,
        due_at="2026-12-27T00:00:00Z",
        actor="recruiter-1",
    )


def question_and_fix(engine: Engine, assessment_id: str):
    return engine.submit(
        assessment_id,
        comments=(
            Comment(anchor=Span(69, 72), text="Units?", at="2026-12-25T11:00:00Z"),
        ),
        edits=(
            Edit(
                kind=EditKind.REPLACE,
                anchor=Span(69, 72),
                before="40%",
                after="8%",
                at="2026-12-25T11:05:00Z",
            ),
        ),
        telemetry=(
            TelemetryEvent(
                kind=TelemetryKind.AI_PROMPT,
                at="2026-12-25T11:02:00Z",
                payload_hash="a" * 64,
            ),
        ),
        submitted_at="2026-12-25T11:10:00Z",
        actor="candidate",
    )


class TestLifecycle(unittest.TestCase):
    def test_happy_path_assign_submit_score(self):
        engine = make_engine()
        a = assign(engine)
        self.assertEqual(a.status, AssessmentStatus.ASSIGNED)
        sub = question_and_fix(engine, a.id)
        self.assertEqual(
            engine.assessments[a.id].status, AssessmentStatus.SUBMITTED
        )
        report = engine.score(
            a.id, rubric_version="rubric-1.0", created_at=T, actor="scorer"
        )
        self.assertEqual(
            engine.assessments[a.id].status, AssessmentStatus.SCORED
        )
        self.assertEqual(sub.assessment_id, a.id)
        self.assertIn(report.id, engine.reports)

    def test_register_is_idempotent_but_rejects_conflicts(self):
        engine = make_engine()
        same = engine.register_proposal(make_proposal(), at=T, actor="system")
        self.assertEqual(same, make_proposal())
        with self.assertRaises(EngineError):
            engine.register_proposal(
                make_proposal().__class__(**{**make_proposal().__dict__, "id": "prop-2"}),
                at=T, actor="system",
            )

    def test_assign_requires_registered_proposal(self):
        engine = Engine()
        with self.assertRaises(EngineError):
            assign(engine)

    def test_duplicate_assignment_rejected(self):
        engine = make_engine()
        assign(engine)
        with self.assertRaises(EngineError):
            assign(engine)

    def test_stable_id_is_deterministic(self):
        self.assertEqual(stable_id("x", "a", "b"), stable_id("x", "a", "b"))
        self.assertNotEqual(stable_id("x", "a", "b"), stable_id("x", "a", "c"))

    def test_submit_rejects_unknown_and_terminal_states(self):
        engine = make_engine()
        with self.assertRaises(EngineError):
            engine.submit("nope", submitted_at=T, actor="c")
        a = assign(engine)
        question_and_fix(engine, a.id)
        with self.assertRaises(EngineError):
            engine.submit(a.id, submitted_at=T, actor="c")

    def test_score_requires_submission(self):
        engine = make_engine()
        a = assign(engine)
        with self.assertRaises(EngineError):
            engine.score(a.id, rubric_version="v1", created_at=T, actor="s")


class TestDeterministicRubric(unittest.TestCase):
    def test_full_marks_when_questioned_and_fixed(self):
        engine = make_engine()
        a = assign(engine)
        question_and_fix(engine, a.id)
        report = engine.score(
            a.id, rubric_version="v1", created_at=T, actor="s"
        )
        scores = {s.dimension: s for s in report.scores}
        self.assertEqual(scores[RubricDimension.QUESTIONED].score, 1.0)
        self.assertEqual(scores[RubricDimension.FIXED].score, 1.0)
        self.assertEqual(scores[RubricDimension.DIRECTED_AI].score, 1.0)
        self.assertEqual(scores[RubricDimension.QUESTIONED].evidence, ("flaw-1",))
        self.assertEqual(report.result_tag, ResultTag.SYNTHETIC)

    def test_zero_when_candidate_silently_pastes(self):
        engine = make_engine()
        a = assign(engine)
        engine.submit(a.id, submitted_at=T, actor="candidate")
        report = engine.score(
            a.id, rubric_version="v1", created_at=T, actor="s"
        )
        scores = {s.dimension: s for s in report.scores}
        self.assertEqual(scores[RubricDimension.QUESTIONED].score, 0.0)
        self.assertEqual(scores[RubricDimension.FIXED].score, 0.0)
        self.assertEqual(scores[RubricDimension.DIRECTED_AI].score, 0.0)

    def test_edit_outside_flaw_anchor_does_not_count_as_fix(self):
        engine = make_engine()
        a = assign(engine)
        engine.submit(
            a.id,
            edits=(
                Edit(
                    kind=EditKind.REPLACE,
                    anchor=Span(0, 4),
                    before="Memo",
                    after="Note",
                    at=T,
                ),
            ),
            submitted_at=T,
            actor="candidate",
        )
        report = engine.score(
            a.id, rubric_version="v1", created_at=T, actor="s"
        )
        scores = {s.dimension: s for s in report.scores}
        self.assertEqual(scores[RubricDimension.FIXED].score, 0.0)

    def test_ai_used_but_not_applied_scores_half(self):
        engine = make_engine()
        a = assign(engine)
        engine.submit(
            a.id,
            telemetry=(
                TelemetryEvent(
                    kind=TelemetryKind.AI_PROMPT,
                    at="2026-12-25T11:02:00Z",
                    payload_hash="b" * 64,
                ),
            ),
            submitted_at=T,
            actor="candidate",
        )
        report = engine.score(
            a.id, rubric_version="v1", created_at=T, actor="s"
        )
        scores = {s.dimension: s for s in report.scores}
        self.assertEqual(scores[RubricDimension.DIRECTED_AI].score, 0.5)

    def test_same_inputs_same_report(self):
        e1, e2 = make_engine(), make_engine()
        a1, a2 = assign(e1), assign(e2)
        question_and_fix(e1, a1.id)
        question_and_fix(e2, a2.id)
        r1 = e1.score(a1.id, rubric_version="v1", created_at=T, actor="s")
        r2 = e2.score(a2.id, rubric_version="v1", created_at=T, actor="s")
        self.assertEqual(r1, r2)


class TestAuditTrailIntegration(unittest.TestCase):
    def test_every_transition_is_audited(self):
        engine = make_engine()
        a = assign(engine)
        question_and_fix(engine, a.id)
        engine.score(a.id, rubric_version="v1", created_at=T, actor="s")
        actions = [e.action for e in engine.audit]
        self.assertEqual(
            actions,
            [
                "proposal.registered",
                "assessment.assigned",
                "submission.received",
                "assessment.scored",
            ],
        )
        self.assertTrue(engine.audit.verify())

    def test_audit_events_carry_tenant_and_entity(self):
        engine = make_engine()
        a = assign(engine)
        event = list(engine.audit)[-1]
        self.assertEqual(event.tenant_id, "t-1")
        self.assertEqual(event.entity_type, "Assessment")
        self.assertEqual(event.entity_id, a.id)


if __name__ == "__main__":
    unittest.main()
