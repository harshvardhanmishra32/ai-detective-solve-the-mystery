"""Offline comparisons using simulated model labels, never a live Ollama call."""

import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from jsonschema import Draft202012Validator

from contradictions import detect
from extraction import check_event, load_evidence

ROOT = Path(__file__).resolve().parents[1]


def classifier(labels):
    """Supply test labels by sentence, independent of the generated sentence IDs."""
    def generate(instructions, body, schema):
        Draft202012Validator.check_schema(schema)
        result = {}
        for line in body.splitlines():
            ref, text = line.split(": ", 1)
            result[ref] = labels.get(text, "other")
        return json.dumps(result)
    return generate


def fixture(case, date, rows):
    """Attach a small set of simulated extracted events to their original lines."""
    docs = {doc.document_id: doc for doc in load_evidence(case)}
    report = dict(case_id=case.name, documents=list(docs), timeline=[], undated=[], issues=[])
    for source, line, kind, who, what, where in rows:
        doc = docs[source]
        quote = doc.text.splitlines()[line - 1]
        clock = quote.split()[0] if quote[0].isdigit() else None
        event = check_event(doc, dict(exact_quote=quote, who=who, kind=kind, what=what,
                                     where=where, when=f"{date}T{clock}+05:30" if clock else None,
                                     precision="stated" if clock else "unknown"))
        report["timeline" if clock else "undated"].append(event)
    return report


class ConflictTests(unittest.TestCase):
    def setUp(self):
        self.case = ROOT / "cases/case_01"
        self.report = json.loads((ROOT / "examples/case_01_timeline.json").read_text())
        self.model = classifier({
            "No, I didn't go back into Cedar.": "return_denial",
            "I went back to my desk and left the office at about 18:05.": "departure_time",
        })

    def test_only_witness_sentences_reach_model(self):
        generate = Mock(side_effect=self.model)
        result = detect(self.case, self.report, generate)
        body = generate.call_args.args[1]
        self.assertIn("I didn't go back into Cedar", body)
        self.assertNotIn("CAM-01", body)
        self.assertNotIn("must_find", body)
        self.assertEqual(len(result["contradictions"]), 2)
        departure, denial = result["contradictions"]
        self.assertIn("11 min 35 s", departure["reason"])
        self.assertIn("about 18:05", departure["claim"]["exact_quote"])
        self.assertEqual([c["line_start"] for c in denial["counter_evidence"]], [14, 18])

    def test_badge_only_and_room_exit_do_not_prove_personal_return_or_office_exit(self):
        self.report["timeline"] = [e for e in self.report["timeline"]
                                   if not (e["document_id"] == "E05" and e["line_start"] in (18, 20))]
        self.assertFalse(detect(self.case, self.report, self.model)["contradictions"])

    def test_reject_stale_and_partial_input_before_model_call(self):
        generate = Mock()
        with self.assertRaises(ValueError):
            detect(self.case, self.report | {"issues": ["incomplete"]}, generate)
        self.report["timeline"][0]["line_start"] = 123
        with self.assertRaises(ValueError):
            detect(self.case, self.report, generate)
        generate.assert_not_called()

    def test_schema_rejects_missing_unknown_and_extra_labels(self):
        for response in ("{}", "[]", "not JSON"):
            with self.assertRaises(ValueError):
                detect(self.case, self.report, Mock(return_value=response))
        for invalid in ({"S1": "invented"}, {"extra": "other"}):
            def bad(instructions, body, schema):
                return json.dumps(dict.fromkeys(schema["required"], "other") | invalid)
            with self.assertRaises(ValueError):
                detect(self.case, self.report, bad)

    def test_two_disputes_on_one_line_and_missing_handover(self):
        case = ROOT / "cases/case_02"
        model = classifier({
            "I remember handing my pouch to the clerk before Rishit Mathur handed his over.": "relative_order",
            "I'm fairly sure the pouch I handed in went to the records room.": "destination",
        })
        report = fixture(case, "2026-12-10", [
            ("E02", 8, "claim", "Ira Sahai", "sealed worksheets in pouch", "bench"),
            ("E02", 9, "claim", "Rishit Mathur", "sealed forms in pouch", "bench"),
            ("E04", 8, "claim", "Rishit Mathur", "passed a pouch", "H1"),
            ("E03", 9, "record", "H1", "issued ticket", "H1"),
            ("E04", 9, "claim", "Ira Sahai", "passed a pouch", "H1"),
            ("E05", 7, "claim", "Devika Raina", "accepted a ticket", "records room"),
            ("E05", 10, "claim", "Rishit Mathur", "witnessed loading", "loading bay"),
            ("E07", 6, "claim", "Ira Sahai", "handed in a pouch", None),
        ])
        first, second = detect(case, report, model)["contradictions"]
        self.assertEqual(first["claim"], second["claim"])
        self.assertNotEqual(first["statement"], second["statement"])
        self.assertIn("fairly sure", second["statement"])
        self.assertIn("D-72", second["reason"])
        self.assertIn("loading bay", second["counter_evidence"][-1]["exact_quote"])
        report["timeline"].pop(4)
        self.assertFalse(detect(case, report, model)["contradictions"])

    def test_commands_require_independent_records_and_a_continuing_job(self):
        case = ROOT / "cases/case_03"
        model = classifier({
            "I didn't press ARM at any point this morning.": "action_denial",
            "That edit replaced the audio in the waiting job too.": "effect",
        })
        report = fixture(case, "2026-12-18", [
            ("E03", 9, "record", "V2", "logged ARM", "pad A"),
            ("E05", 11, "observation", "Rishit Mathur", "pressed key", "V2"),
            ("E03", 10, "record", "V2", "logged EDIT", "pad A"),
            ("E05", 12, "observation", "Leena Dutt", "pressed key", "V2"),
            ("E04", 8, "record", "D6", "played job", "Ward 6"),
            ("E08", 8, "claim", "Rishit Mathur", "denied pressing ARM", None),
            ("E08", 10, "claim", "Leena Dutt", "changed audio", None),
        ])
        denial, effect = detect(case, report, model)["contradictions"]
        self.assertIn("ARM", denial["reason"])
        self.assertIn("J-43", effect["reason"])
        self.assertIn("E06", {c["document_id"] for c in effect["counter_evidence"]})
        report["timeline"].pop()
        self.assertEqual(detect(case, report, model)["contradictions"], [denial])
        report["timeline"].pop(0)
        self.assertFalse(detect(case, report, model)["contradictions"])
