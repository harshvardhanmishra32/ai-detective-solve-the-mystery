"""Offline permission checks against the decisive line and the action it covers."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from evidence_trail import check_permission
from investigate import investigate
from tests.test_contradictions import fixture
from tests.test_evidence_update import document


class PermissionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        folder = self.case / "evidence"
        folder.mkdir()
        self.question = "Was the dial adjustment authorized?"
        (self.case / "question.json").write_text(json.dumps({"question": self.question}))
        self.action = "12:10:11 Jo Vale adjusted the dial on RT-88."
        document(folder, "X.txt", self.action)
        document(folder, "Y.txt", "12:10:11 RT-88 recorded a dial adjustment.")

    def policy(self, *lines):
        document(self.case / "evidence", "P.txt", "\n".join(lines))
        self.timeline = fixture(self.case, "2026-03-02", [
            ("X", 2, "observation", "Jo Vale", "adjusted dial", None),
            ("Y", 2, "record", "RT-88", "recorded adjustment", None),
            ("P", 2, "claim", None, "permission record", None),
        ])
        return EvidenceLinks(self.case, self.timeline)

    def run_decision(self, ref, value):
        generate = Mock(side_effect=map(json.dumps, [
            dict(actor_line="Jo Vale [X:2]", decisive_quote=self.action),
            dict(basis=["Y:2"]), dict(authorized=value, ref=ref),
        ]))
        report = investigate(self.case, self.timeline, generate)
        self.assertEqual(report["finding"]["person"], "Jo Vale")
        return report["permission"]["authorized"]

    def test_denial_cannot_borrow_a_negative_from_another_line(self):
        links = self.policy("Dial adjustment approved for Jo Vale.",
                            "No approval for a warehouse transfer.")
        decision = dict(authorized=False, ref="P:2")
        checked = check_permission(links, self.question, decision, ["P:2", "P:3"])
        self.assertIsNone(checked["authorized"])
        self.assertIsNone(self.run_decision("P:2", False))
        self.assertIsNone(self.run_decision("P:3", False))
        self.assertTrue(self.run_decision("P:2", True))

    def test_silence_questions_and_unrelated_negatives_are_inconclusive(self):
        for text in ("Dial adjustment approval requested. No response yet.",
                     "Was the dial adjustment approved?", "Dial adjustment approval was not denied.",
                     "Only one approval entry mentions the dial.", "No approval required for the dial."):
            with self.subTest(text=text):
                self.policy(text)
                for value in (True, False):
                    self.assertIsNone(self.run_decision("P:2", value))

    def test_explicit_denial_survives_but_wrong_serial_does_not(self):
        for text in ("Permission for dial adjustment on RT-88 was denied.",
                     "Dial adjustment on RT-88 prohibited.",
                     "Dial adjustment on RT-88 was not approved.",
                     "No exceptions for dial adjustments on RT-88 were issued."):
            with self.subTest(text=text):
                self.policy(text)
                self.assertIs(self.run_decision("P:2", False), False)
                self.assertIsNone(self.run_decision("P:2", True))
                self.policy(text.replace("RT-88", "RT-89"))
                self.assertIsNone(self.run_decision("P:2", False))

    def test_an_unrestricted_grant_is_not_an_exclusion(self):
        self.policy("Dial adjustment approved for staff.", "Only two approvals were issued.")
        self.assertIsNone(self.run_decision("P:2", False))
        self.assertIsNone(self.run_decision("P:3", False))

    def test_same_operator_and_clock_are_insufficient_for_an_unrelated_decision(self):
        for value, word in [(True, "approved"), (False, "denied")]:
            self.policy(f"12:10:11 Jo Vale was {word} a warehouse transfer.")
            self.assertIsNone(self.run_decision("P:2", value))

    def test_approval_and_unrelated_denial_on_the_same_line_are_ambiguous(self):
        self.policy("Dial adjustment approved. No approval for a warehouse transfer.")
        for value in (True, False):
            self.assertIsNone(self.run_decision("P:2", value))

    def test_exclusive_grant_needs_evidence_of_a_different_recipient_to_exclude(self):
        self.policy("Dial adjustment on RT-88 approved for Jo Vale only.")
        self.assertIsNone(self.run_decision("P:2", False))
        self.assertIs(self.run_decision("P:2", True), True)
        self.policy("Dial adjustment on RT-88 approved for the workshop only.")
        self.assertIsNone(self.run_decision("P:2", False))
        self.assertIsNone(self.run_decision("P:2", True))
