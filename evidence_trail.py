"""Evidence verification shared by all questions. No answer keys or case routing."""

import re

from evidence_links import EvidenceLinks, identifiers
from proposals import alternative, propose_actor, related, review


def check_details(links, claims):
    values, refs = {}, {}
    for key, claim in claims.items():
        value, r = claim["value"], claim["ref"]
        if not r or value is None:
            continue
        if isinstance(value, str):
            # A fragment of a longer word or hyphenated ID is not a quoted detail.
            pattern = r"(?<![\w-])" + re.escape(value.casefold()) + r"(?![\w-])"
            if not value.strip() or not re.search(pattern, links.lines[r].text.casefold()):
                continue
        values[key] = value
        refs[key] = r
    return values, refs


def check_permission(links, question, decision, policy):
    unknown = dict(authorized=None, reason="No verified permission decision.", refs=[])
    r, value = decision["ref"], decision["authorized"]
    if r not in policy or value is None:
        return unknown
    source = links.lines[r].document_id
    refs = [p for p in policy if links.lines[p].document_id == source]
    language = " ".join(links.lines[i].text for i in refs)
    requested = identifiers(question)
    cited = identifiers(links.lines[r].text)
    if requested and cited and requested.isdisjoint(cited):
        return unknown
    # General safeguards against using silence as a denial or a request as a grant.
    if value and re.search(r"\b(no|never|not|denied|refused|revoked|prohibited)\b", links.lines[r].text, re.I):
        return unknown
    if value and not re.search(r"\b(approved|authorized|granted|permitted)\b", links.lines[r].text, re.I):
        return unknown
    if not value and not re.search(r"\b(no|not|never|only|denied|refused|revoked|prohibited)\b", language, re.I):
        return unknown
    return dict(authorized=value, refs=refs, decision_ref=r,
                reason="The model interprets the cited permission records as covering this action."
                if value else "The model interprets the cited permission records as excluding this action.")


def investigate_evidence(case, timeline, brief, generate):
    question = brief["question"]
    details = brief.get("details", {})
    if not isinstance(question, str) or not question.strip() or not isinstance(details, dict):
        raise ValueError("Expected a question and optional detail descriptions")
    if {"permission", "basis"} & details.keys() or not all(isinstance(v, str) for v in details.values()):
        raise ValueError("Invalid detail descriptions")
    links = EvidenceLinks(case, timeline)
    actor, errors = propose_actor(links, question, generate)
    if not actor:
        return None, dict(authorized=None, refs=[], reason="No verified action."), None, errors
    person, action = actor
    claims, decision, policy, basis = review(links, question, actor, details, generate)
    for r in basis:
        if re.match(r"^\d{2}:\d{2}", links.lines[r].text) and r not in links.events:
            errors.append(f"Cited event {r} is missing from the supplied timeline.")
            return None, dict(authorized=None, refs=[], reason="Incomplete event chain."), None, errors
    facts, refs = check_details(links, claims)
    chain = related(links, question, action)
    finding = dict(person=person, action=action, facts=facts, fact_refs=refs,
                   summary=f"The evidence points to {person} for the action in the question.",
                   limitation="The evidence does not establish intent.",
                   refs=list(dict.fromkeys([action, *chain, *basis, *refs.values()])),
                   direct=not links.context(action) and any(
                       e["kind"] == "observation" for e in links.events[action]))
    return finding, check_permission(links, question, decision, policy), alternative(links, actor, question, generate), errors
