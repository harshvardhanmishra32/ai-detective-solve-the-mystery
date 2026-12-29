"""Build candidate explanations using records independent of the suspicious event."""

import re
from datetime import datetime

from evidence_links import identifiers, precise_instant, terms
from retrieval import tokens


def minute(event):
    if event["when"] and event["precision"] == "stated":
        return datetime.fromisoformat(event["when"].replace("Z", "+00:00")).replace(second=0, microsecond=0)


def matching_receipts(links, clue, entry, start, times):
    """Require a later receipt in another document with one unambiguous shared ID."""
    excluded = {links.lines[entry].document_id, links.lines[clue].document_id}
    codes = identifiers(links.lines[entry].text)
    for outcome in sorted(links.adjacent[entry]):
        line = links.lines[outcome]
        if line.document_id in excluded:
            continue
        common = codes & identifiers(line.text)
        if len(common) != 1:
            continue
        for event in links.events.get(outcome, []):
            instant = precise_instant(event)
            if event["kind"] == "record" and minute(event) in times and instant and instant > start:
                yield outcome, next(iter(common))
                break


def receipt_path(links, name, clue):
    """Match a timed statement to an outcome only via this person's observed action."""
    times = {minute(e) for e in links.events[clue]} - {None}
    paths = set()
    for r in links.actors[name]:
        if r == clue:
            continue
        instants = {precise_instant(e) for e in links.events[r] if e["kind"] == "observation"}
        for start in instants - {None}:
            for entry in links.moments[start] - {r}:
                if not any(e["kind"] == "record" and precise_instant(e) == start for e in links.events[entry]):
                    continue
                for outcome, code in matching_receipts(links, clue, entry, start, times):
                    paths.add((r, entry, outcome, code))
    return next(iter(paths)) if len(paths) == 1 else None


def lead_options(links, actor, question):
    """Prefer observed alternatives and claims backed by an independent machine record."""
    person, action = actor
    primary = terms(links.lines[action].text) - terms(person)
    exclude = terms(" ".join(links.actors)) | terms(question)
    exclude.update(terms("you for can will are has have all were one into them before too after our she out about went"))
    options = {}
    for key, (name, r) in links.anchors.items():
        if name == person or person.startswith(name + " "):
            continue
        event = links.events[r][0]
        if not event["when"]:
            continue
        source = links.lines[r]
        shared = {t for t in terms(source.text) - exclude if t.isalpha()}
        refs = []
        for p, _ in links.index.search(source.text, 20):
            if p.document_id != source.document_id and len(shared & terms(p.text)) >= 2:
                refs.append(p.ref)
        if not refs:
            continue
        # Prefer another person's explanation explicitly naming this participant.
        def independent(i):
            mentions = name.split()[0].casefold() in tokens(links.lines[i].text)
            return mentions and any(e["who"] and e["who"].split()[0] != name.split()[0]
                                    for e in links.events.get(i, []))

        refs.sort(key=independent, reverse=True)
        path = receipt_path(links, name, r)
        overlap = len(primary & terms(source.text))
        score = (bool(path), bool(precise_instant(event)), overlap,
                 len({links.lines[i].document_id for i in refs}))
        options[key] = score, refs[:4], path
    if not options:
        return {}
    best = max(score[:2] for score, _, _ in options.values())
    ranked = sorted(options, key=lambda k: options[k][0], reverse=True)
    return {k: options[k][1:] for k in ranked[:5] if options[k][0][:2] == best}


def lead_pairs(links, actor, question):
    """One model choice binds the sighting and its explanation together."""
    pairs = {}
    for key, (refs, path) in lead_options(links, actor, question).items():
        if path:
            observed, entry, outcome, code = path
            matching = [r for r in refs if identifiers(links.lines[r].text) & identifiers(links.lines[entry].text)]
            if matching:
                token = re.search(r"(?<!\w)" + re.escape(code) + r"(?!\w)", links.lines[outcome].text, re.I)
                if token:
                    pairs[f"{key} + {outcome}"] = (key, [*matching, observed, entry, outcome], token.group())
        else:
            for support in refs:
                pairs[f"{key} + {support}"] = (key, [support], None)
    return pairs
