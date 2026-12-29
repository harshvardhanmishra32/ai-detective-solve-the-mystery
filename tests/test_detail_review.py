import unittest
from types import SimpleNamespace

from detail_review import candidates, retry_source


class DetailTests(unittest.TestCase):
    def test_offer_only_contiguous_literal_values(self):
        text = "A covered boat, blue roof. Radio ID B-32."
        spans = candidates(text, False)
        self.assertIn("covered boat", spans)
        self.assertNotIn("boat blue", spans)
        self.assertTrue(all(phrase in text for phrase in spans))
        self.assertEqual(candidates(text, True), ["B-32"])
        self.assertFalse(candidates("long " * 100, False))

    def test_multiple_possible_records_do_not_trigger_a_guess(self):
        links = SimpleNamespace(moments={1: {"A", "B", "C"}}, lines={
            r: SimpleNamespace(text=line) for r, line in
            zip("ABC", ["Operator enters", "Sensor S-43", "Sensor S-44"])})
        self.assertIsNone(retry_source(links, "A", [], {"value": "S-22"}))
        self.assertIsNone(retry_source(links, "A", ["B", "C"], {"value": None}))
        self.assertEqual(retry_source(links, "A", ["C"], {"value": "null"}), ("C", False))
        self.assertIsNone(retry_source(links, "A", [], {"value": "S-43"}))
