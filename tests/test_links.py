import json
import unittest
from unittest.mock import Mock
from pathlib import Path
from tempfile import TemporaryDirectory

from evidence_links import EvidenceLinks
from investigate import investigate, markdown
from tests.test_contradictions import fixture


class EvidenceLinkTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        folder = self.case / "evidence"
        folder.mkdir()
        for name, text in {
            "X": "12:10:11 Jo Vale turned the dial.",
            "Y": "12:10:11 P3 changed setting on relay RT-88.",
            "Z": "12:11 RT-88 went offline.",
        }.items():
            (folder / f"{name}.txt").write_text(f"Document ID: {name}\n{text}\n")
        self.timeline = fixture(self.case, "2026-03-02", [
            ("X", 2, "observation", "Jo Vale", "turned a dial", None),
            ("Y", 2, "record", "P3", "changed setting", None),
            ("Z", 2, "record", "RT-88", "went offline", None),
        ])

    def test_link_across_instant_and_identifier_without_nominating_devices(self):
        index = EvidenceLinks(self.case, self.timeline)
        self.assertEqual(list(index.anchors.values()), [("Jo Vale", "X:2")])
        self.assertEqual(index.context("X:2"), ["Y:2", "Z:2"])

    def test_same_clock_on_another_day_does_not_join(self):
        self.timeline["timeline"][0]["when"] = "2026-03-01T12:10:11+05:30"
        self.assertFalse(EvidenceLinks(self.case, self.timeline).context("X:2"))

    def test_reject_changed_line(self):
        self.timeline["timeline"][0]["line_start"] = 1
        with self.assertRaises(ValueError):
            EvidenceLinks(self.case, self.timeline)

    def test_new_question_without_interviews_case_type_or_key(self):
        brief = dict(question="Who turned the dial?", details={
            "relay": "Associated relay", "reason": "Reason for changing the dial"})
        (self.case / "question.json").write_text(json.dumps(brief))
        answers = [
            dict(actor_line="Jo Vale [X:2]", decisive_quote="Jo Vale turned the dial."),
            dict(basis=["Y:2"],
                 relay=dict(value="RT-88", ref="Y:2"), reason=dict(value="repair", ref="X:2")),
        ]
        model = Mock(side_effect=map(json.dumps, answers))
        result = investigate(self.case, self.timeline, model)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result["finding"]["person"], "Jo Vale")
        self.assertEqual(result["finding"]["facts"], {"relay": "RT-88"})
        self.assertEqual(result["labels"]["details"], {"relay": "Inference", "reason": "Unknown"})
        self.assertEqual(result["labels"]["permission"], "Unknown")
        text = markdown(result)
        self.assertIn("**Fact** · “12:10:11 Jo Vale turned the dial.”", text)
        self.assertIn("**Inference** · Relay · RT-88 [Y:2]", text)
        self.assertIn("**Unknown** · Reason remains unresolved.", text)
        self.assertNotIn("repair", text)

    def test_abstention_keeps_unresolved_question_visible(self):
        (self.case / "question.json").write_text('{"question": "Who turned the dial?"}')
        model = Mock(return_value=json.dumps(dict(actor_line="unknown", decisive_quote="")))
        result = investigate(self.case, self.timeline, model)
        self.assertEqual(result["labels"]["finding"], "Unknown")
        self.assertIn("**Unknown** · Insufficient evidence", markdown(result))
        self.assertIn("**Unknown** · Authorization unresolved", markdown(result))

    def test_policy_cannot_supply_the_observed_relay(self):
        source = self.case / "evidence/Y.txt"
        source.write_text(source.read_text() + "Approved relay RT-12 for scheduled testing.\n")
        (self.case / "question.json").write_text(json.dumps({
            "question": "Who turned the dial?", "details": {"relay": "Relay identifier"}}))
        answers = [
            dict(actor_line="Jo Vale [X:2]", decisive_quote="Jo Vale turned the dial."),
            dict(basis=["Y:2"],
                 relay=dict(value="RT-12", ref="Y:3")),
        ]
        model = Mock(side_effect=map(json.dumps, answers))
        with self.assertRaisesRegex(ValueError, "relay.ref"):
            investigate(self.case, self.timeline, model)
        fields = model.call_args.args[2]["properties"]
        self.assertNotIn("Y:3", fields["relay"]["properties"]["ref"]["enum"])
        self.assertNotIn("Y:3", fields["basis"]["items"]["enum"])

    def test_conflicting_serial_rechecked_only_against_synchronized_record(self):
        (self.case / "question.json").write_text(json.dumps({
            "question": "Who turned the dial?", "details": {"relay": "Relay identifier"}}))
        answers = [
            dict(actor_line="Jo Vale [X:2]", decisive_quote="Jo Vale turned the dial."),
            dict(basis=["Y:2"], relay=dict(value="RT-86", ref="Y:2")),
            dict(answer="RT-88"),
        ]
        model = Mock(side_effect=map(json.dumps, answers))
        result = investigate(self.case, self.timeline, model)
        choices = model.call_args.args[2]["properties"]["answer"]["enum"]
        self.assertIn("RT-88", choices)
        self.assertNotIn("RT-86", choices)
        self.assertEqual(result["finding"]["facts"], {"relay": "RT-88"})
        self.assertEqual(result["finding"]["fact_refs"], {"relay": "Y:2"})
