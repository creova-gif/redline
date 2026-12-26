"""Postgres-backed Store per db/schema.sql (M2->M3).

Optional dependency: ``psycopg`` is imported at module top — this module
is only loaded by ``srv.run_pg`` and driver-gated tests, keeping
``srv.api`` and the core importable with zero third-party packages.

Org rows (tenants/roles/candidates) are provisioning data seeded via
``db/seed_demo.sql``; FK violations surface as psycopg errors which the
API layer maps to JSON 500 (never a dropped connection).
"""
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from src.audit import AuditEvent
from src.schemas import Assessment, FlawedProposal, ScoreReport, Submission
from srv.store import Store


def connect(dsn: str) -> "PostgresStore":
    """Open a PostgresStore against ``dsn``."""
    conn = psycopg.connect(dsn, autocommit=True)
    return PostgresStore(conn)


class PostgresStore(Store):
    """INSERT-per-record write-through; child tables carry ordinals."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def put_proposal(self, p: FlawedProposal) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO flawed_proposals"
                " (id, library_key, version, domain, title, body, result_tag)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (p.id, p.library_key, p.version, p.domain.value,
                 p.title, p.body, p.result_tag.value),
            )
            cur.executemany(
                "INSERT INTO planted_flaws"
                " (id, proposal_id, kind, severity, anchor_start, anchor_end,"
                "  description, ground_truth_fix)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                [
                    (f.id, p.id, f.kind.value, f.severity.value,
                     f.anchor.start, f.anchor.end, f.description,
                     f.ground_truth_fix)
                    for f in p.flaws
                ],
            )

    def put_assessment(self, a: Assessment) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO assessments"
                " (id, tenant_id, candidate_id, role_id, proposal_id,"
                "  status, assigned_at, due_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status",
                (a.id, a.tenant_id, a.candidate_id, a.role_id, a.proposal_id,
                 a.status.value, a.assigned_at, a.due_at),
            )

    def put_submission(self, s: Submission) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO submissions"
                " (id, tenant_id, assessment_id, submitted_at)"
                " VALUES (%s, %s, %s, %s)",
                (s.id, s.tenant_id, s.assessment_id, s.submitted_at),
            )
            cur.executemany(
                "INSERT INTO edits"
                " (submission_id, ordinal, kind, anchor_start, anchor_end,"
                "  before_text, after_text, at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (s.id, i, e.kind.value, e.anchor.start, e.anchor.end,
                     e.before, e.after, e.at)
                    for i, e in enumerate(s.edits)
                ],
            )
            cur.executemany(
                "INSERT INTO comments"
                " (submission_id, ordinal, anchor_start, anchor_end, text, at)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (s.id, i, c.anchor.start, c.anchor.end, c.text, c.at)
                    for i, c in enumerate(s.comments)
                ],
            )
            cur.executemany(
                "INSERT INTO telemetry_events"
                " (submission_id, ordinal, kind, at, payload_hash)"
                " VALUES (%s, %s, %s, %s, %s)",
                [
                    (s.id, i, t.kind.value, t.at, t.payload_hash)
                    for i, t in enumerate(s.telemetry)
                ],
            )

    def put_report(self, r: ScoreReport) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO score_reports"
                " (id, tenant_id, assessment_id, rubric_version, result_tag,"
                "  created_at)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (r.id, r.tenant_id, r.assessment_id, r.rubric_version,
                 r.result_tag.value, r.created_at),
            )
            cur.executemany(
                "INSERT INTO rubric_scores"
                " (report_id, dimension, score, max_score, evidence)"
                " VALUES (%s, %s, %s, %s, %s)",
                [
                    (r.id, sc.dimension.value, sc.score, sc.max_score,
                     Jsonb(list(sc.evidence)))
                    for sc in r.scores
                ],
            )

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None:
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO audit_events"
                " (seq, at, actor, action, entity_type, entity_id, tenant_id,"
                "  payload, prev_digest, digest)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (e.seq, e.at, e.actor, e.action, e.entity_type,
                     e.entity_id, e.tenant_id, Jsonb(dict(e.payload)),
                     e.prev_digest, e.digest)
                    for e in events
                ],
            )

    def apply_schema(self, ddl: str) -> None:
        """Apply DDL text (e.g. contents of db/schema.sql)."""
        self._conn.execute(ddl)

    def health(self) -> dict[str, Any]:
        row = self._conn.execute(
            "SELECT count(*) FROM audit_events"
        ).fetchone()
        return {"ok": True, "audit_events": row[0] if row else 0}
