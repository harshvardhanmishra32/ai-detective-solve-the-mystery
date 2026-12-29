"""Find one focused source for a missing detail or an inconsistent identifier."""

import re

from evidence_links import identifiers
from scope_checks import incompatible


def candidates(text, ids_only):
    """Bound the vocabulary to verbatim short spans of one record."""
    words = re.findall(r"\b\w+(?:-\w+)*\b", text)
    ids = identifiers(text)
    if ids_only:
        return [word for word in words if word.casefold() in ids]
    if len(words) > 60:
        return []
    choices = []
    for size in (3, 2, 1):
        for start in range(len(words) - size + 1):
            phrase = " ".join(words[start:start + size])
            if phrase in text:
                choices.append(phrase)
    return choices


def retry_source(links, action, continuations, claim):
    """Only retry an ambiguous field if there is a unique record to check."""
    value = claim["value"]
    if value is None or (isinstance(value, str) and value.strip().lower() in ("", "null")):
        if len(continuations) == 1:
            return continuations[0], False
        return
    if not isinstance(value, str):
        return
    given = identifiers(value)
    if not given:
        return
    simultaneous = {r for group in links.moments.values() if action in group for r in group}
    anchors = {r: identifiers(links.lines[r].text) for r in simultaneous}
    if not incompatible(given, set().union(*anchors.values())):
        return
    matches = [r for r, ids in anchors.items() if incompatible(given, ids)]
    if len(matches) == 1:
        return matches[0], True
