import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from investigate import investigate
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
        # A partial extraction remains available to the offline evaluator only.
        validate_timeline(self.case, report)
        with self.assertRaisesRegex(ValueError, "issues"):
            EvidenceLinks(self.case, report)
        report["issues"].pop()
        with self.assertRaisesRegex(ValueError, "A2"):
            validate_timeline(self.case, report)

    def test_undated_events_count_towards_document_coverage(self):
        rows = [[event(None, f"Noise {i}.", "unknown")] for i in (1, 2)]
        report = build_timeline(self.case, Mock(side_effect=map(json.dumps, rows)))
        validate_timeline(self.case, report)
        report["undated"].pop()
        with self.assertRaisesRegex(ValueError, "A2"):
            validate_timeline(self.case, report)
        report["undated"].clear()
        with self.assertRaisesRegex(ValueError, "A1, A2"):
            validate_timeline(self.case, report)

    def test_listing_camera_without_events_stops_investigation_before_model_call(self):
        root = Path(__file__).resolve().parents[1]
        report = json.loads((root / "examples/case_01_timeline.json").read_text())
        self.assertIn("E05", report["documents"])
        for group in ("timeline", "undated"):
            report[group] = [e for e in report[group] if e["document_id"] != "E05"]
        generate = Mock()
        with self.assertRaisesRegex(ValueError, "E05"):
            investigate(root / "cases/case_01", report, generate)
        generate.assert_not_called()

    def test_partial_quote_cannot_stand_in_for_an_event(self):
        rows = [[event(None, f"Noise {i}.", "unknown")] for i in (1, 2)]
        report = build_timeline(self.case, Mock(side_effect=map(json.dumps, rows)))
        report["undated"][0]["exact_quote"] = "Noise"
        with self.assertRaisesRegex(ValueError, "complete source line"):
            validate_timeline(self.case, report)

    def test_standing_rules_remain_searchable_without_inventing_events(self):
        rule = "Operators must obtain written approval before changing the dial."
        (self.case / "evidence/A1.txt").write_text("Document ID: A1\nDocument type: Policy\n" + rule)
        other = event(None, "Noise 2.", "unknown")
        report = build_timeline(self.case, Mock(side_effect=["[]", json.dumps([other])]))
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["policy_documents"], ["A1"])
        self.assertEqual(report["timeline"], [])
        self.assertEqual([e["document_id"] for e in report["undated"]], ["A2"])
        links = EvidenceLinks(self.case, report)
        self.assertEqual(links.lines["A1:3"].text, rule)
        self.assertFalse(links.anchors)
        for invalid in ([], ["A1", "A1"], ["A1", "A2"], ["A1", "X"], "A1"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_timeline(self.case, report | {"policy_documents": invalid})

    def test_policy_exception_never_hides_an_extraction_error_or_mixed_document(self):
        rule = "Operators must obtain approval."
        for kind, text, reply in [
            ("Policy", rule, "not JSON"),
            ("Standing instructions", rule, "[{}]"),
            ("Policy", "", "[]"),
            ("Policy", rule + "\n12:00 Jo obtained approval.", "[]"),
            ("Policy", rule + "\nJo adjusted the dial.", "[]"),
            ("Policy", rule + "\nOnly Jo returned at 12:00.", "[]"),
            ("Policy", rule + "\nOnly Jo returned.", "[]"),
            ("Incident report", rule, "[]"),
            ("CCTV notes", "12:00 Jo changed settings.", "[]"),
        ]:
            with self.subTest(kind=kind, text=text, reply=reply):
                path = self.case / "evidence/A1.txt"
                path.write_text(f"Document ID: A1\nDocument type: {kind}\n{text}")
                other = event(None, "Noise 2.", "unknown")
                def generate(instructions, body, schema):
                    return reply if "Document ID: A1" in body else json.dumps([other])

                report = build_timeline(self.case, generate)
                self.assertEqual([i["document_id"] for i in report["issues"]], ["A1"])
                self.assertFalse(report.get("policy_documents"))
                with self.assertRaises(ValueError):
                    validate_timeline(self.case, report | {"policy_documents": ["A1"]})

    def test_saved_policy_exemption_is_rechecked_against_current_source(self):
        path = self.case / "evidence/A1.txt"
        path.write_text("Document ID: A1\nDocument type: Standing instructions\nEvery shift requires approval.")
        other = event(None, "Noise 2.", "unknown")
        report = build_timeline(self.case, Mock(side_effect=["[]", json.dumps([other])]))
        self.assertEqual(report["issues"], [])
        path.write_text(path.read_text() + "\n09:07 Jo signed in.")
        with self.assertRaisesRegex(ValueError, "A1"):
            validate_timeline(self.case, report)
