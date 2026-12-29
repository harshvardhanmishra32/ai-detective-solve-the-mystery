"""Build an investigation from a saved timeline. No reference key is read."""

import argparse
import json
import re
from pathlib import Path

from contradictions import detect, witness_ids
from evidence_trail import investigate_evidence
from extraction import load_evidence
from findings import assess
from llm_client import Ollama
from retrieval import EvidenceIndex
from scope_checks import check_scope
from suspects import ref, track_people


def source_names(case):
    # Use the named provider, not a count of lines. Missing provenance is
    # conservatively treated as a single unknown source.
    names = {}
    for doc in load_evidence(case):
        match = re.search(r"(?im)^#?[ \t]*Source:[ \t]*([^,\n]+)", doc.text)
        names[doc.document_id] = match[1].strip().casefold() if match else "unknown"
    return names


def investigate(case, timeline, generate):
    brief = json.loads((case / "question.json").read_text(encoding="utf-8"))
    answers = []

    def record(instructions, text, schema):
        raw = generate(instructions, text, schema)
        answers.append(json.loads(raw))
        return raw

    finding, authorization, lead, rejections = investigate_evidence(case, timeline, brief, record)
    index = EvidenceIndex(case)
    # Witness comparisons are supplemental. Never require an interview to
    # identify an actor or let a disputed claim decide who did it.
    witnesses = witness_ids(case)
    if any(e["kind"] == "claim" and e["document_id"] in witnesses
           for e in timeline["timeline"] + timeline["undated"]):
        conflicts = detect(case, timeline, record)
    else:
        conflicts = dict(case_id=case.name, witness_documents=[], statements_checked=0, contradictions=[])
    check_scope(finding, authorization, conflicts, timeline, index, brief["question"], rejections)
    people = track_people(timeline, conflicts)
    if finding:
        people.setdefault(finding["person"], dict(accounts=[], actions=[finding["action"]], conflicts=[]))
    if lead:
        people.setdefault(lead["who"], dict(accounts=[], actions=[lead["clue"]], conflicts=[]))
    sources = source_names(case)
    assess(people, finding, lead, index, sources)
    refs = {ref(e) for e in timeline["timeline"] + timeline["undated"]}
    for c in conflicts["contradictions"]:
        refs.update(ref(x) for x in c["counter_evidence"])
    refs.update(authorization["refs"])
    if finding:
        refs.update(finding["refs"])
    if lead:
        refs.update(lead["refs"])
    return {
        "case_id": case.name, "question": brief["question"], "finding": finding,
        "labels": {
            "finding": "Inference" if finding else "Unknown",
            "permission": "Inference" if authorization["authorized"] is not None else "Unknown",
            "details": {k: "Inference" if finding and k in finding["facts"] else "Unknown"
                        for k in brief.get("details", {})},
            "people": "Inference", "events": "Inference", "citations": "Fact",
            "conflicts": "Inference" if conflicts["contradictions"] else "Unknown",
            "false_lead": "Inference" if lead else "Unknown", "intent": "Unknown",
        },
        "permission": authorization, "people": people, "false_lead": lead,
        "rejections": rejections, "conflicts": conflicts, "events": timeline, "model_responses": answers,
        "citations": {r: p.citation() for r, p in index.passages.items() if r in refs},
    }


def links(refs):
    return " ".join(f'[{r}](#source-{r.replace(":", "-")})' for r in refs)


