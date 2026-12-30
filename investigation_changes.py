"""Compare verified investigation results without treating new evidence as automatically decisive."""

from suspects import ref


def conclusions(report):
    """Use source IDs and typed values, independent of Markdown and generated wording."""
    finding = report["finding"] or {}
    person = finding.get("person")
    profile = report["people"].get(person, {})
    permission = report["permission"]
    lead = report["false_lead"] or {}
    fields = {}

    def add(name, value, refs):
        fields[name] = dict(value=value, refs=sorted(set(refs)))

    add("actor", person, finding.get("refs", []))
    add("action_line", finding.get("action"), [finding["action"]] if finding else [])
    add("confidence", profile.get("confidence"), profile.get("support", []))
    add("authorized", permission["authorized"], permission["refs"])
    add("false_lead", lead.get("who"), [lead["clue"], *lead["refs"]] if lead else [])
    add("alternative_id", lead.get("identifier"), lead.get("refs", []))
    for name in report["labels"]["details"]:
        source = finding.get("fact_refs", {}).get(name)
        add("detail." + name, finding.get("facts", {}).get(name), [source] if source else [])
    return fields


def contradictions(report):
    return [{"claim": ref(c["claim"]), "statement": c["statement"], "reason": c["reason"],
             "counter_evidence": sorted({ref(e) for e in c["counter_evidence"]})}
            for c in report["conflicts"]["contradictions"]]


def compare(before, after):
    if before["case_id"] != after["case_id"] or before["question"] != after["question"]:
        raise ValueError("Cannot compare different cases or investigation questions")
    old = conclusions(before)
    new = conclusions(after)
    changes = {}
    for name in old:
        if old[name] != new[name]:
            changes[name] = {
                "before": old[name], "after": new[name],
                "value_changed": old[name]["value"] != new[name]["value"],
            }
    previous = contradictions(before)
    current = contradictions(after)
    known = set(before["events"]["documents"])
    added = [doc for doc in after["events"]["documents"] if doc not in known]
    if not known.issubset(after["events"]["documents"]) or not added:
        raise ValueError("Expected an expanded evidence set")
    events = after["events"]
    return {
        "case_id": after["case_id"],
        "question": after["question"],
        "added_documents": added,
        "added_events": {group: [ref(e) for e in events[group] if e["document_id"] in added]
                         for group in ("timeline", "undated")},
        "conclusions": changes,
        "contradictions_added": [c for c in current if c not in previous],
        "contradictions_removed": [c for c in previous if c not in current],
    }


def summary(delta):
    """Show changes in support even when the attributed actor stays the same."""
    def show(value):
        if value is None:
            return "Unknown"
        return str(value)

    lines = ["Added evidence · " + ", ".join(delta["added_documents"])]
    for name, change in delta["conclusions"].items():
        old, new = change["before"], change["after"]
        if change["value_changed"]:
            lines.append(f"{name} · {show(old['value'])} → {show(new['value'])}")
        else:
            lines.append(f"{name} · {show(new['value'])} unchanged, supporting citations changed")
        for label, entry in (("Before", old), ("After", new)):
            if entry["refs"]:
                lines.append(f"  {label} · " + " ".join(entry["refs"]))
    for key, label in (("contradictions_added", "New conflict"), ("contradictions_removed", "Prior conflict no longer flagged")):
        for item in delta[key]:
            sources = " ".join([item["claim"], *item["counter_evidence"]])
            lines.append(f"{label} · {item['reason']} [{sources}]")
    if len(lines) == 1:
        lines.append("No change to the compared conclusions, citations or conflicts.")
    return "\n".join(lines)
