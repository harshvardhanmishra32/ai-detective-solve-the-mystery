"""Reconstruct a timeline from evidence alone. Write JSON to stdout."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from extraction import (PROPERTIES, check_event, check_unique_event, eligible_lines,
                        extract_events, load_evidence, policy_only)
from llm_client import Ollama


def build_timeline(case, generate):
    dated, undated, issues, time_reviews = [], [], [], []
    policies = []
    documents = load_evidence(case)
    for doc in documents:
        print(f"Reading {doc.filename}", file=sys.stderr)
        before = len(issues)
        try:
            events = extract_events(doc, generate, issues=issues, time_reviews=time_reviews)
        except ValueError as exc:
            issues.append({"document_id": doc.document_id, "reason": str(exc)})
            continue
        if not events and len(issues) == before:
            if policy_only(doc):
                policies.append(doc.document_id)
            else:
                issues.append({"document_id": doc.document_id, "reason": "No events returned"})
        for event in events:
            if event["when"] is None:
                undated.append(event)
            else:
                dated.append(event)

    # Sort instants across time zones. Preserve document order for equal times.
    dated.sort(key=lambda item: datetime.fromisoformat(item["when"].replace("Z", "+00:00")))
    report = {
        "case_id": case.name,
        "documents": [doc.document_id for doc in documents],
        "timeline": dated,
        "undated": undated,
        "issues": issues,
        "time_reviews": time_reviews,
    }
    if policies:
        report["policy_documents"] = policies
    return report


def validate_timeline(case, report):
    """Recheck the timeline against current evidence without loading an answer key."""
    documents = {doc.document_id: doc for doc in load_evidence(case)}
    if report["case_id"] != case.name or report["documents"] != list(documents):
        raise ValueError("Run and evidence set differ")
    # Partial extractions can still be graded. Investigation rejects any issues.
    missing = set(documents)
    for issue in report["issues"]:
        if not isinstance(issue, dict) or issue.get("document_id") not in documents or not issue.get("reason"):
            raise ValueError("Invalid extraction issue")
        missing.discard(issue["document_id"])
    # Recheck the saved output, including source lines, before downstream use.
    quotes = {key: set(eligible_lines(doc)) for key, doc in documents.items()}
    seen = set()
    for group in ("timeline", "undated"):
        for event in report[group]:
            raw = {key: event[key] for key in PROPERTIES}
            if (raw["when"] is None) != (group == "undated"):
                raise ValueError("Event in wrong time group")
            source = event["document_id"]
            if source not in documents:
                raise ValueError(f"Unknown event document: {source}")
            if check_event(documents[source], raw) != event:
                raise ValueError("Saved time or citation metadata differs from the evidence at "
                                 f"{source}:{event['line_start']}")
            if event["exact_quote"] not in quotes[source]:
                raise ValueError(f"Expected a complete source line in {source}")
            check_unique_event(event, seen)
            missing.discard(source)
    policies = report.get("policy_documents", [])
    if not isinstance(policies, list):
        raise ValueError("Expected a list of policy document IDs")
    for source in policies:
        if not isinstance(source, str) or source not in missing or not policy_only(documents[source]):
            raise ValueError(f"Invalid policy-only document: {source}")
        missing.remove(source)
    if missing:
        raise ValueError("No events or extraction issues for: " + ", ".join(sorted(missing)))
    times = [datetime.fromisoformat(e["when"].replace("Z", "+00:00")) for e in report["timeline"]]
    if times != sorted(times):
        raise ValueError("Timeline out of order")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, nargs="?", default=Path("cases/case_01"))
    parser.add_argument("--model", default=Ollama.model, help="Installed local Ollama tag")
    args = parser.parse_args()
    try:
        report = build_timeline(args.case.resolve(), Ollama(args.model))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Extraction failed: {exc}\n")
    report["model"] = args.model
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f'{len(report["timeline"])} dated, {len(report["undated"])} undated, '
          f'{len(report["issues"])} issues', file=sys.stderr)
    return 2 if report["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
