"""Run explicitly with python -m unittest tests.live_regression -v and local Ollama.

Reuse six documents' saved events. Extract the two withheld documents with Qwen,
run the investigation again, then ask a follow-up before opening the grading key.
"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_report import grade, replay
from follow_up import answer
from investigate import investigate
from llm_client import Ollama
from reinvestigate import reinvestigate
from tests.test_incomplete_case import incomplete_case
from tests.test_investigation import CASE


class LiveRegressionTests(unittest.TestCase):
    def test_incomplete_to_complete_case(self):
        client = Ollama()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            case, timeline, additions = incomplete_case(root)
            before = investigate(case, timeline, client)
            self.assertIsNone(before["finding"])
            self.assertIsNone(before["permission"]["authorized"])

            output = root / "revision"
            after, delta = reinvestigate(case, before, additions, output, client)
            self.assertEqual(set(delta["added_documents"]), {"E02", "E05"})
            self.assertEqual(replay(case, before), before)
            revised = output / "cases" / case.name
            self.assertFalse((revised / "solution.json").exists())
            reply = answer(revised, after, "What contradicted Nalin's claim that he did not return?", client)
            self.assertEqual(reply["label"], "Inference")
            self.assertEqual(set(reply["citations"]), {"E02:17", "E05:14", "E05:18"})
            checks = grade(CASE, after)
            self.assertEqual([name for name, passed in checks.items() if not passed], [])
