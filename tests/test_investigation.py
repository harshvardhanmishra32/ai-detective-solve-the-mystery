"""Offline coverage for the report pipeline. Model choices here are simulated."""

import json
import re
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_report import grade
from evidence_links import EvidenceLinks
from evidence_trail import check_permission, check_details
from investigate import investigate, markdown
from tests.test_contradictions import BROADCAST_CONTEXT, PACKAGE_CONTEXT, classifier, fixture, without_event

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "cases/case_01"


def model(needle):
    classify = classifier({
        "No, I didn't go back into Cedar.": "return_denial",
        "I went back to my desk and left the office at about 18:05.": "departure_time",
    })

    def generate(instructions, text, schema):
        fields = schema["properties"]
        if "actor_line" in fields:
            for key in fields["actor_line"]["enum"]:
                row = next((s for s in text.splitlines() if s.startswith(key + " ") and needle in s), None)
                if row:
                    return json.dumps(dict(actor_line=key, decisive_quote=row))
            return json.dumps(dict(actor_line="unknown", decisive_quote=""))
        if "lead" in fields:
            pair = "Rishit Mathur [E05:13] + E04:9"
            return json.dumps({"lead": pair if pair in fields["lead"]["enum"] else None})
        if "basis" in fields:
            if "ticket" in fields:
                return json.dumps(dict(basis=["E02:9","E03:9","E04:9","E05:10","E05:11"],
                                       seal=dict(value="4821", ref="E02:9"),
                                       ticket=dict(value="D-72", ref="E03:9"),
                                       destination=dict(value="scanning van", ref="E05:11")))
            if "job" in fields:
                return json.dumps(dict(basis=["E02:8","E03:9","E05:11","E03:10","E04:8"],
                                       job=dict(value="J-43", ref="E04:8"),
                                       take=dict(value="R31", ref="E03:9"),
                                       venue=dict(value="Canal Hall", ref="E02:8"),
                                       audience=dict(value="Ward 6", ref="E04:8"),
                                       edit_changed_waiting_job=dict(value=False, ref="E06:8")))
            return json.dumps({"basis": ["E05:19"]})
        if "authorized" in fields:
            available = fields["ref"]["enum"]
            ref = next((r for r in ("E01:13", "E06:9", "E07:8") if r in available), None)
            return json.dumps({"authorized": "I approved" in text, "ref": ref})
        return classify(instructions, text, schema)
    return generate


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.timeline = json.loads((ROOT / "examples/case_01_timeline.json").read_text())
        self.generate = model("orange strip")

    def test_authorization_and_references(self):
        result = investigate(CASE, self.timeline, self.generate)
        self.assertTrue(all(grade(CASE, result).values()))
        self.assertEqual(result["people"]["Nalin Vardhan"]["confidence"], "high")
        self.assertEqual(result["false_lead"]["who"], "Rishit Mathur")
        self.assertIs(result["permission"]["authorized"], False)
        output = markdown(result)
        links = re.findall(r"\(#(source-[^)]+)\)", output)
        self.assertGreater(len(links), 10)
        self.assertTrue(set(links) <= set(re.findall(r'<a id="([^"]+)">', output)))

    def test_no_key_required_and_no_permission_by_silence(self):
        with TemporaryDirectory() as root:
            case = Path(root) / CASE.name
            shutil.copytree(CASE, case, ignore=shutil.ignore_patterns("solution.json"))
            report = investigate(case, self.timeline, self.generate)
            self.assertIs(report["permission"]["authorized"], False)
            # Remove the permission decision and its extracted event, keep policy.
            doc = next((case / "evidence").glob("E01_*"))
            lines = doc.read_text().splitlines()
            lines[12] = "A decision has been requested."
            doc.write_text("\n".join(lines))
            for group in ("timeline", "undated"):
                self.timeline[group] = [e for e in self.timeline[group]
                                        if (e["document_id"], e["line_start"]) != ("E01", 13)]
            result = investigate(case, self.timeline, self.generate)
            self.assertIsNone(result["permission"]["authorized"])
            for asset, expected in [("OTHER-919", None), ("SF-LT-027", True)]:
                lines[12] = f"I approved removal of the laptop {asset} in writing before the review."
                doc.write_text("\n".join(lines))
                result = investigate(case, self.timeline, self.generate)
                self.assertIs(result["permission"]["authorized"], expected)

    def test_detail_must_match_whole_words_and_identifiers(self):
        links = EvidenceLinks(CASE, self.timeline)
        for partial in ("SF-LT-02", "LT-027", "027", "SF", "strip acros", "range strip"):
            with self.subTest(partial=partial):
                claims = {"asset": {"value": partial, "ref": "E01:9"}}
                self.assertEqual(check_details(links, claims), ({}, {}))
        claims = {"asset": {"value": "sf-lt-027", "ref": "E01:9"},
                  "mark": {"value": "orange strip", "ref": "E01:9"}}
        values, refs = check_details(links, claims)
        self.assertEqual(values, {"asset": "sf-lt-027", "mark": "orange strip"})
        self.assertEqual(refs, {"asset": "E01:9", "mark": "E01:9"})

    def test_unquoted_detail_and_negated_approval(self):
        links = EvidenceLinks(CASE, self.timeline)
        values, refs = check_details(links, {
            "asset": {"value": "SF-LT-027", "ref": "E01:9"},
            "serial": {"value": "never-in-evidence", "ref": "E01:9"},
            "storage": {"value": None, "ref": None},
        })
        self.assertEqual(values, {"asset": "SF-LT-027"})
        self.assertEqual(refs, {"asset": "E01:9"})
        with TemporaryDirectory() as root:
            case = Path(root) / CASE.name
            shutil.copytree(CASE, case, ignore=shutil.ignore_patterns("solution.json"))
            doc = next((case / "evidence").glob("E01_*"))
            doc.write_text(doc.read_text() + "\nThis action was not approved.\n")
            links = EvidenceLinks(case, self.timeline)
            r = next(k for k, line in links.lines.items() if "was not approved." in line.text)
            result = check_permission(links, "Was it allowed?", dict(ref=r, authorized=True), [r])
            self.assertIsNone(result["authorized"])

    def test_conflicting_account_is_not_enough(self):
        for cue in ("black bag", "No laptop", "no matching line"):
            result = investigate(CASE, self.timeline, model(cue))
            self.assertTrue(result["conflicts"]["contradictions"])
            self.assertIsNone(result["finding"])
            self.assertFalse(grade(CASE, result)["culprit"])
            self.assertTrue(all(p["confidence"] == "low" for p in result["people"].values()))

    def test_reject_invalid_selection_and_report_edits(self):
        def invalid(instructions, text, schema):
            if "actor_line" in schema["properties"]:
                return '{"choice":"9999"}'
            return self.generate(instructions, text, schema)
        with self.assertRaisesRegex(ValueError, "proposal"):
            investigate(CASE, self.timeline, invalid)
        for change in ({"finding": None}, {"citations": {}}, {"model_responses": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                grade(CASE, investigate(CASE, self.timeline, self.generate) | change)

    def test_package_trail_breaks_without_corresponding_handover_or_receipt(self):
        case = ROOT / "cases/case_02"
        timeline = fixture(case, "2026-12-10", [
            *PACKAGE_CONTEXT,
            ("E02", 9, "claim", "Rishit Mathur", "sealed forms", "bench"),
            ("E03", 9, "record", "H1", "issued ticket", "H1"),
            ("E04", 9, "claim", "Ira Sahai", "passed pouch", "H1"),
            ("E05", 10, "claim", "Rishit Mathur", "witnessed loading", "loading bay"),
            ("E05", 11, "claim", "Samar Bedi", "saw van leave", "office grounds"),
            ("E07", 6, "claim", "Ira Sahai", "handed in pouch", None),
        ])
        generate = model("Ira Sahai passed")
        result = investigate(case, timeline, generate)
        self.assertEqual(result["finding"]["person"], "Ira Sahai")
        self.assertEqual(result["finding"]["facts"]["ticket"], "D-72")
        self.assertIs(result["permission"]["authorized"], False)
        self.assertEqual(result["permission"]["decision_ref"], "E06:9")
        # A grant for other items cannot borrow the register's separate denial.
        links = EvidenceLinks(case, timeline)
        wrong = check_permission(links, result["question"], dict(authorized=False, ref="E06:8"),
                                 result["permission"]["refs"], result["finding"]["action"])
        self.assertIsNone(wrong["authorized"])
        for source, line in [("E02", 9), ("E03", 9), ("E04", 9), ("E05", 10), ("E05", 11)]:
            with self.subTest(source=source, line=line):
                self.assertIsNone(investigate(case, without_event(timeline, source, line), generate)["finding"])

    def test_broadcast_needs_an_operator_and_actual_playback(self):
        case = ROOT / "cases/case_03"
        timeline = fixture(case, "2026-12-18", [
            *BROADCAST_CONTEXT,
            ("E02", 8, "claim", "Leena Dutt", "played take", "Canal Hall"),
            ("E03", 9, "record", "V2", "logged ARM", "pad A"),
            ("E05", 11, "observation", "Rishit Mathur", "pressed key", "V2"),
            ("E03", 10, "record", "V2", "logged EDIT", "pad A"),
            ("E04", 8, "record", "D6", "played job", "Ward 6"),
            ("E08", 8, "claim", "Rishit Mathur", "denied pressing ARM", None),
        ])
        generate = model("Rishit Mathur pressed")
        result = investigate(case, timeline, generate)
        self.assertEqual(result["finding"]["person"], "Rishit Mathur")
        self.assertIs(result["finding"]["facts"]["edit_changed_waiting_job"], False)
        self.assertIs(result["permission"]["authorized"], False)
        self.assertEqual(result["permission"]["decision_ref"], "E07:8")
        links = EvidenceLinks(case, timeline)
        wrong = check_permission(links, result["question"], dict(authorized=False, ref="E07:9"),
                                 result["permission"]["refs"], result["finding"]["action"])
        self.assertIsNone(wrong["authorized"])
        for source, line in [("E02", 8), ("E03", 9), ("E05", 11), ("E03", 10), ("E04", 8)]:
            with self.subTest(source=source, line=line):
                self.assertIsNone(investigate(case, without_event(timeline, source, line), generate)["finding"])
