"""Check timeline coverage after extraction. The answer key stays in this process."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from extraction import PROPERTIES, check_event, load_evidence


def overlaps_source(event, reference):
    """Require a shared quoted passage containing the target clock reading."""
    clock = reference["timestamp"].split("T")[1][:5]
    quote = event["exact_quote"]
    for citation in reference["citations"]:
        if event["document_id"] != citation["document_id"]:
            continue
        expected = citation["exact_quote"]
        if (clock in quote and clock in expected
                and (quote in expected or expected in quote)):
            return True
    return False


def matches(event, target, reference):
    actual = datetime.fromisoformat(event["when"].replace("Z", "+00:00"))
    expected = datetime.fromisoformat(reference["timestamp"])
    precision = "approximate" if reference.get("approximate") else "stated"
    return (actual == expected and event["who"] == target["who"]
            and event["precision"] == precision and overlaps_source(event, reference))


def evaluate(case, report):
    documents = {doc.document_id: doc for doc in load_evidence(case)}
    if report["case_id"] != case.name or report["documents"] != list(documents):
        raise ValueError("Run and evidence set differ")
    # Recheck the saved output, including source lines, before grading it.
    for group in ("timeline", "undated"):
        for event in report[group]:
            raw = {key: event[key] for key in PROPERTIES}
            if (raw["when"] is None) != (group == "undated"):
                raise ValueError("Event in wrong time group")
            if check_event(documents[event["document_id"]], raw) != event:
                raise ValueError("Saved citation metadata differs from the evidence")
    times = [datetime.fromisoformat(e["when"].replace("Z", "+00:00")) for e in report["timeline"]]
    if times != sorted(times):
        raise ValueError("Timeline out of order")

    key = json.loads((case / "solution.json").read_text(encoding="utf-8"))
    reference = {entry["event_id"]: entry for entry in key["true_timeline"]}
    rows = []
    for target in key["must_find"]["key_events"]:
        ref = target["ref"]
        hits = [e for e in report["timeline"] if matches(e, target, reference[ref])]
        rows.append((ref, target["action"], hits))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--case", type=Path, default=Path("cases/case_01"))
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        rows = evaluate(args.case.resolve(), report)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(1, f"Cannot verify report: {error}\n")
    for ref, action, hits in rows:
        print(ref, action, "MATCH" if hits else "MISSING")
        for event in hits:
            print(f'  {event["document_id"]} L{event["line_start"]}: {event["what"]}')
    count = sum(bool(hits) for _, _, hits in rows)
    print(f"{count}/{len(rows)} actor, time, precision and citation matches. Review action meanings separately.")
    for issue in report["issues"]:
        print(issue["document_id"], issue["reason"])
    return 0 if count == len(rows) and not report["issues"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
