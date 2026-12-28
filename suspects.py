"""Track witness accounts and recorded actions separately from attribution."""

from comparisons import mentions


def ref(item):
    return f'{item["document_id"]}:{item["line_start"]}'


def unique(items):
    return list(dict.fromkeys(items))


def track_people(timeline, conflicts):
    """Use the interviewees as candidates. Resolve a short name only if unique."""
    witnesses = set(conflicts["witness_documents"])
    events = timeline["timeline"] + timeline["undated"]
    names = {e["who"] for e in events if e["who"] and len(e["who"].split()) > 1
             and mentions(e["exact_quote"], e["who"])}
    people = {}
    for e in events:
        speaker = e["who"]
        if not speaker or e["document_id"] not in witnesses or e["kind"] != "claim":
            continue
        if not mentions(e["exact_quote"].partition(": ")[0], speaker.split()[0]):
            continue
        matches = [name for name in names if name.startswith(speaker + " ")]
        if len(matches) > 1:
            continue
        name = matches[0] if matches else speaker
        profile = people.setdefault(name, {"accounts": [], "actions": [], "conflicts": []})
        if ref(e) not in profile["accounts"]:
            profile["accounts"].append(ref(e))

    for name, profile in people.items():
        profile["actions"] = unique(
            ref(e) for e in timeline["timeline"]
            if e["document_id"] not in witnesses and e["who"] == name
            and mentions(e["exact_quote"], name)
        )
        profile["conflicts"] = [
            i for i, finding in enumerate(conflicts["contradictions"], 1)
            if ref(finding["claim"]) in profile["accounts"]
        ]
    return dict(sorted(people.items()))


def confidence(*, linked, sources, direct):
    """Qualitative support for a particular action. Repetition adds no votes."""
    if not linked:
        return "low", "No unique evidence trail links this person to the action."
    if len(set(sources)) < 2:
        return "low", "Only one independent source supports the link."
    if not direct:
        return "medium", "Multiple sources agree, but attribution requires an indirect link."
    return "high", "A direct observation and independent corroboration support the action."
