"""Check saved conflict citations against evidence and must-find event pairs."""

import argparse
import json
from pathlib import Path

from retrieval import EvidenceIndex


def evaluate_conflicts(case, report):
    index = EvidenceIndex(case)
    if report["case_id"] != case.name:
        raise ValueError("Report belongs to a different case")

    def verify(citation):
        ref = f'{citation["document_id"]}:{citation["line_start"]}'
        if ref not in index.passages or index.passages[ref].citation() != citation:
            raise ValueError(f"Invalid or stale citation: {ref}")

    findings = report["contradictions"]
    seen = set()
    for finding in findings:
        claim = finding["claim"]
        verify(claim)
        phrase = finding["statement"]
        if not phrase.strip() or phrase not in claim["exact_quote"]:
            raise ValueError("Statement missing from witness line")
        identity = (claim["document_id"], claim["line_start"], phrase)
        if identity in seen:
            raise ValueError("Duplicate statement")
        seen.add(identity)
        if not finding["counter_evidence"]:
            raise ValueError("Missing counter-evidence")
        for c in finding["counter_evidence"]:
            verify(c)
            if c["document_id"] == claim["document_id"]:
                raise ValueError("Expected a separate record")

    # Reference answers stay outside retrieval and inference.
    key = json.loads((case / "solution.json").read_text(encoding="utf-8"))
    conflicts = {c["contradiction_id"]: c for c in key["contradictions"]}
    events = {e["event_id"]: e for e in key["true_timeline"]}

    def overlaps(actual, expected):
        return any(a["document_id"] == b["document_id"] and
                   a["exact_quote"] in b["exact_quote"] for a in actual for b in expected)

    unmatched = set(range(len(findings)))
    rows = []
    for target in key["must_find"]["contradictions"]:
        conflict = conflicts[target["ref"]]
        event = events[target["conflicting_event"]]
        hits = [i for i in sorted(unmatched)
                if overlaps([findings[i]["claim"]], conflict["original_citations"])
                and overlaps(findings[i]["counter_evidence"], event["citations"])]
        match = hits[0] if len(hits) == 1 else None
        if match is not None:
            unmatched.remove(match)
        rows.append((target["ref"], target["claim"], match))
    return rows, sorted(unmatched)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        rows, extra = evaluate_conflicts(args.case.resolve(), report)
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Cannot verify conflicts: {exc}\n")
    for ref, label, i in rows:
        print(ref, label, f"PAIR #{i+1}" if i is not None else "MISSING OR AMBIGUOUS")
    count = sum(i is not None for _, _, i in rows)
    print(f"{count}/{len(rows)} citation pairs, {len(extra)} unmatched findings. Review meaning separately.")
    return 0 if count == len(rows) and not extra and not report.get("issues") else 2


if __name__ == "__main__":
    raise SystemExit(main())
