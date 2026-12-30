import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from timeline import build_timeline, validate_timeline


def event(when, quote, precision="stated"):
    return {
        "when": when, "precision": precision, "who": None, "where": None,
        "kind": "observation", "what": "Reported a noise", "exact_quote": quote,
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
        (self.case / "evidence/A1.txt").write_text("Document ID: A1\nAbout 09:36 Noise 1.\nLater.")
        (self.case / "evidence/A2.txt").write_text("Document ID: A2\n15:00 Noise 2.\n09:36 Later.")
        later = event("2026-10-14T09:36Z", "About 09:36 Noise 1.")
        earlier = event("2026-10-14T15:00+05:30", "15:00 Noise 2.")
        same = event("2026-10-14T09:36+00:00", "09:36 Later.")
        unknown = event(None, "Later.", "unknown")
        generate = Mock(side_effect=[json.dumps([later, unknown]), json.dumps([earlier, same])])
        report = build_timeline(self.case, generate)
        self.assertEqual([e["exact_quote"] for e in report["timeline"]],
                         ["15:00 Noise 2.", "About 09:36 Noise 1.", "09:36 Later."])
        self.assertEqual(report["timeline"][1]["precision"], "approximate")
        self.assertIsNone(report["undated"][0]["when"])
        self.assertEqual(report["issues"], [])

    def test_unsupported_claim_time_is_auditable(self):
        claim = event("2026-10-14T10:30Z", "Noise 1.") | {"kind": "claim"}
        generate = Mock(side_effect=[json.dumps([claim]), json.dumps([event(None, "Noise 2.", "unknown")])])
        report = build_timeline(self.case, generate)
        self.assertEqual(report["timeline"], [])
        self.assertEqual(report["undated"][0]["precision"], "unknown")
        review, = report["time_reviews"]
        self.assertEqual(review["proposed_when"], claim["when"])
        self.assertIsNone(review["kept_when"])

    def test_bad_quote_does_not_hide_valid_records(self):
        (self.case / "evidence/A1.txt").write_text("Document ID: A1\n10:30 Noise 1.")
        good = event("2026-10-14T10:30Z", "10:30 Noise 1.")
        bad = event("2026-10-14T10:32Z", "Invented.")
        other = event(None, "Noise 2.", "unknown")
        generate = Mock(side_effect=[json.dumps([good, bad]), json.dumps([other])])
        report = build_timeline(self.case, generate)
        self.assertEqual([e["exact_quote"] for e in report["timeline"]], ["10:30 Noise 1."])
        issue, = report["issues"]
        self.assertEqual((issue["document_id"], issue["index"]), ("A1", 1))
        self.assertIn("quote", issue["reason"])

    def test_wrong_camera_time_is_audited_and_rejected_on_replay(self):
        quote = "18:14:08 Camera observed an exit."
        (self.case / "evidence/A1.txt").write_text("Document ID: A1\n" + quote)
        wrong = event("2026-12-15T18:15:08+05:30", quote)
        other = event(None, "Noise 2.", "unknown")
        report = build_timeline(self.case, Mock(side_effect=map(json.dumps, [[wrong], [other]])))
        self.assertEqual(report["timeline"], [])
        review, = report["time_reviews"]
        self.assertEqual(review["proposed_when"], wrong["when"])
        self.assertIsNone(review["kept_when"])
        validate_timeline(self.case, report)
        report["timeline"].append(report["undated"].pop(0) | wrong)
        with self.assertRaisesRegex(ValueError, "time"):
            validate_timeline(self.case, report)

    def test_repeat_is_flagged_but_distinct_actions_on_one_line_survive(self):
        line = "At 10:30 Sam called. At 10:45 Jo answered."
        (self.case / "evidence/A1.txt").write_text("Document ID: A1\n" + line)
        call = event("2026-10-14T10:30Z", line) | dict(kind="claim", who="Sam", what="Called")
        reply = call | dict(when="2026-10-14T10:45Z", who="Jo", what="Answered")
        other = event(None, "Noise 2.", "unknown")
        generate = Mock(side_effect=[json.dumps([call, call, reply]), json.dumps([other])])
        report = build_timeline(self.case, generate)
        self.assertEqual([e["who"] for e in report["timeline"]], ["Sam", "Jo"])
        issue, = report["issues"]
        self.assertEqual((issue["document_id"], issue["index"]), ("A1", 1))
        self.assertIn("Duplicate event", issue["reason"])

    def test_duplicate_in_saved_timeline_is_rejected(self):
        first = event(None, "Noise 1.", "unknown")
        second = event(None, "Noise 2.", "unknown")
        report = build_timeline(self.case, Mock(side_effect=[json.dumps([first]), json.dumps([second])]))
        report["undated"].append(report["undated"][0].copy())
        with self.assertRaisesRegex(ValueError, "Duplicate event"):
            validate_timeline(self.case, report)

    def test_incomplete_run_is_explicit(self):
        generate = Mock(side_effect=["[]", "not JSON"])
        report = build_timeline(self.case, generate)
        self.assertEqual([i["document_id"] for i in report["issues"]], ["A1", "A2"])
        self.assertEqual(report["timeline"], [])
