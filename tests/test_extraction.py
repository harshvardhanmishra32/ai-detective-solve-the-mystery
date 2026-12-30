import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from extraction import Document, check_event, extract_events, load_evidence

CASE = Path(__file__).resolve().parents[1] / "cases" / "case_01"
QUOTE = "18:12:20 CAM-02 Nalin Vardhan enters Cedar. No laptop or bag visible."
EVENT = {
    "who": "Nalin Vardhan",
    "what": "Entered with no visible laptop or bag",
    "where": "Cedar",
    "when": "2026-12-15T18:12:20+05:30",
    "precision": "stated",
    "kind": "observation",
    "exact_quote": QUOTE,
}


class ExtractionTests(unittest.TestCase):
    def test_source_and_lines_come_from_evidence(self):
        documents = load_evidence(CASE)
        self.assertEqual([d.document_id for d in documents], [f"E{i:02}" for i in range(1, 9)])
        camera = documents[4]
        generate = Mock(return_value=json.dumps([EVENT]))
        result, = extract_events(camera, generate)
        self.assertIn(QUOTE, generate.call_args.args[1])
        self.assertNotIn("Review completed:", generate.call_args.args[1])
        self.assertEqual(result["document_id"], "E05")
        self.assertEqual(result["source_filename"], camera.filename)
        self.assertEqual((result["line_start"], result["line_end"]), (18, 18))
        self.assertEqual(camera.text.splitlines()[result["line_start"] - 1], QUOTE)

    def test_only_evidence_reaches_model(self):
        with TemporaryDirectory() as directory:
            case = Path(directory)
            (case / "solution.json").write_text("SECRET", encoding="utf-8")
            folder = case / "evidence"
            folder.mkdir()
            path = folder / "E42_note.txt"
            path.write_text("Document ID: E42\nFound a key.", encoding="utf-8")
            doc, = load_evidence(case)
            generate = Mock(return_value="[]")
            self.assertEqual(extract_events(doc, generate), [])
            self.assertNotIn("SECRET", str(generate.call_args))
            for name in ("E42_copy.txt", "E43_wrong.txt"):
                other = folder / name
                other.write_text(doc.text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_evidence(case)
                other.unlink()
            (folder / "E99_link.txt").symlink_to(case / "solution.json")
            with self.assertRaisesRegex(ValueError, "regular file"):
                load_evidence(case)

    def test_quote_choices_are_local_to_the_current_document(self):
        doc = Document("A", "A.txt", "Header\n\n11:20 Ana reported a noise.")
        partial = dict(EVENT, exact_quote="Ana reported a noise.")
        generate = Mock(return_value=json.dumps([partial]))
        with self.assertRaisesRegex(ValueError, "complete source line"):
            extract_events(doc, generate)
        schema = generate.call_args.args[2]
        self.assertEqual(schema["items"]["properties"]["exact_quote"]["enum"],
                         ["Header", "11:20 Ana reported a noise."])
        other = Document("B", "B.txt", "Another source.")
        generate.return_value = "[]"
        extract_events(other, generate)
        self.assertNotIn("Ana", str(generate.call_args))

    def test_interview_metadata_cannot_be_cited_as_an_action(self):
        header = "Interviewed: 4 March 2026, 11:00 IST"
        answer = "Ana: I did not return."
        doc = Document("I", "I.txt", f"{header}\nQ: Did you return?\n{answer}")
        event = dict(EVENT, who="Ana", what="Denied returning", kind="claim",
                     when=None, precision="unknown", exact_quote=answer)
        generate = Mock(return_value=json.dumps([event]))
        result, = extract_events(doc, generate)
        _, text, schema = generate.call_args.args
        self.assertNotIn(header, text)
        self.assertEqual(schema["items"]["properties"]["exact_quote"]["enum"], [answer])
        self.assertEqual(result["line_start"], 3)
        self.assertIn(header, doc.text)

    def test_preserves_uncertainty_and_multiline_claim(self):
        quote = "I saw a light.\nI don't know who switched it on."
        doc = Document("X1", "X1.txt", "Statement\n" + quote)
        event = dict(EVENT, who=None, where=None, when=None, what="Saw a light",
                     kind="claim", precision="unknown", exact_quote=quote)
        result = check_event(doc, event)
        self.assertIsNone(result["when"])
        self.assertEqual((result["line_start"], result["line_end"]), (2, 3))

    def test_claim_time_must_be_grounded_in_its_own_quote(self):
        for quote, expected in [
            ("I left at about 13:42.", "approximate"),
            ("I left at 13:42.", "stated"),
            ("I left just before 13:42.", "unknown"),
            ("I left before the 13:42 train.", "unknown"),
            ("12:00 Ana: Meet at 13:42.", "unknown"),
            ("13:42 Ana: Meet at 14:20.", "stated"),
            ("I did not return.", "unknown"),
            ("I left at 13:42:30.", "unknown"),
        ]:
            with self.subTest(quote=quote):
                event = dict(EVENT, kind="claim", when="2026-04-03T13:42Z", exact_quote=quote)
                result = check_event(Document("A", "A.txt", quote), event)
                self.assertEqual(result["precision"], expected)
                self.assertEqual(result["when"] is None, expected == "unknown")

    def test_rejects_bad_model_output(self):
        doc = Document("E05", "E05.txt", QUOTE)
        for change in [
            {"exact_quote": QUOTE.lower()}, {"what": " "}, {"who": 42},
            {"document_id": "E06"}, {"kind": "guess"}, {"precision": "unknown"},
            {"when": None}, {"when": "2026-12-15T18:12:20"},
            {"when": "2026-02-30T18:12:20+05:30"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_event(doc, EVENT | change)
        for response in ("invalid", "{}", "[{}]"):
            with self.assertRaisesRegex(ValueError, "E05"):
                extract_events(doc, Mock(return_value=response))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            check_event(Document("E05", "E05.txt", QUOTE + "\n" + QUOTE), EVENT)

    def test_record_and_observation_require_the_quoted_clock(self):
        for kind in ("record", "observation"):
            for quote in ("No clock here.", "18:12:21 Entered.", "18:12 Entered.",
                          "18:10:00 Entry scheduled for 18:12:20.", "Before 18:12:20."):
                with self.subTest(kind=kind, quote=quote):
                    event = dict(EVENT, kind=kind, exact_quote=quote)
                    result = check_event(Document("A", "A.txt", quote), event)
                    self.assertIsNone(result["when"])
                    self.assertEqual(result["precision"], "unknown")

    def test_iso_record_checks_date_seconds_and_offset(self):
        quote = "2026-12-15T18:12:20+05:30,BDG-104,GRANTED"
        doc = Document("A", "A.txt", quote)
        event = dict(EVENT, kind="record", exact_quote=quote)
        self.assertEqual(check_event(doc, event)["when"], event["when"])
        for when in ("2026-12-16T18:12:20+05:30", "2026-12-15T18:12:00+05:30",
                     "2026-12-15T18:12:20Z", "2026-12-15T05:30Z"):
            with self.subTest(when=when):
                self.assertIsNone(check_event(doc, event | {"when": when})["when"])

    def test_clock_rows_use_footage_date_instead_of_review_date(self):
        doc = load_evidence(CASE)[4]
        for when in ("2026-12-16T18:12:20+05:30", "2026-12-15T18:12:20Z"):
            with self.subTest(when=when):
                self.assertIsNone(check_event(doc, EVENT | {"when": when})["when"])
