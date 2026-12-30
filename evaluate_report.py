"""Replay a saved investigation offline, then grade the individual must-find targets."""

import argparse
import json
from pathlib import Path

from evaluate import evaluate
from evaluate_conflicts import evaluate_conflicts
from investigate import investigate


def replay(case, saved):
    responses = iter(saved["model_responses"])

    def generate(instructions, text, schema):
        try:
            return json.dumps(next(responses))
        except StopIteration as exc:
            raise ValueError("Missing model response") from exc

    try:
        rebuilt = investigate(case, saved["events"], generate)
    except ValueError as exc:
        raise ValueError(
            f"Cannot replay the saved investigation ({exc}). "
            "Check the evidence and timeline, then regenerate the report with investigate.py."
        ) from exc
    if any(True for _ in responses):
        raise ValueError("Unexpected extra model response")
    # Python dict equality treats False as 0 and True as 1. Preserve JSON types.
    expected = {k: v for k, v in saved.items() if k != "model"}
    if (json.dumps(rebuilt, sort_keys=True, allow_nan=False)
            != json.dumps(expected, sort_keys=True, allow_nan=False)):
        raise ValueError("Report differs from a replay using current evidence and saved responses")
    return rebuilt


def matches_lead(report, target, reference):
    """Check the recorded sighting and independent explanation, not generated prose."""
    lead = report["false_lead"]
    if not lead or lead["who"] != target["who"] or lead.get("identifier") != target.get("job"):
        return False

    def linked(refs, expected):
        for r in refs:
            c = report["citations"][r]
            for original in expected:
                if (c["document_id"] == original["document_id"]
                        and c["exact_quote"] in original["exact_quote"].splitlines()):
                    return True
        return False

    return (linked([lead["clue"]], reference["citations"])
            and linked(lead["refs"], reference["supporting_citations"]))


def matches_detail(actual, expected):
    """A snake_case rubric label can denote a literal phrase in the source."""
    if type(actual) is not type(expected):
        return False
    if actual == expected:
        return True
    if not isinstance(expected, str) or not expected.islower() or "_" not in expected:
        return False
    if not all(word.isalpha() for word in expected.split("_")):
        return False
    words = actual.casefold().split()
    label = expected.casefold().split("_")
    return words == label or (words[:1] == ["the"] and words[1:] == label)


def grade(case, saved):
    report = replay(case, saved)
    key = json.loads((case / "solution.json").read_text(encoding="utf-8"))
    targets = key["must_find"]
    finding = report["finding"] or {}
    checks = {"culprit": finding.get("person") == targets["culprit"]}
    if "authorized" in targets:
        checks["authorized"] = report["permission"]["authorized"] is targets["authorized"]
    for name, expected in targets.items():
        if name not in ("culprit", "authorized", "key_events", "contradictions", "false_lead"):
            actual = finding.get("facts", {}).get(name)
            checks[name] = matches_detail(actual, expected)
    if "key_events" in targets:
        for event_id, action, hits in evaluate(case, report["events"]):
            checks[f"{event_id} {action}"] = bool(hits)
    if "contradictions" in targets:
        rows, extra = evaluate_conflicts(case, report["conflicts"])
        for ref, claim, match in rows:
            checks[f"{ref} {claim}"] = match is not None
        if extra:
            checks["unmatched conflicts"] = False
    if "false_lead" in targets:
        target = targets["false_lead"]
        reference = next(c for c in key["misleading_clues"] if c["misleading_clue_id"] == target["ref"])
        checks[f'{target["ref"]} {target["item"]} / {target["explanation"]}'] = matches_lead(
            report, target, reference)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        checks = grade(args.case.resolve(), json.loads(args.report.read_text(encoding="utf-8")))
    except (ValueError, OSError, TypeError, AttributeError, KeyError, StopIteration) as exc:
        parser.exit(1, f"Cannot grade investigation: {exc}\n")
    for name, passed in checks.items():
        print("MATCH" if passed else "REVIEW", name)
    print(f"{sum(checks.values())}/{len(checks)} checks. Review reasoning and confidence manually.")
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
