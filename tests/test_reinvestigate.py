"""Exercise the revision workflow with scripted model responses and no answer key."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evaluate_report import replay
from follow_up import answer
from investigate import investigate
from reinvestigate import reinvestigate
from tests.test_contradictions import fixture
from tests.test_evidence_update import document


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.case = self.root / "dial"
        self.output = self.root / "revision"
        folder = self.case / "evidence"
        folder.mkdir(parents=True)
        (self.case / "question.json").write_text('{"question":"Who turned the dial?"}')
        document(folder, "Y.txt", "12:10:11 P3 changed setting on relay RT-88.")
        timeline = fixture(self.case, "2026-03-02", [
            ("Y", 2, "record", "P3", "changed setting", None)])
        self.saved = investigate(self.case, timeline, Mock(side_effect=AssertionError("No actor yet")))
        self.quote = "12:10:11 Jo Vale turned the dial."
        self.addition = document(self.root, "X.txt", self.quote)
        self.event = dict(kind="observation", who="Jo Vale", what="turned dial", where=None,
                          exact_quote=self.quote, when="2026-03-02T12:10:11+05:30", precision="stated")
        self.selection = dict(actor_line="Jo Vale [X:2]", decisive_quote=self.quote)
        self.generate = Mock(side_effect=map(json.dumps, [[self.event], self.selection, {"basis": ["Y:2"]}]))

    def test_revision_is_replayable_and_supports_follow_ups(self):
        self.assertIsNone(self.saved["finding"])
        report, delta = reinvestigate(self.case, self.saved, [self.addition], self.output, self.generate)
        self.assertEqual(self.generate.call_count, 3)
        self.assertEqual(delta["added_events"]["timeline"], ["X:2"])
        self.assertEqual(delta["conclusions"]["actor"]["after"]["value"], "Jo Vale")
        self.assertEqual(json.loads((self.output / "changes.json").read_text()), delta)
        self.assertEqual(json.loads((self.output / "timeline.json").read_text()), report["events"])
        self.assertIn("Unknown → Jo Vale", (self.output / "changes.txt").read_text())
        self.assertIn(self.quote, (self.output / "report.md").read_text())
        revised = self.output / "cases/dial"
        self.assertEqual(replay(self.case, self.saved), self.saved)
        self.assertEqual(replay(revised, json.loads((self.output / "report.json").read_text())), report)
        reply = answer(revised, report, "Who turned it?", Mock(return_value='{"choice":"responsible person"}'))
        self.assertIn("Jo Vale", reply["answer"])
        self.assertEqual(reply["citations"]["X:2"]["exact_quote"], self.quote)
        with self.assertRaises(ValueError):
            replay(revised, self.saved)

    def test_second_update_preserves_the_first_and_changes_permission(self):
        prior, _ = reinvestigate(self.case, self.saved, [self.addition], self.output, self.generate)
        case = self.output / "cases/dial"
        note = document(self.root, "P.txt", "Change of dial setting approved.")
        event = self.event | dict(kind="claim", when=None, precision="unknown", who=None,
                                  exact_quote="Change of dial setting approved.", what="approval")
        generate = Mock(side_effect=map(json.dumps, [
            [event], self.selection, {"basis": ["Y:2"]}, {"authorized": True, "ref": "P:2"}]))
        updated, delta = reinvestigate(case, prior, [note], self.root / "next", generate)
        self.assertEqual(delta["added_documents"], ["P"])
        self.assertEqual(delta["added_events"]["undated"], ["P:2"])
        self.assertTrue(updated["permission"]["authorized"])
        self.assertIsNone(replay(case, prior)["permission"]["authorized"])
        self.assertFalse((case / "evidence/P.txt").exists())

    def test_duplicate_event_in_final_document_aborts_entire_batch(self):
        note = document(self.root, "Z.txt", "The dial was checked.")
        event = self.event | dict(exact_quote="The dial was checked.", kind="claim",
                                  when=None, precision="unknown", who=None, what="Checked dial")
        generate = Mock(side_effect=[json.dumps([self.event]), json.dumps([event, event])])
        with self.assertRaisesRegex(ValueError, "Z: Duplicate event"):
            reinvestigate(self.case, self.saved, [self.addition, note], self.output, generate)
        self.assertEqual(generate.call_count, 2)
        self.assertFalse(self.output.exists())
        self.assertEqual(replay(self.case, self.saved), self.saved)

    def test_new_policy_can_be_cited_without_an_event_and_survives_later_revisions(self):
        rule = "Dial adjustments are prohibited."
        policy = document(self.root, "P.txt", "Document type: Operating policy\n" + rule)
        prior, delta = reinvestigate(self.case, self.saved, [policy], self.output, Mock(return_value="[]"))
        self.assertEqual(delta["added_documents"], ["P"])
        self.assertEqual(delta["added_events"], {"timeline": [], "undated": []})
        self.assertEqual(prior["events"]["policy_documents"], ["P"])
        self.assertIsNone(prior["finding"])
        case = self.output / "cases/dial"
        lookup = Mock(return_value='{"choice": "source P:3"}')
        reply = answer(case, prior, "What does the policy say about dial adjustments?", lookup)
        self.assertEqual(reply["label"], "Fact")
        self.assertEqual(reply["answer"], rule)

        generate = Mock(side_effect=map(json.dumps, [
            [self.event], self.selection, {"basis": ["Y:2"]}, {"authorized": False, "ref": "P:3"}]))
        output = self.root / "next"
        updated, _ = reinvestigate(case, prior, [self.addition], output, generate)
        self.assertEqual(updated["events"]["policy_documents"], ["P"])
        self.assertIs(updated["permission"]["authorized"], False)
        self.assertEqual(updated["citations"]["P:3"]["exact_quote"], rule)
        self.assertEqual(replay(output / "cases/dial", updated), updated)

    def test_bad_policy_extraction_does_not_publish_a_revision(self):
        policy = document(self.root, "P.txt", "Document type: Policy\nWritten approval is required.")
        with self.assertRaisesRegex(ValueError, "P:"):
            reinvestigate(self.case, self.saved, [policy], self.output, Mock(return_value="[{}]"))
        self.assertFalse(self.output.exists())

    def test_failed_investigation_leaves_no_partial_revision(self):
        failing = Mock(side_effect=[json.dumps([self.event]), RuntimeError("model unavailable")])
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            reinvestigate(self.case, self.saved, [self.addition], self.output, failing)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.case / "evidence/X.txt").exists())
        self.assertEqual(replay(self.case, self.saved), self.saved)

    def test_protect_original_and_previous_revisions(self):
        self.output.mkdir()
        for path in (self.output, self.case / "evidence/subfolder"):
            with self.assertRaises(ValueError):
                reinvestigate(self.case, self.saved, [self.addition], path, self.generate)
        self.generate.assert_not_called()
