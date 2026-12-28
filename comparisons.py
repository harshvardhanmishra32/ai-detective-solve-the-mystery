"""Conservative checks on LLM-extracted claims. No case IDs or reference answers."""

import re
from datetime import datetime

from retrieval import tokens


def instant(event):
    return datetime.fromisoformat(event["when"].replace("Z", "+00:00"))


def only(items):
    items = list(items)
    return items[0] if len(items) == 1 else None


def mentions(text, term):
    return bool(term and re.search(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", text, re.I))


def identifiers(event):
    return set(re.findall(r"\b[A-Z]+-\d+\b", event["exact_quote"]))


def shared_terms(statement, *actions):
    terms = {t for t in tokens(statement) if len(t) > 3}
    for action in actions:
        terms.intersection_update(tokens(action["what"]))
    return terms


def same_action(statement, first, second):
    # A shared object alone cannot distinguish packing it from passing it on.
    transfer = r"\b(?:hand|pass|deliver)(?:s|ed|ing)?\b"
    if re.search(transfer, statement, re.I):
        return all(re.search(transfer, e["what"], re.I) for e in (first, second))
    verb = first["what"].split()[0]
    return mentions(statement, verb) and mentions(second["what"], verb)


def passage(index, event):
    return index.passages[f'{event["document_id"]}:{event["line_start"]}']


class Comparisons:
    def __init__(self, index, timeline, witness_docs):
        self.index = index
        self.witness_docs = witness_docs
        self.events = [e for e in timeline if e["document_id"] not in witness_docs
                       and e["precision"] == "stated"
                       and instant(e).strftime("%H:%M") in e["exact_quote"]]

    def search(self, query):
        return [p for p, _ in self.index.search(query, len(self.index.passages))
                if p.document_id not in self.witness_docs]

    def check(self, kind, claim, statement):
        actor = claim["who"]
        if not actor or not mentions(claim["exact_quote"].partition(": ")[0], actor.split()[0]):
            return
        own = [e for e in self.events if e["who"] == actor and mentions(e["exact_quote"], actor)]
        if kind == "departure_time":
            return self.departure(claim, statement, own)
        if kind == "return_denial":
            return self.return_visit(statement, own)
        if kind == "relative_order":
            return self.order(statement, own)
        if kind == "destination":
            return self.destination(statement, own)
        if kind in ("action_denial", "effect"):
            return self.operation(kind, statement, own)

    def departure(self, claim, statement, own):
        if not claim["when"] or not re.search(r"\b(left|exited|departed)\b", statement, re.I):
            return
        when = instant(claim)
        if when.strftime("%H:%M") not in statement:
            return
        exit_event = only(e for e in own if e["kind"] == "observation"
                          and mentions(statement, e["where"])
                          and re.search(r"\b(leaves?|exits?|exited|left)\b", e["what"], re.I))
        if exit_event and when.date() == instant(exit_event).date():
            gap = abs((instant(exit_event) - when).total_seconds())
            tolerance = 600 if claim["precision"] == "approximate" else 60
            if gap > tolerance:
                return (f"The recorded exit from {exit_event['where']} differs from the stated "
                        f"time by {int(gap // 60)} min {int(gap % 60)} s.", [exit_event])

    def return_visit(self, statement, own):
        if not re.search(r"\b(never|didn't|did not)\b", statement, re.I):
            return
        visits = [e for e in own if e["kind"] == "observation" and mentions(statement, e["where"])]
        for i, leave in enumerate(visits):
            if not re.search(r"\b(leaves?|exits?|left)\b", leave["what"], re.I):
                continue
            for entry in visits[i+1:]:
                if (entry["where"] == leave["where"] and instant(entry) > instant(leave)
                        and re.search(r"\b(enters?|entered|returns?)\b", entry["what"], re.I)):
                    return f"The camera shows an exit and later entry at {entry['where']}.", [leave, entry]

    def order(self, statement, own):
        order = re.search(r"\b(before|after)\b", statement, re.I)
        if not order:
            return
        # Two people may both pack and later pass things over. Require a
        # shared detail from the statement to disambiguate the actions.
        pairs = [(a, b) for a in own for b in self.events
                 if a["where"] and a["where"] == b["where"] and a["who"] != b["who"]
                 and a["document_id"] == b["document_id"]
                 and mentions(statement[order.end():], b["who"])
                 and mentions(b["exact_quote"], b["who"])
                 and shared_terms(statement, a, b)
                 and same_action(statement, a, b)]
        pair = only(pairs)
        if pair and instant(pair[0]) != instant(pair[1]):
            earlier, later = sorted(pair, key=instant)
            if (earlier == pair[0]) != (order[1].lower() == "before"):
                return (f"At {earlier['where']}, {earlier['who']} acted before {later['who']}.",
                        [earlier, later])

    def linked(self, own):
        """Match an observed action to a distinct device at the same place and second."""
        for action in own:
            clock = instant(action).strftime("%H:%M:%S")
            if clock not in action["exact_quote"] or not mentions(action["exact_quote"], action["where"]):
                continue
            sync = next((p for p in self.search("clock second synchronized")
                         if p.document_id == action["document_id"]
                         and re.search(r"agreed to the second|synchroni[sz]ed", p.text, re.I)
                         and not re.search(r"\b(not|never|weren't|wasn't)\b", p.text, re.I)), None)
            if not sync:
                continue
            simultaneous = [e for e in self.events if instant(e) == instant(action)
                            and mentions(e["exact_quote"], action["where"]) and clock in e["exact_quote"]]
            log = only(e for e in simultaneous if e["kind"] == "record"
                       and e["document_id"] != action["document_id"])
            if log and len(simultaneous) == 2:
                yield action, log, sync

    def destination(self, statement, own):
        # The stated receiver must have a different ID. A missing receipt alone proves nothing.
        routes = list(self.linked(own))
        if len(routes) != 1:
            return
        action, log, sync = routes[0]
        code = only(identifiers(log))
        if not code or not shared_terms(statement, action):
            return
        receipts = [e for e in self.events if instant(e) > instant(log) and e["where"]
                    and e["document_id"] not in (log["document_id"], action["document_id"])
                    and identifiers(e)]
        actual = only(e for e in receipts if code in identifiers(e))
        if not actual:
            return
        claimed = only(e for e in receipts if e["document_id"] == actual["document_id"]
                       and mentions(statement, e["where"])
                       and mentions(e["exact_quote"], e["where"]))
        if claimed and actual["where"] != claimed["where"] and code not in identifiers(claimed):
            evidence = [action, log, sync, actual, claimed]
            if not mentions(actual["exact_quote"], actual["where"]):
                heading = self.index.passages.get(f'{actual["document_id"]}:{actual["line_start"] - 1}')
                if not heading or not mentions(heading.text, actual["where"]):
                    return
                evidence.append(heading)
            return (f"The time links the handover to {code}. The receipt places it at "
                    f"{actual['where']}. The stated destination received a different ID.",
                    evidence)

    def operation(self, kind, statement, own):
        for action, log, sync in self.linked(own):
            command = only(re.findall(r"\b[A-Z]{2,}\b", log["exact_quote"]))
            if not command or not mentions(statement, command):
                continue
            if kind == "action_denial" and re.search(r"\b(never|didn't|did not)\b", statement, re.I):
                return (f"The operator's action coincides with the {command} record at "
                        f"{action['where']}.", [action, log, sync])
            if (kind != "effect" or re.search(r"\b(never|didn't|not|unchanged)\b", statement, re.I)
                    or not re.search(r"\b(replaced|changed|updated)\b", statement, re.I)):
                continue
            rules = self.search(statement + " " + command)
            rule = next((p for p in rules if mentions(p.text, command)
                         and re.search(r"\bfuture\b", p.text, re.I)
                         and re.search(r"\b(keeps?|retains?|unchanged)\b", p.text, re.I)), None)
            if not rule or not set(tokens(statement)).intersection(tokens(rule.text), {"pending", "waiting", "existing"}):
                continue
            # An ID present before and after the edit ties the rule to a real pending operation.
            links = [(start, end, code) for start in self.events
                     if start["where"] == log["where"] and start["document_id"] == log["document_id"]
                     and instant(start) < instant(log)
                     for end in self.events if end["kind"] == "record" and instant(end) > instant(log)
                     and end["document_id"] != log["document_id"]
                     for code in identifiers(start) & identifiers(end)]
            link = only(links)
            if link:
                start, end, code = link
                return (f"The procedure preserves pending items across {command}. "
                        f"{code} appears before and after the change.", [action, log, sync, rule, start, end])
