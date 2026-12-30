"""Offline checks for follow-up answers with simulated model selections."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from follow_up import answer, display, matching_conflict
from investigate import investigate
from tests.test_investigation import CASE, ROOT, model


class FollowUpTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / CASE.name
        shutil.copytree(CASE, self.case, ignore=shutil.ignore_patterns("solution.json"))
        timeline = json.loads((ROOT / "examples/case_01_timeline.json").read_text())
        self.report = investigate(self.case, timeline, model("orange strip"))

    def ask(self, question, choice):
        self.generate = Mock(return_value=json.dumps({"choice": choice}))
        return answer(self.case, self.report, question, self.generate)

    def test_authorization_without_key_or_previous_model_transcript(self):
        result = self.ask("Was the removal authorized?", "authorization")
        self.assertEqual(result["label"], "Inference")
        self.assertIn("Unauthorized", result["answer"])
        self.assertIn("I gave no such approval.", result["citations"]["E01:13"]["exact_quote"])
        self.assertIn("[E01:13]", display(result))
        self.generate.assert_called_once()
        self.assertNotIn("decisive_quote", self.generate.call_args.args[1])

    def test_fact_is_a_literal_source_line(self):
        result = self.ask("What was recorded at 18:14:08?", "source E05:19")
        citation = result["citations"]["E05:19"]
        source = (self.case / "evidence" / citation["source_filename"]).read_text()
        self.assertEqual(result["label"], "Fact")
        self.assertEqual(result["answer"], source.splitlines()[18])
        self.assertEqual(citation["line_start"], 19)

    def test_both_sides_of_a_contradiction(self):
        result = self.ask("What contradicts the denial of a return?", "contradiction 2")
        self.assertEqual(result["label"], "Inference")
        self.assertEqual(set(result["citations"]), {"E02:17", "E05:14", "E05:18"})

    def test_return_question_rejects_departure_and_unrelated_choices(self):
        question = "What contradicted Nalin's claim that he did not return?"
        for choice in ("contradiction 1", "authorization", "responsible person", "search"):
            with self.subTest(choice=choice):
                result = self.ask(question, choice)
                self.assertEqual(result["label"], "Unknown")
                self.assertEqual(result["citations"], {})
                self.generate.assert_called_once()
        result = self.ask(question, "contradiction 2")
        self.assertEqual(set(result["citations"]), {"E02:17", "E05:14", "E05:18"})

    def test_departure_question_requires_the_right_dispute_and_time(self):
        for question in ("What contradicts Nalin's stated office departure time?",
                         "What contradicts Nalin's claim that he left at 18:05?"):
            with self.subTest(question=question):
                self.assertEqual(self.ask(question, "contradiction 2")["label"], "Unknown")
                result = self.ask(question, "contradiction 1")
                self.assertEqual(set(result["citations"]), {"E02:13", "E05:20"})
        result = self.ask("What contradicts Nalin's departure at 19:00?", "contradiction 1")
        self.assertEqual(result["label"], "Unknown")
        result = self.ask("What contradicts Nalin's return at 18:05?", "contradiction 1")
        self.assertEqual(result["label"], "Unknown")

    def test_wrong_witness_ambiguous_or_irrelevant_dispute_abstains(self):
        for question in ("What contradicts Ira's denial of a return?",
                         "What contradicted Nalin's claim?", "What was Nalin's motive?",
                         "Was the removal authorized?"):
            with self.subTest(question=question):
                result = self.ask(question, "contradiction 2")
                self.assertEqual(result["label"], "Unknown")
                self.assertEqual(result["citations"], {})

    def test_two_disputed_statements_on_one_line_are_distinct(self):
        claim = {"exact_quote": "Kai: I went first. The parcel went to reception."}
        disputes = [
            dict(type="relative_order", statement="I went first.", claim=claim, counter_evidence=[]),
            dict(type="destination", statement="The parcel went to reception.", claim=claim, counter_evidence=[]),
        ]
        report = {"people": {"Kai": {"conflicts": [1, 2]}}, "conflicts": {"contradictions": disputes}}
        self.assertEqual(matching_conflict(report, "What contradicts Kai's claim about reception?", set()),
                         "contradiction 2")
        self.assertIsNone(matching_conflict(report, "What conflicts with what Kai said?", set()))

    def test_unknown_does_not_invent_a_source(self):
        result = self.ask("What was the motive?", "unknown")
        self.assertEqual(result["label"], "Unknown")
        self.assertEqual(result["citations"], {})

    def test_invalid_id_and_free_text_rejected(self):
        for response in ({"choice": "source X:999"}, {"choice": "unknown", "quote": "invented"}):
            with self.subTest(response=response), self.assertRaisesRegex(ValueError, "Invalid proposal"):
                answer(self.case, self.report, "What did the camera record?",
                       Mock(return_value=json.dumps(response)))

    def test_no_model_call_for_modified_report_or_evidence(self):
        generate = Mock()
        for report in (self.report | {"citations": {}}, self.report | {"finding": None}):
            with self.assertRaises(ValueError):
                answer(self.case, report, "Who removed the laptop?", generate)
        path = next((self.case / "evidence").glob("E05_*"))
        path.write_text(path.read_text().replace("18:14:08", "18:14:09"))
        with self.assertRaises(ValueError):
            answer(self.case, self.report, "When did it happen?", generate)
        generate.assert_not_called()

    def test_numeric_zero_cannot_replace_a_boolean_in_a_saved_report(self):
        self.assertIs(self.report["permission"]["authorized"], False)
        self.report["permission"]["authorized"] = 0
        with self.assertRaisesRegex(ValueError, "differs"):
            self.ask("Was this authorized?", "authorization")
        self.generate.assert_not_called()

    def test_replay_ignores_json_object_key_order(self):
        self.report = json.loads(json.dumps(self.report, sort_keys=True))
        self.assertEqual(self.ask("Was this authorized?", "authorization")["label"], "Inference")

    def test_blank_question_rejected(self):
        with self.assertRaisesRegex(ValueError, "question"):
            self.ask("   ", "unknown")

    def test_missing_timestamp_or_identifier_abstains_before_calling_model(self):
        for question in ("What happened at 19:54:09?", "Who moved item XY-9999?"):
            with self.subTest(question=question):
                result = self.ask(question, "responsible person")
                self.assertEqual(result["label"], "Unknown")
                self.generate.assert_not_called()

    def test_source_search_excludes_disputed_claims_and_wrong_time(self):
        generate = Mock(side_effect=['{"choice":"search"}', '{"choice":"unknown"}'])
        result = answer(self.case, self.report, "Did Nalin go back into Cedar?", generate)
        self.assertEqual(result["label"], "Unknown")
        self.assertEqual(generate.call_count, 2)
        offered = generate.call_args.args[2]["properties"]["choice"]["enum"]
        self.assertNotIn("source E02:17", offered)
        with self.assertRaisesRegex(ValueError, "Invalid proposal"):
            self.ask("What happened at 18:14:08?", "source E05:18")

    def test_false_lead_keeps_sighting_and_explanation_together(self):
        result = self.ask("What explains the black bag?", "false lead")
        self.assertEqual(set(result["citations"]), {"E05:13", "E04:9"})
        self.assertIn("tablet kit", display(result))

    def test_lookup_uses_original_sources_even_when_missing_from_report(self):
        self.assertNotIn("E05:23", self.report["citations"])
        generate = Mock(side_effect=['{"choice":"search"}', '{"choice":"source E05:23"}'])
        result = answer(self.case, self.report, "Which camera shows the doorway continuously?", generate)
        self.assertEqual(result["label"], "Fact")
        self.assertIn("doorway continuously", result["answer"])

    def test_wrong_asset_even_if_the_id_exists_in_the_case(self):
        # An existing badge number cannot substantiate an unrelated grant.
        result = self.ask("Was use of BDG-104 authorized?", "authorization")
        self.assertEqual(result["label"], "Unknown")
        self.generate.assert_called_once()
