"""Regression for the six-document baseline from the re-investigation demo."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from evidence_links import EvidenceLinks
from follow_up import answer
from investigate import investigate
from proposals import candidates, propose_actor
from tests.test_contradictions import fixture
from tests.test_evidence_update import document
from tests.test_investigation import CASE, ROOT, model


def incomplete_case(root):
    case = root / CASE.name
    additions = [CASE / "evidence" / name for name in ("E02_nalin_interview.txt", "E05_cctv_notes.txt")]
    shutil.copytree(CASE, case, ignore=shutil.ignore_patterns("solution.json", *(p.name for p in additions)))
    timeline = json.loads((ROOT / "examples/case_01_timeline.json").read_text())
    excluded = {p.name.split("_")[0] for p in additions}
    timeline["documents"] = [d for d in timeline["documents"] if d not in excluded]
    for group in ("timeline", "undated", "time_reviews"):
        timeline[group] = [e for e in timeline[group] if e["document_id"] not in excluded]
    return case, timeline, additions


class IncompleteCaseTests(unittest.TestCase):
    def test_chat_about_leaving_an_item_does_not_prove_removal(self):
        with TemporaryDirectory() as root:
            case, timeline, _ = incomplete_case(Path(root))
            links = EvidenceLinks(case, timeline)
            question = json.loads((case / "question.json").read_text())["question"]
            # Reproduce the historical proposal, including the valid verbatim quote.
            response = dict(actor_line="Ira Sahai [E07:15]", decisive_quote=links.lines["E07:15"].text)
            generate = Mock(return_value=json.dumps(response))
            actor, errors = propose_actor(links, question, generate)
            self.assertIsNone(actor)
            self.assertTrue(errors)
            generate.assert_not_called()
            report = investigate(case, timeline, model("left SF-LT-027"))
            self.assertEqual(report["labels"]["finding"], "Unknown")
            self.assertIsNone(report["permission"]["authorized"])
            self.assertGreater(report["conflicts"]["statements_checked"], 0)

    def test_old_claim_only_report_needs_a_fresh_investigation(self):
        with TemporaryDirectory() as root:
            case, timeline, _ = incomplete_case(Path(root))
            report = investigate(case, timeline, model("left SF-LT-027"))
            # Older versions asked for an actor before checking witness statements.
            report["model_responses"].insert(0, {
                "actor_line": "Ira Sahai [E07:15]",
                "decisive_quote": EvidenceLinks(case, timeline).lines["E07:15"].text,
            })
            generate = Mock()
            with self.assertRaisesRegex(ValueError, "regenerate.*investigate.py"):
                answer(case, report, "What did Ira say?", generate)
            generate.assert_not_called()

    def test_repeating_an_unresolved_question_cannot_turn_a_quote_into_the_answer(self):
        with TemporaryDirectory() as root:
            case, timeline, _ = incomplete_case(Path(root))
            report = investigate(case, timeline, model("left SF-LT-027"))
            generate = Mock(return_value='{"choice":"source E01:9"}')
            question = report["question"].lower().rstrip("?")
            result = answer(case, report, question, generate)
            self.assertEqual(result["label"], "Unknown")
            self.assertEqual(result["citations"], {})
            generate.assert_not_called()

            generate.return_value = '{"choice":"source E07:15"}'
            quote = answer(case, report, "What did Ira write at 18:06?", generate)
            self.assertEqual(quote["label"], "Fact")
            self.assertEqual(quote["answer"], quote["citations"]["E07:15"]["exact_quote"])

    def test_coincidence_is_not_corroboration(self):
        for source, kind, device, eligible in [
            ("A", "record", "P3", False), ("B", "claim", "P3", False),
            ("B", "record", "Q4", False), ("B", "record", "P3", True),
        ]:
            with self.subTest(source=source, kind=kind, device=device), TemporaryDirectory() as tmp:
                case = Path(tmp)
                folder = case / "evidence"
                folder.mkdir()
                claim = "12:10:11 Jo Vale turned the dial at P3."
                record = f"12:10:11 {device} logged activation."
                document(folder, "A.txt", claim + ("\n" + record if source == "A" else ""))
                if source == "B":
                    document(folder, "B.txt", record)
                events = fixture(case, "2026-03-02", [
                    ("A", 2, "claim", "Jo Vale", "turned dial", None),
                    (source, 3 if source == "A" else 2, kind, None, "logged activation", None),
                ])
                options = candidates(EvidenceLinks(case, events), "Who turned the dial?")
                self.assertEqual("Jo Vale [A:2]" in options, eligible)
