import unittest
from copy import deepcopy

from investigation_changes import compare, summary
from tests.test_evidence_update import baseline


class ChangeTests(unittest.TestCase):
    def setUp(self):
        self.old = baseline()
        self.new = deepcopy(self.old)
        self.new["events"]["documents"].append("X")

    def test_unchanged_answer_and_added_support_are_distinct(self):
        delta = compare(self.old, self.new)
        self.assertEqual(delta["conclusions"], {})
        self.assertIn("No change", summary(delta))
        self.new["permission"]["refs"].append("X:3")
        delta = compare(self.old, self.new)
        self.assertFalse(delta["conclusions"]["authorized"]["value_changed"])
        self.assertIn("X:3", summary(delta))

    def test_losing_a_finding_is_not_an_exoneration(self):
        self.new["finding"] = None
        self.new["permission"] = dict(authorized=None, refs=[])
        self.new["conflicts"]["contradictions"].pop()
        delta = compare(self.old, self.new)
        self.assertTrue(delta["conclusions"]["actor"]["value_changed"])
        self.assertIn("False → Unknown", summary(delta))
        self.assertIn("Nalin Vardhan → Unknown", summary(delta))
        self.assertEqual(len(delta["contradictions_removed"]), 1)

    def test_conflict_order_and_citation_order_do_not_change_conclusions(self):
        self.new["conflicts"]["contradictions"].reverse()
        self.new["finding"]["refs"].reverse()
        self.assertIn("No change", summary(compare(self.old, self.new)))

    def test_unrelated_results_rejected(self):
        for report in (self.old, self.new | {"question": "Different question"},
                       self.new | {"case_id": "other"}):
            with self.assertRaises(ValueError):
                compare(self.old, report)
