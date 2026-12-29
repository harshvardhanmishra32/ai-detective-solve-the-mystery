"""Scripted model replies test the verifier. Live evaluation is a separate command."""

import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from proposals import propose_actor

ROOT = Path(__file__).resolve().parents[1]


class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.case = ROOT / "cases/case_01"
        self.question = json.loads((self.case / "question.json").read_text())["question"]
        self.links = EvidenceLinks(self.case, json.loads((ROOT / "examples/case_01_timeline.json").read_text()))

    def answer(self, key, quote):
        return json.dumps({"actor_line": key, "decisive_quote": quote})

    def test_repair_wrong_line_then_accept(self):
        key = "Nalin Vardhan [E05:19]"
        mock = Mock(side_effect=[self.answer(key, self.links.lines["E05:10"].text),
                                 self.answer(key, self.links.lines["E05:19"].text)])
        result, errors = propose_actor(self.links, self.question, mock)
        self.assertEqual(result, ("Nalin Vardhan", "E05:19"))
        self.assertEqual(len(errors), 1)
        self.assertIn(errors[0], mock.call_args.args[1])

    def test_unknown_and_bounded_retries(self):
        mock = Mock(return_value=self.answer("unknown", ""))
        self.assertIsNone(propose_actor(self.links, self.question, mock)[0])
        mock.assert_called_once()
        mock = Mock(return_value=self.answer("Nalin Vardhan [E05:19]", "Invented."))
        self.assertIsNone(propose_actor(self.links, self.question, mock, attempts=2)[0])
        self.assertEqual(mock.call_count, 2)

    def test_only_leading_clock_may_be_omitted(self):
        key = "Nalin Vardhan [E05:19]"
        line = self.links.lines["E05:19"].text
        mock = Mock(side_effect=[self.answer(key, line.split(" ", 2)[2]),
                                 self.answer(key, line.split(" ", 1)[1])])
        result, errors = propose_actor(self.links, self.question, mock)
        self.assertEqual(result, ("Nalin Vardhan", "E05:19"))
        self.assertEqual(len(errors), 1)

    def test_nonexistent_actor_line_rejected(self):
        with self.assertRaises(ValueError):
            propose_actor(self.links, self.question, Mock(return_value=self.answer("Q [Z:8]", "Q")))
