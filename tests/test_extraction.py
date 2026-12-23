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
        self.assertEqual(generate.call_args.args[1], camera.text)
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

    def test_preserves_uncertainty_and_multiline_claim(self):
        quote = "I saw a light.\nI don't know who switched it on."
        doc = Document("X1", "X1.txt", "Statement\n" + quote)
        event = dict(EVENT, who=None, where=None, when=None, what="Saw a light",
                     kind="claim", precision="unknown", exact_quote=quote)
        result = check_event(doc, event)
        self.assertIsNone(result["when"])
        self.assertEqual((result["line_start"], result["line_end"]), (2, 3))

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
