"""Check citation coverage independently of the model."""

import unittest
from copy import deepcopy
from pathlib import Path

from evaluate_conflicts import evaluate_conflicts
from retrieval import EvidenceIndex

CASE = Path(__file__).resolve().parents[1] / "cases/case_01"


class ConflictEvaluationTests(unittest.TestCase):
    def setUp(self):
        sources = EvidenceIndex(CASE).passages
        self.finding = {
            "statement": "No, I didn't go back into Cedar.",
            "claim": sources["E02:17"].citation(),
            "counter_evidence": [sources["E05:14"].citation(), sources["E05:18"].citation()],
        }
        self.report = {"case_id": CASE.name, "contradictions": [self.finding]}

    def test_both_sides_are_required(self):
        rows, extra = evaluate_conflicts(CASE, self.report)
        self.assertEqual([(ref, i) for ref, _, i in rows], [("C01", 0), ("C02", None)])
        self.assertEqual(extra, [])
        self.finding["counter_evidence"].pop()
        rows, extra = evaluate_conflicts(CASE, self.report)
        self.assertTrue(all(i is None for _, _, i in rows))
        self.assertEqual(extra, [0])

    def test_duplicate_claim_or_wrong_case(self):
        with self.assertRaises(ValueError):
            evaluate_conflicts(CASE, self.report | {"case_id": "other"})
        self.report["contradictions"].append(deepcopy(self.finding))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            evaluate_conflicts(CASE, self.report)

    def test_fabricated_and_misattributed_citations(self):
        for field in ("claim", "counter_evidence"):
            with self.subTest(field=field):
                report = deepcopy(self.report)
                item = report["contradictions"][0][field]
                if field == "claim":
                    item["exact_quote"] += " Invented."
                else:
                    item[0]["source_filename"] = "somewhere_else.txt"
                with self.assertRaisesRegex(ValueError, "citation"):
                    evaluate_conflicts(CASE, report)
        self.finding["statement"] = "I saw nothing."
        with self.assertRaisesRegex(ValueError, "Statement"):
            evaluate_conflicts(CASE, self.report)
