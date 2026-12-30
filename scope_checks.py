"""Conservative cross-checks on the scope of a proposed answer."""

import re

from evidence_links import identifiers, precise_instant, terms
from suspects import ref


def simultaneous_ids(events, action):
    """Use only exact second-level links to the selected event, never later changes."""
    moments = {precise_instant(e) for e in events if ref(e) == action} - {None}
    ids = set()
    for e in events:
        if precise_instant(e) in moments:
            ids.update(identifiers(e["exact_quote"]))
    return ids


def incompatible(ids, anchors):
    """Reject an alternative serial of the same family, such as AB-9 vs AB-8."""
    for key in ids - anchors:
        prefix = re.sub(r"\d+$", "", key)
        if prefix and prefix != key and any(re.sub(r"\d+$", "", a) == prefix for a in anchors):
            return True
    return False


def check_scope(finding, permission, conflicts, timeline, index, question, rejections):
    """A disputed statement or a different approval cannot settle a detail."""
    if not finding:
        return
    disputed = {ref(c["claim"]) for c in conflicts["contradictions"]}
    ids = simultaneous_ids(timeline["timeline"], finding["action"])
    for key, r in list(finding["fact_refs"].items()):
        value = finding["facts"][key]
        if r in disputed or (isinstance(value, str) and incompatible(identifiers(value), ids)):
            rejections.append(f"Insufficient support for {key} at {r}.")
            del finding["facts"][key]
            del finding["fact_refs"][key]

    if permission["authorized"] is None:
        return
    decision = permission["decision_ref"]
    text = index.passages[decision].text
    cited = identifiers(text)
    if decision in disputed or incompatible(cited, ids) or incompatible(cited, identifiers(question)):
        rejections.append("The permission record is disputed or refers to a different serial.")
        permission.update(authorized=None, reason="The cited permission decision remains unresolved.")
        return
    if not permission["authorized"]:
        return
    # An identifier can cover several items. A more specific restriction in
    # the same document needs review even if the batch or account ID matches.
    query = terms(question) - identifiers(question) - terms("approval authorized permission granted")
    covered = query & terms(text)
    if any(len(covered) < len(query & terms(index.passages[r].text)) for r in permission["refs"]):
        rejections.append("The cited grant may concern a different action or item.")
        permission.update(authorized=None, reason="The scope of the cited approval remains unresolved.")
