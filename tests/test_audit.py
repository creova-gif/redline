"""Contract tests for the tamper-evident audit log (Day 2)."""
import dataclasses
import json
import unittest

from src.audit import GENESIS_DIGEST, AuditLog


def append_two(log: AuditLog) -> None:
    log.append(
        at="2026-12-25T10:00:00Z",
        actor="system",
        action="proposal.registered",
        entity_type="FlawedProposal",
        entity_id="prop-1",
        tenant_id="",
        payload={"library_key": "k", "version": "1"},
    )
    log.append(
        at="2026-12-25T10:05:00Z",
        actor="recruiter-1",
        action="assessment.assigned",
        entity_type="Assessment",
        entity_id="a-1",
        tenant_id="t-1",
        payload={"candidate_id": "c-1"},
    )


class TestAuditChain(unittest.TestCase):
    def test_chain_links_genesis_and_verifies(self):
        log = AuditLog()
        append_two(log)
        events = list(log)
        self.assertEqual(events[0].prev_digest, GENESIS_DIGEST)
        self.assertEqual(events[1].prev_digest, events[0].digest)
        self.assertEqual([e.seq for e in events], [0, 1])
        self.assertTrue(log.verify())

    def test_deterministic_digests(self):
        a, b = AuditLog(), AuditLog()
        append_two(a)
        append_two(b)
        self.assertEqual([e.digest for e in a], [e.digest for e in b])

    def test_tampered_event_breaks_verification(self):
        log = AuditLog()
        append_two(log)
        first, second = list(log)
        forged = dataclasses.replace(first, action="submission.received")
        tampered = AuditLog.__new__(AuditLog)
        tampered._events = [forged, second]
        self.assertFalse(tampered.verify())

    def test_dropped_event_breaks_verification(self):
        log = AuditLog()
        append_two(log)
        tampered = AuditLog.__new__(AuditLog)
        tampered._events = list(log)[1:]
        self.assertFalse(tampered.verify())

    def test_append_only_growth(self):
        log = AuditLog()
        log.append(
            at="t", actor="a", action="x", entity_type="T",
            entity_id="1", tenant_id="t-1",
        )
        self.assertEqual(len(log), 1)
        self.assertEqual(log.head.seq, 0)

    def test_export_round_trip_preserves_chain(self):
        log = AuditLog()
        append_two(log)
        restored = AuditLog.from_bytes(log.to_bytes())
        self.assertEqual([e.digest for e in restored], [e.digest for e in log])
        self.assertTrue(restored.verify())

    def test_export_is_canonical_json(self):
        log = AuditLog()
        append_two(log)
        doc = json.loads(log.to_bytes())
        self.assertEqual(len(doc), 2)
        self.assertEqual(doc[0]["digest"], next(iter(log)).digest)


if __name__ == "__main__":
    unittest.main()
