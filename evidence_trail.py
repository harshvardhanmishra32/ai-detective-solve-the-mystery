"""Evidence verification shared by all questions. No answer keys or case routing."""

import re

from evidence_links import EvidenceLinks, identifiers, terms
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


GRANT = re.compile(r"\b(approved|authorized|granted|permitted)\b", re.I)
DENIAL = re.compile(
    r"\b(denied|refused|revoked|prohibited|forbidden|unauthorized|"
    r"(?:not|never) (?:been )?(?:approve[ds]?|authorize[ds]?|grant(?:ed)?|permitted|allowed)|"
    r"no (?:such |written |prior )?(?:approvals?|authorization|permission|exceptions?|grants?)"
    r"(?: (?:was )?granted)?)\b", re.I)
INCONCLUSIVE = re.compile(
    r"\?|\b(?:not|never) (?:been )?(?:denied|refused|revoked|prohibited)\b"
    r"|\bno (?:approval|permission|authorization) (?:is |was )?(?:required|needed)\b", re.I)
PERMISSION_TERMS = terms("for approval approved authorization authorized permission permitted granted")


def excludes_recipient(links, action, question, cited, audience):
    """Require an item link and a different stated recipient in the requested event trail."""
    if not action or not cited or not audience:
        return False
    records = [links.lines[p].text for p in [action, *links.context(action)]]
    if not any(cited & identifiers(row) for row in records):
        return False
    requested = terms(question) - PERMISSION_TERMS
    for row in records:
        for recipient in re.findall(r"\b(?:to|for) ([^.,;]+)", row, re.I):
            target = terms(recipient) & requested
            if target and target.isdisjoint(audience):
                return True
    return False


def check_permission(links, question, decision, policy, action=None):
    unknown = dict(authorized=None, reason="No verified permission decision.", refs=[])
    r, value = decision["ref"], decision["authorized"]
    if r not in policy or value is None:
        return unknown
    source = links.lines[r].document_id
    refs = [p for p in policy if links.lines[p].document_id == source]
    text = links.lines[r].text
    requested = identifiers(question)
    cited = identifiers(text)
    if requested and cited and requested.isdisjoint(cited):
        return unknown
    # Context is useful for review, but only the selected line can establish a decision.
    if INCONCLUSIVE.search(text):
        return unknown
    subject = terms(question + " " + (links.lines[action].text if action else "")) - PERMISSION_TERMS
    # A shared actor or clock alone does not identify the activity being permitted.
    topics = {word for word in subject if ":" not in word}
    if action:
        for event in links.events[action]:
            topics -= terms(event["who"] or "")
    relevant = bool(topics & terms(text))
    # Remove negated phrases first so "not approved" is never counted as a grant.
    grant = GRANT.search(DENIAL.sub("", text))
    denial = DENIAL.search(text)
    restricted = re.search(r"\b(?:for|to) ([^.,;]+?) only\b", text, re.I)
    audience = terms(restricted[1]) if restricted else set()
    if value:
        if not relevant or not grant or denial or re.search(r"\b(no|never|not)\b", text, re.I):
            return unknown
        if restricted and (not audience or not audience <= subject):
            return unknown
    elif grant and restricted and not denial:
        if audience <= subject or not excludes_recipient(links, action, question, cited, audience):
            return unknown
    elif not relevant or not denial or grant:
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
    permission = check_permission(links, question, decision, policy, action)
    return finding, permission, alternative(links, actor, question, generate), errors
