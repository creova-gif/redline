"""Wire contract between the TS editor and the Python engine (M2->M3).

web/lib/schema.ts is the TS half; src/schemas.py is the Python half.
This test pins both sides: the emitted fixture must parse through
``from_dict``, and interface field names must match dataclass fields.
"""
import json
import re
import unittest
from pathlib import Path

from src.schemas import (
    Comment,
    Edit,
    FlawedProposal,
    PlantedFlaw,
    Span,
    Submission,
    TelemetryEvent,
    field_names,
    from_dict,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB = REPO_ROOT / "web"
SCHEMA_TS = WEB / "lib" / "schema.ts"
FIXTURE = WEB / "test" / "fixture.submission.json"
PROPOSAL_FIXTURE = WEB / "public" / "proposal.fixture.json"


def ts_interface_fields(name: str) -> set[str]:
    text = SCHEMA_TS.read_text()
    m = re.search(
        rf"interface {name} \{{(.*?)\}}", text, re.DOTALL | re.MULTILINE
    )
    assert m, f"interface {name} not found in schema.ts"
    return set(re.findall(r"(\w+)\??:", m.group(1)))


class TestWireContract(unittest.TestCase):
    def test_emitted_submission_parses_and_validates(self):
        data = json.loads(FIXTURE.read_text())
        sub = from_dict(data)
        self.assertIsInstance(sub, Submission)
        self.assertEqual(sub.tenant_id, "demo-tenant")
        self.assertTrue(all(isinstance(e, Edit) for e in sub.edits))
        self.assertTrue(all(isinstance(c, Comment) for c in sub.comments))
        self.assertTrue(
            all(isinstance(t, TelemetryEvent) for t in sub.telemetry)
        )
        self.assertEqual(len(sub.telemetry[0].payload_hash), 64)

    def test_proposal_fixture_parses(self):
        prop = from_dict(json.loads(PROPOSAL_FIXTURE.read_text()))
        self.assertIsInstance(prop, FlawedProposal)
        self.assertTrue(all(isinstance(f, PlantedFlaw) for f in prop.flaws))

    def test_interface_fields_match_dataclass_fields(self):
        pairs = {
            "Span": Span,
            "PlantedFlaw": PlantedFlaw,
            "FlawedProposal": FlawedProposal,
            "Edit": Edit,
            "Comment": Comment,
            "TelemetryEvent": TelemetryEvent,
            "Submission": Submission,
        }
        for iface, pytype in pairs.items():
            with self.subTest(interface=iface):
                # TS interfaces carry the "type" wire tag that Python
                # derives from the class name instead of storing.
                ts_fields = ts_interface_fields(iface) - {"type"}
                self.assertEqual(ts_fields, set(field_names(pytype)))

    def test_ts_string_enums_match_python_values(self):
        import src.schemas as s

        text = SCHEMA_TS.read_text()
        for ts_name, enum_cls in (
            ("ResultTag", s.ResultTag),
            ("Domain", s.Domain),
            ("FlawKind", s.FlawKind),
            ("Severity", s.Severity),
            ("AssessmentStatus", s.AssessmentStatus),
            ("EditKind", s.EditKind),
            ("TelemetryKind", s.TelemetryKind),
        ):
            with self.subTest(type=ts_name):
                m = re.search(
                    rf"type {ts_name} =\s*(.*?);", text, re.DOTALL
                )
                self.assertIsNotNone(m, f"{ts_name} not in schema.ts")
                ts_values = set(re.findall(r'"(\w+)"', m.group(1)))
                self.assertEqual(ts_values, {e.value for e in enum_cls})


if __name__ == "__main__":
    unittest.main()
