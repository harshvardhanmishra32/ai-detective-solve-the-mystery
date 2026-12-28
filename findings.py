"""Assess permission, alternative explanations and the strength of attribution."""

import re

from comparisons import identifiers, instant, mentions, only
from evidence_trail import codes, event_refs, search_terms
from suspects import confidence, ref, unique


def permission(trail, finding, question):
    """An absent permission or an incomplete register cannot establish refusal."""
    unknown = dict(authorized=None, reason="The available records do not settle permission.", refs=[])
    if not finding:
        return unknown
    policy = trail.search("approval approved permissions exception exceptions authorization register approvals")
    facts = finding["facts"]
    if "take" in facts:
        approvals = [p for p in policy if mentions(p.text, "approved")
                     and not re.search(r"\b(not|never|without)\b", p.text, re.I)]
        matching = [p for p in approvals if mentions(p.text, facts["take"])]
        exact = [p for p in matching if mentions(p.text, facts["audience"])]
        closed = only(p for p in policy if re.search(r"only .*approvals", p.text, re.I)
                      and re.search(r"neither was withdrawn|none were withdrawn", p.text, re.I))
        rule = only(p for p in policy if "sole authority" in p.text.lower())
        if (not closed or not rule or not matching
                or any(p.document_id != closed.document_id for p in approvals + [rule])):
            return unknown
        counts = {"one": 1, "two": 2, "three": 3, "four": 4}
        count = re.search(r"only (\w+) approvals", closed.text.lower())
        if not count or counts.get(count[1], count[1]) not in (len(approvals), str(len(approvals))):
            return unknown
        allowed = bool(exact)
        reason = ("The approval covers this recording and audience." if allowed else
                  "The closed register approves different recording and audience combinations.")
        return dict(authorized=allowed, reason=reason, refs=[p.ref for p in [rule, *approvals, closed]])

    denial = re.compile(r"\bno (?:such |prior |written )?(?:approval|exceptions?|permission)\b", re.I)
    subject = search_terms(question)
    # A batch number alone can refer to different materials in the same batch.
    terms = {t for t in subject if t.isalpha() and t not in {"authorized", "route", "removal"}}
    requested_ids = codes({"exact_quote": question})
    decisions = [p for p in policy if terms & search_terms(p.text)
                 and (not codes(p.citation()) or not requested_ids or codes(p.citation()) & requested_ids)]
    refusals = [p for p in decisions if denial.search(p.text)]
    grants = [p for p in decisions if re.search(r"\b(approved|authorized|permitted)\b", p.text, re.I)
              and not re.search(r"\b(not|never|without)\b", p.text, re.I)]
    rules = [p for p in policy if re.search(r"\b(requir\w*|needs?|unless)\b", p.text, re.I)
             and subject & search_terms(p.text)]
    if not rules or bool(refusals) == bool(grants):
        return unknown
    if grants and not any(codes(p.citation()) & requested_ids for p in grants):
        return unknown
    if "ticket" in facts and not any(facts["destination"].replace("_", " ") in p.text for p in rules):
        return unknown
    reason = ("The records include an explicit approval for the identified item." if grants else
              "The required approval or exception was explicitly ruled out by the responsible office.")
    return dict(authorized=bool(grants), reason=reason, refs=unique(p.ref for p in rules + refusals + grants))


def alternative(trail, finding):
    if not finding:
        return
    facts = finding["facts"]
    others = [e for e in trail.observed if e["who"] != finding["person"]]
    if "job" in facts:
        # Trace a second use of the same recording to its own audience.
        for action, log, sync in trail.links:
            job = only(identifiers(log))
            if not job or job == facts["job"] or facts["take"] not in codes(log):
                continue
            receipt = only(e for e in trail.events if job in identifiers(e) and e["kind"] == "record"
                           and instant(e) > instant(log) and e["document_id"] != log["document_id"])
            if not receipt or not receipt["where"] or not mentions(receipt["exact_quote"], receipt["where"]):
                continue
            message = only(e for e in others if e["who"] == action["who"]
                           and mentions(e["exact_quote"], facts["venue"])
                           and instant(receipt).strftime("%Y%m%d%H%M") == instant(e).strftime("%Y%m%d%H%M"))
            if (message and mentions(receipt["exact_quote"], "played")
                    and not mentions(receipt["exact_quote"], facts["audience"])):
                context = [r for r in trail.people[message["who"]]["accounts"]
                           if re.search(r"check|test", trail.index.passages[r].text, re.I)]
                return dict(who=message["who"], clue=ref(message), job=job,
                            explanation=f"The message fits {job}, a separate use of the recording for the "
                                        f"{receipt['where']}. The public broadcast had a different job ID.",
                            refs=event_refs(action, log, receipt) + [sync.ref, *context])
        return

    # A visible container is a lead. Look for the same item in an independent
    # handover message and in the person's own account before explaining it.
    for sighting in others:
        text = sighting["exact_quote"]
        if not re.search(r"\b(leaves?|exits?|walked out|left)\b", text, re.I):
            continue
        item = re.search(r"\b(?:with|carrying) (?:a |an |the )?(?:similar )?([\w -]+)\.", text)
        if not item:
            continue
        name = sighting["who"]
        noun = item[1].split()[-1]
        accounts = [r for r in trail.people[name]["accounts"] if mentions(trail.index.passages[r].text, noun)]
        if not accounts:
            continue
        records = [p for p in trail.search(item[1] + " " + name)
                   if p.document_id != sighting["document_id"]]
        handovers = [p for p in records if mentions(p.text, name.split()[0])
                     and re.search(r"\b(handed|gave|issued)\b", p.text, re.I)]
        for handover in handovers:
            context = [p for p in records if p.document_id == handover.document_id
                       and abs(p.line - handover.line) <= 2 and mentions(p.text, noun)]
            if context:
                permits = [p.ref for p in records if mentions(p.text, name.split()[0])
                           and re.search(r"\b(can take|may take|permitted)\b", p.text, re.I)
                           and search_terms(p.text).intersection(search_terms(handover.text)) - search_terms(name)]
                return dict(who=name, clue=ref(sighting),
                            explanation=f"The {item[1]} has a separate explanation in the handover record. "
                                        f"The record reads “{handover.text}”",
                            refs=unique([handover.ref, *[p.ref for p in context], *accounts, *permits]))


def assess(people, finding, lead, index, sources):
    """Distinguish a person's recorded involvement from the action under review."""
    for name, person in people.items():
        linked = bool(finding and name == finding["person"])
        if linked:
            support = finding["refs"]
            counter = person["accounts"]
            note = finding["limitation"]
        else:
            support = person["actions"]
            counter = [finding["action"]] if finding else []
            note = ("The linked action points to a different participant." if finding else
                    "The evidence does not resolve who performed the action.")
            if lead and lead["who"] == name:
                support = [lead["clue"]]
                counter = lead["refs"] + counter
                note = lead["explanation"]
        level, why = confidence(linked=linked,
                                sources=[sources[index.passages[r].document_id] for r in support],
                                direct=bool(linked and finding["direct"]))
        person.update(support=support, counter=counter, assessment=note, confidence=level, basis=why)
