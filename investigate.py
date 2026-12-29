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
        "permission": authorization, "people": people, "false_lead": lead,
        "rejections": rejections, "conflicts": conflicts, "events": timeline, "model_responses": answers,
        "citations": {r: p.citation() for r, p in index.passages.items() if r in refs},
    }


def links(refs):
    return " ".join(f'[{r}](#source-{r.replace(":", "-")})' for r in refs)


def markdown(report):
    finding = report["finding"]
    auth = report["permission"]
    lines = ["# AI Detective · Investigation report", "", report["question"], "", "## Finding", ""]
    if finding:
        profile = report["people"][finding["person"]]
        lines.extend([f"**{finding['person']} · {profile['confidence']} confidence**", "",
                      finding["summary"] + " " + links(finding["refs"]), "", profile["basis"],
                      "", finding["limitation"], ""])
    else:
        lines.extend(["Insufficient evidence to attribute this action to one person.", ""])
    decision = {True: "Authorized", False: "Unauthorized", None: "Authorization unresolved"}
    lines += [f"**{decision[auth['authorized']]}**", "", auth["reason"] + " " + links(auth["refs"]),
              "", "## People considered", "",
              "Confidence refers to the action in the question. Intent is outside this assessment.", ""]
    for name, profile in report["people"].items():
        lines += [f"### {name} · {profile['confidence']} confidence", ""]
        if not finding or name != finding["person"]:
            if not report["false_lead"] or name != report["false_lead"]["who"]:
                lines += [profile["assessment"], ""]
            else:
                lines += ["See the alternative explanation below.", ""]
        if profile["actions"]:
            lines += ["Recorded activity", ""]
            for r in profile["actions"]:
                lines.append(f'- {report["citations"][r]["exact_quote"]} ' + links([r]))
            lines.append("")
        for key, title in (("accounts", "Accounts"), ("support", "Reasons to consider"),
                           ("counter", "Counterpoints or qualifications")):
            if profile[key] and (key != "support" or profile[key] != profile["actions"]):
                lines.append(f"- {title} {links(profile[key])}")
        if profile["conflicts"]:
            lines.append("- See " + ", ".join(f"conflict {i}" for i in profile["conflicts"]))
        lines.append("")
    lines += ["## Conflicting accounts", ""]
    if not report["conflicts"]["contradictions"]:
        lines += ["No supported conflict found in the checked statements.", ""]
    for i, clash in enumerate(report["conflicts"]["contradictions"], 1):
        lines += [f"### Conflict {i}", "", f"“{clash['statement']}” " + links([ref(clash["claim"])]),
                  "", clash["reason"] + " " + links(map(ref, clash["counter_evidence"])), ""]
    lead = report["false_lead"]
    lines += ["## Alternative explanation", ""]
    if lead:
        clue = report["citations"][lead["clue"]]["exact_quote"]
        lines += [f"**{lead['who']}**", "", f"“{clue}” " + links([lead["clue"]]), "",
                  lead["explanation"] + " " + links(lead["refs"]), ""]
    else:
        lines += ["No alternative lead could be resolved.", ""]
    lines += ["## Timeline", "", "Times retain their recorded offsets. The source links open the original wording.", "",
              "| Time | Type | Actor | Extracted action | Source |", "|---|---|---|---|---|"]
    for event in report["events"]["timeline"]:
        prefix = "About " if event["precision"] == "approximate" else ""
        action = event["what"].replace("|", "\\|").replace("\n", " ")
        lines.append(f'| {prefix}{event["when"]} | {event["kind"]} | {event["who"] or "Unknown"} | '
                     f'{action} | {links([ref(event)])} |')
    lines += ["", "## Original evidence", ""]
    for r, citation in report["citations"].items():
        lines += [f'<a id="source-{r.replace(":", "-")}"></a>', "",
                  f'**{r}** · `{citation["source_filename"]}`', "", "> " + citation["exact_quote"], ""]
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
