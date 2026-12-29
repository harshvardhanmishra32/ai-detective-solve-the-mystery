"""Build a case-independent index of people, source lines and possible connections."""

import re
from collections import defaultdict
from datetime import datetime

from retrieval import EvidenceIndex, tokens
from timeline import validate_timeline


def identifiers(text):
    """Keep compound IDs and long serial numbers, dropping dates and clocks."""
    text = re.sub(r"\d{4}-\d\d-\d\d|\d\d:\d\d(?::\d\d)?", " ", text)
    return {t for t in tokens(text) if (t.isdecimal() and len(t) >= 3)
            or (len(t) >= 3 and any(c.isalpha() for c in t) and any(c.isdigit() for c in t))}


def terms(text):
    return {re.sub(r"(?<=\w\w\w)(ed|ing|s)$", "", t)
            for t in tokens(text) if (len(t) >= 3 or any(c.isdigit() for c in t))
            and t not in {"the", "and", "was", "from", "had", "that", "did", "his", "her",
                          "with", "who", "which", "what", "where", "this", "how", "when"}}


def precise_instant(event):
    if event["when"] and event["precision"] == "stated":
        when = datetime.fromisoformat(event["when"].replace("Z", "+00:00"))
        if when.strftime("%H:%M:%S") in event["exact_quote"]:
            return when


class EvidenceLinks:
    def __init__(self, case, timeline):
        validate_timeline(case, timeline)
        if timeline["issues"]:
            raise ValueError("Resolve timeline issues before investigating")
        self.index = EvidenceIndex(case)
        self.lines = self.index.passages
        self.actors = defaultdict(list)
        self.moments = defaultdict(set)
        self.keys = defaultdict(set)
        self.events = defaultdict(list)
        self.anchors = {}
        for r, p in self.lines.items():
            for key in identifiers(p.text):
                self.keys[key].add(r)
        for e in timeline["timeline"] + timeline["undated"]:
            r = f'{e["document_id"]}:{e["line_start"]}'
            if r not in self.lines or self.lines[r].text != e["exact_quote"]:
                raise ValueError("Expected a complete current source line")
            self.events[r].append(e)
            when = precise_instant(e)
            if when is not None:
                self.moments[when].add(r)
            # A device event can corroborate an action, never identify its operator by itself.
            name = e["who"]
            if (e["kind"] != "record" and name and name.casefold() != "null"
                    and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", e["exact_quote"], re.I)):
                if r not in self.actors[name]:
                    self.actors[name].append(r)
                self.anchors[f"{name} [{r}]"] = (name, r)
        self.adjacent = defaultdict(set)
        for group in [*self.moments.values(), *self.keys.values()]:
            if len(group) > 4:  # Common batch/location IDs make weak links.
                continue
            for r in group:
                self.adjacent[r].update(group - {r})

    def context(self, r):
        """Show concurrent records and their ID matches without asserting causality."""
        concurrent = set()
        for group in self.moments.values():
            if r in group:
                concurrent.update(group - {r})
        connected = set().union(*(self.adjacent[i] for i in concurrent | {r}))
        return sorted(concurrent) + sorted(connected - concurrent - {r})

    def options(self, question):
        """Rank all candidates by distinct query terms on their cited path."""
        query = terms(question)
        paths = {}
        for key, (_, r) in self.anchors.items():
            linked = self.context(r)
            direct = terms(self.lines[r].text)
            evidence = set(direct)
            for other in linked:
                evidence.update(terms(self.lines[other].text))
            score = (len(query & evidence), len(query & direct))
            rows = [f"{key} {self.lines[r].text}"]
            for other in linked:
                rows.append(f"  related [{other}] {self.lines[other].text}")
            paths[key] = (score, "\n".join(rows))
        return {k: paths[k][1] for k in sorted(paths, key=lambda k: paths[k][0], reverse=True)}
