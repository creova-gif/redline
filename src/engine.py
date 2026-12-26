"""Primary execution engine for redline (Day 2).

Deterministic, in-memory state machine for the work-sample loop:
register a flawed proposal → assign it to a candidate → accept the
submission → score it against the planted flaws.

Every state transition commits to the ``AuditLog`` (THREAT_MODEL.md
deterministic verification gates). Ids are content-derived via
``stable_id`` so identical inputs reproduce identical state — the same
determinism that powers portable exports.

Rubric v1 is intentionally simple and fully deterministic:

- ``questioned``  — fraction of planted flaws whose anchor overlaps at
  least one candidate comment.
- ``fixed``       — fraction of planted flaws whose anchor overlaps at
  least one content-changing edit (replace/delete where before != after).
- ``directed_ai`` — 0 with no AI telemetry; 1.0 when an AI event
  precedes at least one edit (candidate delegated, then applied); 0.5
  when AI was used but nothing it produced was applied.
"""
import dataclasses
import hashlib
from collections.abc import Iterable
from typing import Any

from .audit import AuditEvent, AuditLog
from .schemas import (
    Assessment,
    AssessmentStatus,
    Comment,
    Edit,
    EditKind,
    FlawedProposal,
    ResultTag,
    RubricDimension,
    RubricScore,
    SchemaError,
    ScoreReport,
    Span,
    Submission,
    TelemetryEvent,
    TelemetryKind,
)


class EngineError(Exception):
    """Raised when an operation violates the assessment lifecycle."""


def stable_id(prefix: str, *parts: Any) -> str:
    """Deterministic content-derived id: ``<prefix>_<sha256[:16]>``."""
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:16]}"


def _overlaps(a: Span, b: Span) -> bool:
    return a.start < b.end and b.start < a.end


def _questioned(proposal: FlawedProposal, submission: Submission) -> tuple[str, ...]:
    return tuple(
        f.id
        for f in proposal.flaws
        if any(_overlaps(c.anchor, f.anchor) for c in submission.comments)
    )


def _fixed(proposal: FlawedProposal, submission: Submission) -> tuple[str, ...]:
    return tuple(
        f.id
        for f in proposal.flaws
        if any(
            _overlaps(e.anchor, f.anchor)
            and (e.kind is EditKind.DELETE or e.before != e.after)
            for e in submission.edits
        )
    )


def _directed_ai(submission: Submission) -> float:
    ai_times = [
        e.at
        for e in submission.telemetry
        if e.kind in (TelemetryKind.AI_PROMPT, TelemetryKind.AI_PASTE)
    ]
    if not ai_times:
        return 0.0
    first_ai = min(ai_times)
    return 1.0 if any(e.at >= first_ai for e in submission.edits) else 0.5


