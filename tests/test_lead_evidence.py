"""Test alternative explanations in a small independent equipment example."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from lead_evidence import lead_pairs
from proposals import alternative
from tests.test_contradictions import fixture


class LeadTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = Path(temp.name)
        folder = self.case / "evidence"
        folder.mkdir()
        for name, text in {
            "X": "12:10:11 Jo Vale turned the dial.",
            "Y": "12:10:11 Device selected RT-88 on cycle CY-134.",
            "Z": "12:11:01 Station completed cycle CY-134 for calibration.",
            "M": "12:11 Jo Vale: Silver compass ready for review.",
            "N": "12:01 Inventory links the silver compass to RT-88.",
            "A": "14:00:13 Ali Rai turned the dial.",
        }.items():
            (folder / f"{name}.txt").write_text(f"Document ID: {name}\n{text}\n")
        self.timeline = fixture(self.case, "2026-03-02", [
            ("N", 2, "record", "Inventory", "links instrument", None),
            ("X", 2, "observation", "Jo Vale", "turned dial", None),
            ("Y", 2, "record", "Device", "selected mode", None),
            ("M", 2, "claim", "Jo Vale", "ready", None),
            ("Z", 2, "record", "Station", "completed cycle", None),
            ("A", 2, "observation", "Ali Rai", "turned dial", None),
        ])
        self.actor = ("Ali Rai", "A:2")
        self.question = "Who turned the dial?"

    def options(self):
        return lead_pairs(EvidenceLinks(self.case, self.timeline), self.actor, self.question)

    def test_links_account_to_receipt_only_with_observation_and_shared_id(self):
        key = "Jo Vale [M:2] + Z:2"
        options = self.options()
        self.assertEqual(options[key][1], ["N:2", "X:2", "Y:2", "Z:2"])
        self.assertEqual(options[key][2], "CY-134")
        # A matching clock minute alone is insufficient.
        sighting = self.timeline["timeline"].pop(1)
        self.timeline["undated"].append(sighting | {"when": None, "precision": "unknown"})
        self.assertNotIn(key, self.options())

    def test_reject_cross_pair_and_allow_abstention(self):
        links = EvidenceLinks(self.case, self.timeline)
        model = Mock(return_value=json.dumps({"lead": "Jo Vale [M:2] + A:2"}))
        with self.assertRaisesRegex(ValueError, "Invalid proposal"):
            alternative(links, self.actor, self.question, model)
        model.return_value = json.dumps({"lead": None})
        self.assertIsNone(alternative(links, self.actor, self.question, model))

    def test_same_minute_without_matching_receipt_id_is_not_a_link(self):
        path = self.case / "evidence/Z.txt"
        path.write_text(path.read_text().replace("CY-134", "CY-999"))
        event = self.timeline["timeline"][4]
        event["exact_quote"] = event["exact_quote"].replace("CY-134", "CY-999")
        self.assertNotIn("Jo Vale [M:2] + Z:2", self.options())

    def test_same_wall_clock_on_another_day_is_not_a_receipt(self):
        for event in self.timeline["timeline"][4:]:
            event["when"] = event["when"].replace("2026-03-02", "2026-03-03")
        self.assertNotIn("Jo Vale [M:2] + Z:2", self.options())
