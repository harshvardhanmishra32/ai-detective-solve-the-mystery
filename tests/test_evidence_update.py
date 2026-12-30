import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evidence_update import extend_timeline, snapshot
from investigate import investigate
from tests.test_investigation import CASE, ROOT, model
from tests.test_timeline import event


def document(folder, name, line):
    path = folder / name
    path.write_text(f"Document ID: {path.stem.split('_')[0]}\n{line}\n", encoding="utf-8")
    return path


def baseline():
    events = json.loads((ROOT / "examples/case_01_timeline.json").read_text())
    return investigate(CASE, events, model("orange strip"))


class EvidenceUpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.saved = baseline()
        self.addition = document(self.folder, "X1_note.txt", "A second note.")

    def test_reuse_prior_events_and_order_new_documents(self):
        other = document(self.folder, "A1.txt", "12:44:08 An earlier record.")
        original = deepcopy(self.saved)
        case, docs, added = snapshot(CASE, self.saved, [self.addition, other], self.folder)
        self.assertEqual([p.name for p in case.iterdir() if p.is_file()], ["question.json"])
        self.assertFalse((case / "solution.json").exists())
        generate = Mock(side_effect=[
            json.dumps([event("2026-12-15T12:44:08Z", "12:44:08 An earlier record.")]),
            json.dumps([event(None, "A second note.", "unknown")]),
        ])
        updated = extend_timeline(case, self.saved["events"], docs, added, generate)
        self.assertEqual([call.args[1] for call in generate.call_args_list], [other.read_text(), self.addition.read_text()])
        quotes = [e["exact_quote"] for e in updated["timeline"]]
        pos = quotes.index("12:44:08 An earlier record.")
        self.assertTrue(quotes[pos + 1].startswith("18:14:08"))
        self.assertEqual(updated["undated"][-1]["document_id"], "X1")
        self.assertEqual(self.saved, original)
        self.assertFalse((CASE / "evidence" / self.addition.name).exists())

    def test_bad_inputs_never_replace_an_existing_document(self):
        paths = [
            document(self.folder, "E05_notes.txt", "Another file."),
            document(self.folder, "E05_cctv_notes.txt", "Overwrite attempt."),
            document(self.folder, "e05_new.txt", "Case variant."),
            document(self.folder, "invalid.json", "Invalid extension."),
            document(self.folder, "X3.txt", ""),
        ]
        missing = self.folder / "X4.txt"
        missing.write_text("Document ID: XYZ\nMismatched ID.")
        link = self.folder / "link.txt"
        link.symlink_to(self.addition)
        duplicate = document(self.folder, "X2.txt", "A second note.")
        batches = [[p] for p in [*paths, missing, link]] + [[], [self.addition, duplicate]]
        for i, batch in enumerate(batches):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                folder = self.folder / str(i)
                folder.mkdir()
                snapshot(CASE, self.saved, batch, folder)

    def test_no_partial_timeline_for_bad_extraction(self):
        case, docs, added = snapshot(CASE, self.saved, [self.addition], self.folder)
        invalid = event(None, "Invented.", "unknown")
        valid = event(None, "A second note.", "unknown")
        for response in ("[]", json.dumps([valid, invalid])):
            with self.subTest(response=response), self.assertRaisesRegex(ValueError, "X1"):
                extend_timeline(case, self.saved["events"], docs, added, Mock(return_value=response))

    def test_modified_baseline_is_rejected(self):
        self.saved["finding"] = None
        with self.assertRaisesRegex(ValueError, "replay"):
            snapshot(CASE, self.saved, [self.addition], self.folder)
