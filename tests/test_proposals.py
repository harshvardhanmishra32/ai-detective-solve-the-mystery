"""Scripted model replies test the verifier. Live evaluation is a separate command."""

import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from proposals import propose_actor, review
from tests.test_contradictions import BROADCAST_CONTEXT, PACKAGE_CONTEXT, fixture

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

    def test_permission_prompt_keeps_actor_action_and_linked_records(self):
        for case_id, date, actor, rows, expected in [
            ("case_02", "2026-12-10", ("Ira Sahai", "E04:9"), [
                *PACKAGE_CONTEXT,
                ("E02", 9, "claim", "Rishit Mathur", "sealed forms", "bench"),
                ("E03", 9, "record", "H1", "issued ticket", "H1"),
                ("E04", 9, "claim", "Ira Sahai", "passed pouch", "H1"),
                ("E05", 10, "claim", "Rishit Mathur", "witnessed loading", "loading bay"),
                ("E07", 6, "claim", "Ira Sahai", "handed in pouch", None),
            ], ["E03:9", "E05:10", "E05:11"]),
            ("case_03", "2026-12-18", ("Rishit Mathur", "E05:11"), [
                *BROADCAST_CONTEXT,
                ("E03", 9, "record", "V2", "logged ARM", "pad A"),
                ("E05", 11, "observation", "Rishit Mathur", "pressed key", "V2"),
                ("E04", 8, "record", "D6", "played job", "Ward 6"),
                ("E08", 8, "claim", "Rishit Mathur", "denied pressing ARM", None),
            ], ["E03:9", "E04:8"]),
        ]:
            with self.subTest(case=case_id):
                case = ROOT / "cases" / case_id
                links = EvidenceLinks(case, fixture(case, date, rows))
                question = json.loads((case / "question.json").read_text())["question"]
                generate = Mock(side_effect=['{"basis":[]}', '{"authorized":null,"ref":null}'])
                review(links, question, actor, {}, generate)
                _, payload, schema = generate.call_args.args
                self.assertIn("authorized", schema["properties"])
                person, action = actor
                self.assertIn(f"Selected actor: {person} [{action}]", payload)
                for ref in [action, *expected]:
                    self.assertEqual(payload.count(f"[{ref}] {links.lines[ref].text}"), 1)
