"""Prepare a fresh six-document Case 1 demo without its answer key."""

import argparse
import json
import shutil
from pathlib import Path

from timeline import validate_timeline

ROOT = Path(__file__).resolve().parents[1]


def prepare(output):
    if output.exists():
        raise ValueError("Choose a new output directory")
    source = ROOT / "cases/case_01"
    timeline = json.loads((ROOT / "examples/case_01_timeline.json").read_text(encoding="utf-8"))
    withheld = {"E02", "E05"}
    timeline["documents"] = [d for d in timeline["documents"] if d not in withheld]
    for group in ("timeline", "undated", "time_reviews"):
        timeline[group] = [e for e in timeline[group] if e["document_id"] not in withheld]

    output.mkdir(parents=True)
    try:
        case = output / "case_01"
        evidence = case / "evidence"
        evidence.mkdir(parents=True)
        shutil.copyfile(source / "question.json", case / "question.json")
        for path in (source / "evidence").glob("*.txt"):
            if path.name.split("_", 1)[0] not in withheld:
                shutil.copyfile(path, evidence / path.name)
        validate_timeline(case, timeline)
        (output / "timeline.json").write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    except Exception:
        shutil.rmtree(output)
        raise
    return case


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for demo inputs")
    args = parser.parse_args()
    try:
        print(prepare(args.output))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Demo preparation failed: {exc}\n")
