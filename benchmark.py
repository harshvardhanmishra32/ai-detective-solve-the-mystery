"""Repeat live investigations on one fixed timeline, then grade each report offline."""

import argparse
import json
from pathlib import Path

from evaluate_report import grade
from investigate import investigate
from llm_client import Ollama


def run(case, timeline, generate, count):
    if count < 1:
        raise ValueError("Count must be positive")
    trials = []
    for _ in range(count):
        try:
            trials.append(investigate(case, timeline, generate))
        except (ValueError, RuntimeError) as exc:
            trials.append({"error": str(exc)})
    return trials


def summarize(case, reports):
    """A failed or unresolved trial stays in the denominator. No key means no score."""
    graded = (case / "solution.json").is_file()
    trials = []
    for i, report in enumerate(reports, 1):
        trial = {"run": i}
        trials.append(trial)
        if "error" in report:
            trial["error"] = report["error"]
            continue
        finding = report["finding"] or {}
        picks = [a["actor_line"] for a in report["model_responses"] if "actor_line" in a]
        trial.update(actor_proposals=picks, actor=finding.get("person"), line=finding.get("action"),
                     authorized=report["permission"]["authorized"])
        if graded:
            checks = grade(case, report)
            trial.update(actor_correct=checks["culprit"], passed=sum(checks.values()), total=len(checks),
                         missed=[name for name, match in checks.items() if not match])
    return {
        "case": case.name, "runs": len(trials),
        "actor_correct": sum(t.get("actor_correct", False) for t in trials) if graded else None,
        "all_checks_passed": sum(t.get("missed") == [] for t in trials) if graded else None,
        "trials": trials,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--model", default=Ollama.model)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--save", type=Path, help="New directory for individual reports and model responses")
    args = parser.parse_args()
    case = args.case.resolve()
    try:
        if args.count < 1:
            parser.error("Count must be positive")
        timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
        if args.save:
            args.save.mkdir(parents=True, exist_ok=False)
        reports = run(case, timeline, Ollama(args.model), args.count)
        if args.save:
            for i, report in enumerate(reports, 1):
                path = args.save / f"trial_{i}.json"
                path.write_text(json.dumps(report | {"model": args.model}, indent=2), encoding="utf-8")
        result = summarize(case, reports)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Benchmark failed: {exc}\n")
    print(json.dumps({"model": args.model, **result}, indent=2))
    return int(any("error" in trial for trial in result["trials"]))


if __name__ == "__main__":
    raise SystemExit(main())
