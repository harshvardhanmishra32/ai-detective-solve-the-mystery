"""Case 3 fixture checks. These do not run during model extraction."""

import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from extraction import load_evidence, schema_for

CASE = Path(__file__).resolve().parents[1] / "cases" / "case_03"


def citations(value):
    if isinstance(value, dict):
        if "exact_quote" in value:
            yield value
        for child in value.values():
            yield from citations(child)
    elif isinstance(value, list):
        for child in value:
            yield from citations(child)


def ward_operators(texts):
    """Join receipt, ARM and camera rows without consulting the reference answer."""
    text = "\n".join(texts)
    completed = re.findall(r"D6 played job (J-\d+) to the Ward 6 list", text)
    jobs = re.findall(r"^(\S+) V2 logged ARM on pad . with take (R\d+) as job (J-\d+)", text, re.M)
    presses = re.findall(r"^(\S+) (.+?) pressed a key at V2", text, re.M)
    return [
        (job, take, person)
        for job in completed
        for clock, take, armed in jobs if armed == job
        for time, person in presses if time == clock
    ]


class CaseThreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {d.document_id: d for d in load_evidence(CASE)}
        cls.texts = {key: d.text for key, d in cls.docs.items()}
        cls.key = json.loads((CASE / "solution.json").read_text(encoding="utf-8"))
        cls.targets = cls.key["must_find"]
        cls.events = {e["event_id"]: e for e in cls.key["true_timeline"]}

    def test_citation_integrity(self):
        self.assertEqual(len(self.docs), 9)
        used = set()
        for c in citations(self.key):
            doc = self.docs[c["document_id"]]
            self.assertEqual(c["source_filename"], doc.filename)
            self.assertTrue(c["exact_quote"].strip())
            self.assertEqual(doc.text.splitlines().count(c["exact_quote"]), 1)
            used.add(doc.document_id)
        self.assertEqual(used, set(self.docs))

    def test_operator_requires_independent_records(self):
        expected = (self.targets["job"], self.targets["take"], self.targets["culprit"])
        self.assertEqual(self.key["culprit"], expected[2])
        self.assertEqual(ward_operators(self.texts.values()), [expected])
        for name, text in self.texts.items():
            with self.subTest(single=name):
                self.assertEqual(ward_operators([text]), [])
        for missing in ("E03", "E04", "E05"):
            with self.subTest(missing=missing):
                remaining = [t for k, t in self.texts.items() if k != missing]
                self.assertEqual(ward_operators(remaining), [])
        self.assertIn("agreed to the second", self.texts["E05"])
        self.assertIn("records each press immediately", self.texts["E06"])

    def test_cancellation_and_edit_preserve_the_right_copy(self):
        journal = self.texts["E03"]
        receipts = self.texts["E04"]
        self.assertIn("take R32 as job J-42", journal)
        self.assertIn("CANCEL for job J-42", journal)
        self.assertIn("cancelled job J-42 for the Ward 6 list before any calls connected", receipts)
        self.assertIn("A waiting job keeps its copy", self.texts["E06"])
        self.assertIs(self.targets["edit_changed_waiting_job"], False)
        self.assertNotIn("CANCEL for job " + self.targets["job"], journal)
        self.assertIn("EDIT on pad A from take R31 to take R32", journal)
        arm, edit, play = (self.events[k]["timestamp"] for k in ("T19", "T21", "T24"))
        self.assertLess(arm, edit)
        self.assertLess(edit, play)

    def test_authorization_depends_on_both_audience_and_take(self):
        take, audience = self.targets["take"], self.targets["audience"]
        self.assertIn(f'played take {take} from the archive and transcribed the line '
                      f'"Meet us at {self.targets["venue"]} ', self.texts["E02"])
        self.assertIn(f'played job {self.targets["job"]} to the {audience} list', self.texts["E04"])
        approvals = re.findall(r"approved take (R\d+) for the (.+?)\.", self.texts["E07"])
        self.assertCountEqual(approvals, [(take, "sound desk extension only"), ("R32", "Ward 6 list")])
        self.assertIn("only two approvals", self.texts["E07"])
        self.assertIs(self.targets["authorized"], (take, audience + " list") in approvals)

    def test_timeline_and_grading_references(self):
        self.assertEqual(len(self.events), len(self.key["true_timeline"]))
        times = [datetime.fromisoformat(e["timestamp"]) for e in self.events.values()]
        self.assertEqual(times, sorted(times))
        for event, time in zip(self.events.values(), times):
            self.assertEqual(time.date().isoformat(), self.key["incident_date"])
            self.assertEqual(time.strftime("%z"), "+0530")
            self.assertTrue(event["citations"][0]["exact_quote"].startswith(time.strftime("%H:%M")))
        targets = self.targets["key_events"]
        self.assertEqual(len(targets), 10)
        self.assertEqual(len(set(t["ref"] for t in targets)), len(targets))
        for t in targets:
            event = self.events[t["ref"]]
            c, = event["citations"]
            eligible = schema_for(self.docs[c["document_id"]])["items"]["properties"]["exact_quote"]["enum"]
            self.assertIn(c["exact_quote"], eligible)
            self.assertIn(t["who"], c["exact_quote"])
            self.assertEqual(event["timestamp"][11:-6], c["exact_quote"].split()[0])

    def test_two_conflicts_and_desk_only_false_lead(self):
        conflicts = {c["contradiction_id"]: c for c in self.key["contradictions"]}
        self.assertCountEqual([t["ref"] for t in self.targets["contradictions"]], ["C01", "C02"])
        for t in self.targets["contradictions"]:
            c = conflicts[t["ref"]]
            self.assertEqual({s["document_id"] for s in c["original_citations"]}, {"E08"})
            sources = {s["document_id"] for s in c["conflicting_citations"]}
            self.assertNotIn("E08", sources)
            self.assertTrue(({"E03", "E05"} if t["ref"] == "C01" else {"E03", "E04", "E06"}) <= sources)
            event = self.events[t["conflicting_event"]]
            self.assertIn(event["citations"][0], c["conflicting_citations"])
        lead, = self.key["misleading_clues"]
        target = self.targets["false_lead"]
        self.assertEqual(lead["misleading_clue_id"], target["ref"])
        self.assertIn(target["who"] + ": I sent the Canal Hall one", lead["citations"][0]["exact_quote"])
        self.assertNotEqual(target["job"], self.targets["job"])
        self.assertTrue(any(f'played job {target["job"]} to the sound desk extension only' in c["exact_quote"]
                            for c in lead["supporting_citations"]))