class Engine:
    """In-memory deterministic engine. Storage backends land with Postgres."""

    def __init__(self, audit: AuditLog | None = None) -> None:
        self.audit = audit or AuditLog()
        self.proposals: dict[str, FlawedProposal] = {}
        self.assessments: dict[str, Assessment] = {}
        self.submissions: dict[str, Submission] = {}
        self.reports: dict[str, ScoreReport] = {}

    def hydrate(
        self,
        *,
        proposals: Iterable[FlawedProposal] = (),
        assessments: Iterable[Assessment] = (),
        submissions: Iterable[Submission] = (),
        reports: Iterable[ScoreReport] = (),
        audit_events: Iterable[AuditEvent] = (),
    ) -> None:
        """Restore persisted state on boot (restart durability).

        Loads records verbatim — statuses are trusted from storage,
        but referential and status consistency are enforced, and
        ``AuditLog`` re-verifies the full chain. Corrupt persisted
        state fails boot loudly rather than serving drifted state.
        """
        if self.proposals or self.assessments or self.submissions \
                or self.reports:
            raise EngineError("hydrate requires an empty engine")
        prop_ids = {p.id for p in proposals}
        asmt_by_id = {a.id: a for a in assessments}
        sub_asmt = {s.assessment_id for s in submissions}
        rep_asmt = {r.assessment_id for r in reports}
        for a in asmt_by_id.values():
            if a.proposal_id not in prop_ids:
                raise SchemaError(
                    f"assessment {a.id} references unknown proposal "
                    f"{a.proposal_id}"
                )
            if a.status in (
                AssessmentStatus.SUBMITTED,
                AssessmentStatus.SCORED,
            ) and a.id not in sub_asmt:
                raise SchemaError(
                    f"assessment {a.id} is {a.status.value} with no "
                    "submission"
                )
            if a.status is AssessmentStatus.SCORED and a.id not in rep_asmt:
                raise SchemaError(
                    f"assessment {a.id} is scored with no report"
                )
        for s in submissions:
            if s.assessment_id not in asmt_by_id:
                raise SchemaError(
                    f"submission {s.id} references unknown assessment "
                    f"{s.assessment_id}"
                )
        for r in reports:
            if r.assessment_id not in asmt_by_id:
                raise SchemaError(
                    f"report {r.id} references unknown assessment "
                    f"{r.assessment_id}"
                )
        self.audit = AuditLog(audit_events)
        self.proposals = {p.id: p for p in proposals}
        self.assessments = asmt_by_id
        self.submissions = {s.id: s for s in submissions}
        self.reports = {r.id: r for r in reports}

    def register_proposal(
        self, proposal: FlawedProposal, *, at: str, actor: str
    ) -> FlawedProposal:
        existing = self.proposals.get(proposal.id)
        if existing is not None:
            if existing != proposal:
                raise EngineError(
                    f"proposal id {proposal.id} already registered with different content"
                )
            return existing
        for p in self.proposals.values():
            if (p.library_key, p.version) == (proposal.library_key, proposal.version):
                raise EngineError(
                    f"library_key {proposal.library_key} v{proposal.version} "
                    f"already registered as {p.id}"
                )
        self.proposals[proposal.id] = proposal
        self.audit.append(
            at=at,
            actor=actor,
            action="proposal.registered",
            entity_type="FlawedProposal",
            entity_id=proposal.id,
            tenant_id="",
            payload={
                "library_key": proposal.library_key,
                "version": str(proposal.version),
                "domain": proposal.domain.value,
                "flaw_count": str(len(proposal.flaws)),
            },
        )
        return proposal

    def assign(
        self,
        *,
        tenant_id: str,
        candidate_id: str,
        role_id: str,
        proposal_id: str,
        assigned_at: str,
        due_at: str,
        actor: str,
    ) -> Assessment:
        proposal = self.proposals.get(proposal_id)
        if proposal is None:
            raise EngineError(f"unknown proposal {proposal_id}")
        aid = stable_id(
            "asmt", tenant_id, candidate_id, role_id, proposal_id, assigned_at
        )
        if aid in self.assessments:
            raise EngineError(f"duplicate assignment {aid}")
        assessment = Assessment(
            id=aid,
            tenant_id=tenant_id,
            candidate_id=candidate_id,
            role_id=role_id,
            proposal_id=proposal_id,
            status=AssessmentStatus.ASSIGNED,
            assigned_at=assigned_at,
            due_at=due_at,
        )
        self.assessments[aid] = assessment
        self.audit.append(
            at=assigned_at,
            actor=actor,
            action="assessment.assigned",
            entity_type="Assessment",
            entity_id=aid,
            tenant_id=tenant_id,
            payload={
                "candidate_id": candidate_id,
                "role_id": role_id,
                "proposal_id": proposal_id,
            },
        )
        return assessment

    def submit(
        self,
        assessment_id: str,
        *,
        edits: tuple[Edit, ...] = (),
        comments: tuple[Comment, ...] = (),
        telemetry: tuple[TelemetryEvent, ...] = (),
        submitted_at: str,
        actor: str,
    ) -> Submission:
        assessment = self._require_assessment(assessment_id)
        if assessment.status not in (
            AssessmentStatus.ASSIGNED,
            AssessmentStatus.IN_PROGRESS,
        ):
            raise EngineError(
                f"assessment {assessment_id} is {assessment.status.value}, "
                "cannot accept submission"
            )
        sid = stable_id("sub", assessment_id, submitted_at)
        submission = Submission(
            id=sid,
            tenant_id=assessment.tenant_id,
            assessment_id=assessment_id,
            submitted_at=submitted_at,
            edits=edits,
            comments=comments,
            telemetry=telemetry,
        )
        self.submissions[sid] = submission
        self.assessments[assessment_id] = dataclasses.replace(
            assessment, status=AssessmentStatus.SUBMITTED
        )
        self.audit.append(
            at=submitted_at,
            actor=actor,
            action="submission.received",
            entity_type="Submission",
            entity_id=sid,
            tenant_id=assessment.tenant_id,
            payload={
                "assessment_id": assessment_id,
                "edits": str(len(edits)),
                "comments": str(len(comments)),
                "telemetry_events": str(len(telemetry)),
            },
        )
        return submission

    def score(
        self,
        assessment_id: str,
        *,
        rubric_version: str,
        created_at: str,
        actor: str,
        result_tag: ResultTag = ResultTag.SYNTHETIC,
    ) -> ScoreReport:
        assessment = self._require_assessment(assessment_id)
        if assessment.status is not AssessmentStatus.SUBMITTED:
            raise EngineError(
                f"assessment {assessment_id} is {assessment.status.value}, "
                "cannot score"
            )
        submission = next(
            (s for s in self.submissions.values() if s.assessment_id == assessment_id),
            None,
        )
        if submission is None:
            raise EngineError(
                f"assessment {assessment_id} marked submitted but has no submission"
            )
        proposal = self.proposals[assessment.proposal_id]
        total = len(proposal.flaws)
        asked, repaired = _questioned(proposal, submission), _fixed(
            proposal, submission
        )
        ai = _directed_ai(submission)
        rid = stable_id("report", assessment_id, rubric_version, submission.id)
        report = ScoreReport(
            id=rid,
            tenant_id=assessment.tenant_id,
            assessment_id=assessment_id,
            rubric_version=rubric_version,
            scores=(
                RubricScore(
                    dimension=RubricDimension.QUESTIONED,
                    score=len(asked) / total,
                    evidence=asked,
                ),
                RubricScore(
                    dimension=RubricDimension.FIXED,
                    score=len(repaired) / total,
                    evidence=repaired,
                ),
                RubricScore(
                    dimension=RubricDimension.DIRECTED_AI,
                    score=ai,
                    evidence=tuple(
                        e.payload_hash
                        for e in submission.telemetry
                        if e.kind in (TelemetryKind.AI_PROMPT, TelemetryKind.AI_PASTE)
                    ),
                ),
            ),
            result_tag=result_tag,
            created_at=created_at,
        )
        self.reports[rid] = report
        self.assessments[assessment_id] = dataclasses.replace(
            assessment, status=AssessmentStatus.SCORED
        )
        self.audit.append(
            at=created_at,
            actor=actor,
            action="assessment.scored",
            entity_type="ScoreReport",
            entity_id=rid,
            tenant_id=assessment.tenant_id,
            payload={
                "assessment_id": assessment_id,
                "rubric_version": rubric_version,
                "result_tag": result_tag.value,
                "questioned": f"{len(asked)}/{total}",
                "fixed": f"{len(repaired)}/{total}",
            },
        )
        return report

    def _require_assessment(self, assessment_id: str) -> Assessment:
        try:
            return self.assessments[assessment_id]
        except KeyError:
            raise EngineError(f"unknown assessment {assessment_id}") from None
