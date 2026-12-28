import unittest

from suspects import confidence, track_people


def event(doc, line, who, quote):
    return dict(document_id=doc, line_start=line, kind="claim", who=who, exact_quote=quote)


class SuspectTests(unittest.TestCase):
    def test_short_name_and_badge(self):
        statement = event("W", 3, "Jo", "Jo: I left early.")
        visit = event("V", 2, "Jo Vale", "Jo Vale returned.")
        badge = event("K", 9, "B-70", "B-70 assigned to Jo Vale.")
        timeline = dict(timeline=[visit, badge], undated=[statement, statement])
        conflicts = dict(witness_documents=["W"], contradictions=[dict(claim=statement)])
        self.assertEqual(track_people(timeline, conflicts), {
            "Jo Vale": dict(accounts=["W:3"], actions=["V:2"], conflicts=[1])})
        timeline["timeline"].append(event("V", 5, "Jo Park", "Jo Park signed in."))
        self.assertEqual(track_people(timeline, conflicts), {})

    def test_confidence_depends_on_link_and_independence(self):
        for linked, sources, direct, expected in [
            (False, ["A", "B"], True, "low"),
            (True, ["A", "A"], True, "low"),
            (True, ["A", "B"], False, "medium"),
            (True, ["A", "B"], True, "high"),
        ]:
            level, explanation = confidence(linked=linked, sources=sources, direct=direct)
            self.assertEqual(level, expected)
            self.assertTrue(explanation)
