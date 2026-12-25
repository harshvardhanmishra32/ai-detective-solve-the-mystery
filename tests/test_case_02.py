"""Case 2 reference integrity and independent checks on the dispatch trail."""

import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from extraction import load_evidence, schema_for


CASE = Path(__file__).resolve().parents[1] / "cases" / "case_02"


def citations(value):
    if isinstance(value, dict):
        if "exact_quote" in value:
            yield value
        for child in value.values():
            yield from citations(child)
    elif isinstance(value, list):
        for child in value:
            yield from citations(child)


def trace_dispatch(texts):
    """Cross-check this fixture independently of the model and answer key."""
    originals = set()
    handovers = {}
    tickets = []
    loaded = set()
    for line in (line for text in texts for line in text.splitlines()):
        if match := re.search(r"original signed .* consent forms in pouch (\d+)", line):
            originals.add(match[1])
        if match := re.match(r"(\d\d:\d\d:\d\d) (.+?) passed a blue pouch .* at H1", line):
            handovers.setdefault(match[1], []).append(match[2])
        if match := re.match(r"(\S+) H1 issued ticket (D-\d+) for intact seal (\d+)", line):
            tickets.append(match.groups())
        if "van's collection crate" in line:
            loaded.update(re.findall(r"D-\d+", line))
    return [
        (name, seal, ticket)
        for time, ticket, seal in tickets
        if seal in originals and ticket in loaded
        for name in handovers.get(time, [])
    ]


class CaseTwoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {doc.document_id: doc for doc in load_evidence(CASE)}
        cls.key = json.loads((CASE / "solution.json").read_text(encoding="utf-8"))
        cls.targets = cls.key["must_find"]

    def test_source_fidelity(self):
        used = set()
        for citation in citations(self.key):
            doc = self.docs[citation["document_id"]]
            self.assertEqual(doc.filename, citation["source_filename"])
            quote = citation["exact_quote"]
            self.assertTrue(quote.strip())
            self.assertEqual(doc.text.splitlines().count(quote), 1)
            used.add(doc.document_id)
        self.assertEqual(used, set(self.docs))
        self.assertEqual(len(used), 8)

    def test_route_requires_multiple_sources(self):
        texts = {key: doc.text for key, doc in self.docs.items()}
        result = trace_dispatch(texts.values())
        self.assertEqual(result, [(self.targets["culprit"], self.targets["seal"], self.targets["ticket"])])
        self.assertEqual(self.key["culprit"], self.targets["culprit"])
        for name, text in texts.items():
            with self.subTest(single=name):
                self.assertEqual(trace_dispatch([text]), [])
        for missing in ("E02", "E03", "E04", "E05"):
            with self.subTest(missing=missing):
                self.assertEqual(trace_dispatch(t for k, t in texts.items() if k != missing), [])

    def test_authorization_is_separate_from_dispatch(self):
        self.assertIs(self.targets["authorized"], False)
        self.assertEqual(self.targets["destination"], "scanning_van")
        register = self.docs["E06"].text
        self.assertIn("unless I sign an exception", register)
        self.assertIn("No exceptions for signed originals were issued.", register)
        self.assertNotIn(self.targets["ticket"], register)
        self.assertIn("leaving the office grounds with the crate", self.docs["E05"].text)

    def test_timeline_and_required_events(self):
        eligible = {
            key: schema_for(doc)["items"]["properties"]["exact_quote"]["enum"]
            for key, doc in self.docs.items()
        }
        events = self.key["true_timeline"]
        times = [datetime.fromisoformat(entry["timestamp"]) for entry in events]
        self.assertEqual(times, sorted(times))
        self.assertTrue(all(t.date().isoformat() == self.key["incident_date"]
                            and t.strftime("%z") == "+0530" for t in times))
        timeline = {e["event_id"]: e for e in events}
        self.assertEqual(len(timeline), len(events))
        targets = self.targets["key_events"]
        self.assertEqual(len(targets), 8)
        self.assertEqual(len({target["ref"] for target in targets}), 8)
        for target in targets:
            entry = timeline[target["ref"]]
            clock = entry["timestamp"].split("T")[1].split("+")[0]
            self.assertTrue(any(
                clock in c["exact_quote"] and target["who"] in c["exact_quote"]
                and c["exact_quote"] in eligible[c["document_id"]]
                for c in entry["citations"]
            ), target["ref"])

    def test_conflicts_and_false_lead(self):
        conflicts = {c["contradiction_id"]: c for c in self.key["contradictions"]}
        self.assertEqual(set(conflicts), {"C01", "C02"})
        self.assertCountEqual([t["ref"] for t in self.targets["contradictions"]], conflicts.keys())
        timeline = {t["event_id"]: t for t in self.key["true_timeline"]}
        for target in self.targets["contradictions"]:
            conflict = conflicts[target["ref"]]
            original = {c["document_id"] for c in conflict["original_citations"]}
            counter = conflict["conflicting_citations"]
            self.assertTrue(original.isdisjoint(c["document_id"] for c in counter))
            event = timeline[target["conflicting_event"]]
            self.assertTrue(any(c in counter for c in event["citations"]))
        lead, = self.key["misleading_clues"]
        self.assertEqual(lead["misleading_clue_id"], self.targets["false_lead"]["ref"])
        self.assertTrue(any("blank master" in c["exact_quote"] and c["document_id"] == "E08"
                            for c in lead["supporting_citations"]))
