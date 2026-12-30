import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.prepare_demo import prepare
from timeline import validate_timeline


class DemoPreparationTests(unittest.TestCase):
    def test_prepares_only_public_inputs_and_valid_timeline(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "demo"
            case = prepare(output)
            timeline = json.loads((output / "timeline.json").read_text())
            validate_timeline(case, timeline)
            self.assertEqual(len(timeline["documents"]), 6)
            self.assertFalse({"E02", "E05"} & set(timeline["documents"]))
            self.assertFalse((case / "solution.json").exists())
            before = (output / "timeline.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "new output"):
                prepare(output)
            self.assertEqual((output / "timeline.json").read_bytes(), before)
