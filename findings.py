"""Assess proposed findings independently of the investigation question."""

from suspects import confidence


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
