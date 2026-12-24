"""Reconstruct a timeline from evidence alone. Write JSON to stdout."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from extraction import extract_events, load_evidence
from llm_client import Ollama


def build_timeline(case, generate):
    dated, undated, issues, time_reviews = [], [], [], []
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
            issues.append({"document_id": doc.document_id, "reason": "No events returned"})
        for event in events:
            if event["when"] is None:
                undated.append(event)
            else:
                dated.append(event)

    # Sort instants across time zones. Preserve document order for equal times.
    dated.sort(key=lambda item: datetime.fromisoformat(item["when"].replace("Z", "+00:00")))
    return {
        "case_id": case.name,
        "documents": [doc.document_id for doc in documents],
        "timeline": dated,
        "undated": undated,
        "issues": issues,
        "time_reviews": time_reviews,
    }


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