def markdown(report):
    finding = report["finding"]
    auth = report["permission"]
    labels = report["labels"]
    lines = ["# AI Detective · Investigation report", "", report["question"], "",
             "*Fact means the source contains those words. An inference is an interpretation. "
             "Unknown means the evidence or checks left the question open.*", "", "## Finding", ""]

    def statement(label, text, refs=()):
        lines.extend([f"**{label}** · {text}" + (" " + links(refs) if refs else ""), ""])

    def quote(r):
        statement(labels["citations"], f'“{report["citations"][r]["exact_quote"]}”', [r])

    if finding:
        profile = report["people"][finding["person"]]
        statement(labels["finding"], finding["summary"], finding["refs"])
        quote(finding["action"])
        statement("Inference", f'{profile["confidence"].capitalize()} confidence. {profile["basis"]}',
                  profile["support"])
        statement(labels["intent"], finding["limitation"])
    else:
        statement(labels["finding"], "Insufficient evidence to attribute this action to one person.")
    for key, label in labels["details"].items():
        title = key.replace("_", " ").capitalize()
        if label == "Unknown":
            statement(label, f"{title} remains unresolved.")
        else:
            value = finding["facts"][key]
            if isinstance(value, bool):
                value = "yes" if value else "no"
            statement(label, f"{title} · {value}", [finding["fact_refs"][key]])
    decision = {True: "Authorized", False: "Unauthorized", None: "Authorization unresolved"}
    statement(labels["permission"], f"{decision[auth['authorized']]}. {auth['reason']}", auth["refs"])

    lines += ["## People considered", ""]
    for name, profile in report["people"].items():
        lines += [f"### {name}", ""]
        statement(labels["people"], f'{profile["confidence"].capitalize()} confidence. {profile["basis"]}',
                  profile["support"] + profile["counter"])
        for r in profile["actions"]:
            quote(r)
        if profile["accounts"]:
            statement("Fact", "Recorded accounts", profile["accounts"])
        if profile["counter"]:
            statement("Inference", "Counterpoints or qualifications", profile["counter"])
        if profile["conflicts"]:
            statement("Inference", "See " + ", ".join(f"conflict {i}" for i in profile["conflicts"]),
                      profile["accounts"])

    lines += ["## Conflicting accounts", ""]
    if not report["conflicts"]["contradictions"]:
        statement(labels["conflicts"], "No conflict was established by the available checks.")
    for i, clash in enumerate(report["conflicts"]["contradictions"], 1):
        lines += [f"### Conflict {i}", ""]
        claim = ref(clash["claim"])
        statement("Fact", f'The account states “{clash["statement"]}”', [claim])
        statement(labels["conflicts"], clash["reason"], [claim, *map(ref, clash["counter_evidence"])])
    lead = report["false_lead"]
    lines += ["## Alternative explanation", ""]
    if lead:
        quote(lead["clue"])
        for r in lead["refs"]:
            quote(r)
        statement(labels["false_lead"], f"{lead['who']} · {lead['explanation']}", [lead["clue"], *lead["refs"]])
    else:
        statement(labels["false_lead"], "No alternative lead could be resolved.")
    lines += ["## Timeline", "", "| Label | Time | Type | Actor | Extracted action | Source |",
              "|---|---|---|---|---|---|"]
    for event in report["events"]["timeline"]:
        prefix = "About " if event["precision"] == "approximate" else ""
        action = event["what"].replace("|", "\\|").replace("\n", " ")
        who = (event["who"] or "Unknown").replace("|", "\\|").replace("\n", " ")
        lines.append(f'| {labels["events"]} | {prefix}{event["when"]} | {event["kind"]} | {who} | '
                     f'{action} | {links([ref(event)])} |')
    lines += ["", "## Original evidence", ""]
    for r, citation in report["citations"].items():
        lines += [f'<a id="source-{r.replace(":", "-")}"></a>', "",
                  f'**Fact** · **{r}** · `{citation["source_filename"]}`', "", "> " + citation["exact_quote"], ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--model", default=Ollama.model)
    parser.add_argument("--markdown", type=Path, help="Optional readable .md report")
    args = parser.parse_args()
    try:
        if args.markdown and args.markdown.suffix != ".md":
            raise ValueError("Expected a .md report path")
        timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
        report = investigate(args.case.resolve(), timeline, Ollama(args.model))
        report["model"] = args.model
        if args.markdown:
            args.markdown.write_text(markdown(report), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Investigation failed: {exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["finding"] and report["permission"]["authorized"] is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
