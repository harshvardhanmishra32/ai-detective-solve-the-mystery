import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from timeline import build_timeline


def event(when, quote, precision="stated"):
    return {
        "when": when, "precision": precision, "who": None, "where": None,
        "kind": "claim", "what": "Reported a noise", "exact_quote": quote,
    }


class TimelineTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        folder = self.case / "evidence"
        folder.mkdir()
        for number in (1, 2):
            (folder / f"A{number}.txt").write_text(
                f"Document ID: A{number}\nNoise {number}.\nLater.", encoding="utf-8")

    def test_sort_offsets_preserve_estimates_and_conflicts(self):
        later = event("2026-10-14T09:36Z", "Noise 1.", "approximate")
        earlier = event("2026-10-14T15:00+05:30", "Noise 2.")
        same = event("2026-10-14T09:36+00:00", "Later.")
        unknown = event(None, "Later.", "unknown")
        generate = Mock(side_effect=[json.dumps([later, unknown]), json.dumps([earlier, same])])
        report = build_timeline(self.case, generate)
        self.assertEqual([e["exact_quote"] for e in report["timeline"]],
                         ["Noise 2.", "Noise 1.", "Later."])
        self.assertEqual(report["timeline"][1]["precision"], "approximate")
        self.assertIsNone(report["undated"][0]["when"])
        self.assertEqual(report["issues"], [])

    def test_incomplete_run_is_explicit(self):
        generate = Mock(side_effect=["[]", "not JSON"])
        report = build_timeline(self.case, generate)
        self.assertEqual([i["document_id"] for i in report["issues"]], ["A1", "A2"])
        self.assertEqual(report["timeline"], [])
