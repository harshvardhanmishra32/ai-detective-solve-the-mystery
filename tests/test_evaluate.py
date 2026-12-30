import unittest
from pathlib import Path

from evaluate import evaluate
from extraction import check_event, load_evidence

CASE = Path(__file__).resolve().parents[1] / "cases" / "case_01"


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        docs = load_evidence(CASE)
        self.camera = docs[4]
        self.event = check_event(self.camera, {
            "who": "Nalin Vardhan", "where": "Cedar", "what": "Entered Cedar",
            "when": "2026-12-15T18:12:20+05:30", "kind": "observation",
            "precision": "stated", "exact_quote": self.camera.text.splitlines()[17],
        })
        self.report = {
            "case_id": CASE.name, "documents": [doc.document_id for doc in docs],
            "timeline": [self.event], "undated": [],
            "issues": [{"document_id": d.document_id, "reason": "No events returned"}
                       for d in docs if d != self.camera],
        }

    def test_reference_coverage(self):
        rows = evaluate(CASE, self.report)
        self.assertEqual(len(rows), 6)
        self.assertEqual([ref for ref, _, hits in rows if hits], ["T17"])

    def test_wrong_actor_and_precision(self):
        for change in ({"who": "Unknown"}, {"precision": "approximate"}):
            with self.subTest(change=change):
                rows = evaluate(CASE, self.report | {"timeline": [self.event | change]})
                self.assertFalse(any(hits for _, _, hits in rows))

    def test_wrong_date_or_clock_rejected_before_grading(self):
        for change in ({"when": "2026-12-16T18:12:20+05:30"},
                       {"exact_quote": self.camera.text.splitlines()[18],
                        "line_start": 19, "line_end": 19}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "time"):
                evaluate(CASE, self.report | {"timeline": [self.event | change]})

    def test_rejects_tampered_citation(self):
        self.event["line_start"] = 42
        with self.assertRaisesRegex(ValueError, "metadata"):
            evaluate(CASE, self.report)

    def test_rejects_wrong_order(self):
        self.report["timeline"].append(self.event | {
            "when": "2026-12-15T18:02:40+05:30", "exact_quote": self.camera.text.splitlines()[13],
            "line_start": 14, "line_end": 14, "what": "Left Cedar"})
        with self.assertRaisesRegex(ValueError, "out of order"):
            evaluate(CASE, self.report)
