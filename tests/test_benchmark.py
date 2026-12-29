import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from benchmark import run, summarize
from evaluate_report import matches_detail, matches_lead, replay
from tests.test_investigation import CASE, ROOT, model


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / CASE.name
        shutil.copytree(CASE, self.case, ignore=shutil.ignore_patterns("solution.json"))
        self.timeline = json.loads((ROOT / "examples/case_01_timeline.json").read_text())

    def test_fresh_proposals_and_grading_only_after_predictions(self):
        generate = Mock(side_effect=model("orange strip"))
        reports = run(self.case, self.timeline, generate, 2)
        proposals = [c for c in generate.call_args_list if "actor_line" in c.args[2]["properties"]]
        self.assertEqual(len(proposals), 2)
        self.assertIsNone(summarize(self.case, reports)["actor_correct"])
        key = {"must_find": {"culprit": "Nalin Vardhan", "authorized": False}}
        (self.case / "solution.json").write_text(json.dumps(key))
        reports += run(self.case, self.timeline, Mock(side_effect=RuntimeError("offline")), 1)
        reports += run(self.case, self.timeline, model("nothing matches"), 1)
        result = summarize(self.case, reports)
        self.assertEqual(result["runs"], 4)
        self.assertEqual(result["actor_correct"], 2)
        self.assertEqual(result["all_checks_passed"], 2)
        self.assertEqual(result["trials"][2]["error"], "offline")
        self.assertIn("culprit", result["trials"][3]["missed"])

    def test_unused_replies_and_empty_benchmark_rejected(self):
        generate = model("orange strip")
        with self.assertRaises(ValueError):
            run(self.case, self.timeline, generate, 0)
        report = run(self.case, self.timeline, generate, 1)[0]
        report["model_responses"].append(None)
        with self.assertRaisesRegex(ValueError, "extra"):
            replay(self.case, report)

    def test_phrase_labels_do_not_change_identifier_or_boolean_grading(self):
        self.assertTrue(matches_detail("the delivery truck", "delivery_truck"))
        self.assertTrue(matches_detail("Delivery truck", "delivery_truck"))
        for answer in ("truck", "delivery", "the wrong delivery truck", "delivery truck crate"):
            self.assertFalse(matches_detail(answer, "delivery_truck"))
        self.assertFalse(matches_detail("ab 42", "AB_42"))
        self.assertFalse(matches_detail("ab-42", "AB-42"))
        self.assertFalse(matches_detail(0, False))

    def test_matching_person_cannot_substitute_for_a_required_identifier_or_source(self):
        clue = dict(document_id="C", exact_quote="Rae collected the parcel.")
        support = dict(document_id="D", exact_quote="Parcel receipt AB-13.")
        reference = dict(citations=[clue], supporting_citations=[support])
        target = dict(who="Rae", job="AB-13")
        lead = dict(who="Rae", clue="C:2", refs=["D:4"], identifier="AB-13")
        report = dict(false_lead=lead, citations={"C:2": clue, "D:4": support})
        self.assertTrue(matches_lead(report, target, reference))
        for change in ({"identifier": "AB-12"}, {"identifier": None}, {"refs": ["C:2"]},
                       {"clue": "D:4"}, {"who": "Alex"}):
            changed = report | {"false_lead": lead | change}
            self.assertFalse(matches_lead(changed, target, reference))
