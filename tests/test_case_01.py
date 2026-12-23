"""Reference data checks. Only the evaluator and tests read the answer key."""

import json
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parents[1] / "cases" / "case_01"


def citations(value):
    if isinstance(value, dict):
        if "exact_quote" in value:
            yield value
        for child in value.values():
            yield from citations(child)
    elif isinstance(value, list):
        for child in value:
            yield from citations(child)


class CaseOneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.solution = json.loads((CASE / "solution.json").read_text(encoding="utf-8"))
        cls.expected = cls.solution["must_find"]

    def test_citations_match_all_eight_documents(self):
        files = {p.name: p.read_text(encoding="utf-8") for p in (CASE / "evidence").glob("*.txt")}
        self.assertEqual(len(files), 8)
        used = set()
        for citation in citations(self.solution):
            name = citation["source_filename"]
            self.assertEqual(citation["document_id"], name.split("_")[0])
            self.assertTrue(citation["exact_quote"].strip())
            self.assertIn(citation["exact_quote"], files[name])
            used.add(name)
        self.assertEqual(used, set(files))

    def test_required_findings_have_support(self):
        self.assertEqual(self.expected["culprit"], self.solution["culprit"])
        self.assertIs(self.expected["authorized"], False)
        self.assertTrue(any("I gave no such approval." in c["exact_quote"]
                            for c in self.solution["conclusion"]["citations"]))
        timeline = {e["event_id"]: e for e in self.solution["true_timeline"]}
        events = self.expected["key_events"]
        self.assertEqual([e["ref"] for e in events], ["T13", "T16", "T17", "T19", "T20", "T23"])
        for event in events:
            source = timeline[event["ref"]]
            self.assertTrue(event["action"])
            # First-person statements may identify the speaker only in the header.
            if event["who"].startswith("BDG-"):
                self.assertTrue(any(event["who"] in c["exact_quote"] for c in source["citations"]))
            else:
                self.assertIn(event["who"], source["people"])

    def test_conflicts_and_false_lead(self):
        conflicts = {c["contradiction_id"]: c for c in self.solution["contradictions"]}
        targets = self.expected["contradictions"]
        self.assertEqual([t["ref"] for t in targets], ["C01", "C02"])
        timeline = {e["event_id"]: e for e in self.solution["true_timeline"]}
        for target in targets:
            evidence = conflicts[target["ref"]]["conflicting_citations"]
            event = timeline[target["conflicting_event"]]
            clock = event["timestamp"][11:19]
            self.assertTrue(any(clock in c["exact_quote"] for c in evidence))
        lead = self.expected["false_lead"]
        self.assertEqual(lead["ref"], self.solution["misleading_clues"][0]["misleading_clue_id"])
        self.assertEqual(lead["who"], "Rishit Mathur")
        self.assertEqual((lead["item"], lead["explanation"]), ("black_bag", "approved_tablet_kit"))
