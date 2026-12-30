"""Build an isolated case copy and extend its timeline with new source documents."""

from datetime import datetime
from shutil import copyfile

from evaluate_report import replay
from extraction import extract_events, load_evidence, policy_only, schema_for
from timeline import validate_timeline


def snapshot(case, saved, additions, folder):
    """Stage a copy containing only the public question and evidence. Never edit the input."""
    if not additions:
        raise ValueError("Supply at least one new evidence file")
    current = load_evidence(case)
    target = folder / case.name
    target.mkdir()
    evidence = target / "evidence"
    evidence.mkdir()
    copyfile(case / "question.json", target / "question.json")
    for doc in current:
        copyfile(case / "evidence" / doc.filename, evidence / doc.filename)

    # Verify against exactly the copy we will extend, before any new model calls.
    replay(target, saved)
    names = {doc.filename.casefold() for doc in current}
    for path in additions:
        if path.is_symlink() or not path.is_file() or path.suffix != ".txt":
            raise ValueError(f"Expected a regular .txt evidence file: {path.name}")
        if path.name.casefold() in names:
            raise ValueError(f"Duplicate filename: {path.name}")
        names.add(path.name.casefold())
        copyfile(path, evidence / path.name)

    documents = load_evidence(target)
    old = {doc.document_id for doc in current}
    added = [doc for doc in documents if doc.document_id not in old]
    # Different IDs must not turn the same evidence into apparent corroboration.
    def body(doc):
        return doc.text.partition("\n")[2].strip()

    bodies = {body(doc) for doc in current}
    ids = {key.casefold() for key in old}
    for doc in added:
        if doc.document_id.casefold() in ids or body(doc) in bodies:
            raise ValueError(f"Duplicate ID or evidence content: {doc.filename}")
        schema_for(doc)
        bodies.add(body(doc))
        ids.add(doc.document_id.casefold())
    return target, documents, added


def extend_timeline(case, previous, documents, added, generate):
    """Reuse verified events. Only new evidence goes through event extraction."""
    order = {doc.document_id: i for i, doc in enumerate(documents)}
    dated = list(previous["timeline"])
    undated = list(previous["undated"])
    reviews = list(previous.get("time_reviews", []))
    policies = list(previous.get("policy_documents", []))
    for doc in added:
        events = extract_events(doc, generate, time_reviews=reviews)
        if not events:
            if not policy_only(doc):
                raise ValueError(f"{doc.document_id}: No events returned")
            policies.append(doc.document_id)
        for event in events:
            (dated if event["when"] else undated).append(event)

    def source_order(item):
        return order[item["document_id"]]

    # Match a fresh timeline's document order at equal instants across time zones.
    dated.sort(key=lambda e: (datetime.fromisoformat(e["when"].replace("Z", "+00:00")), source_order(e)))
    undated.sort(key=source_order)
    reviews.sort(key=source_order)
    timeline = dict(case_id=case.name, documents=list(order), timeline=dated, undated=undated,
                    time_reviews=reviews, issues=[])
    if policies:
        timeline["policy_documents"] = sorted(policies, key=order.__getitem__)
    validate_timeline(case, timeline)
    return timeline
