import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evidence_links import EvidenceLinks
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
