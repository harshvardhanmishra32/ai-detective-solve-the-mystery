import unittest
from types import SimpleNamespace

from scope_checks import check_scope, incompatible, simultaneous_ids


class ScopeTests(unittest.TestCase):
    def test_disputed_line_cannot_establish_either_permission_decision(self):
        index = SimpleNamespace(passages={"W:5": SimpleNamespace(text="Dial adjustment approved.")})
        finding = dict(action="X:2", facts={}, fact_refs={})
        conflicts = {"contradictions": [{"claim": dict(document_id="W", line_start=5)}]}
        for value in (True, False):
            decision = dict(authorized=value, decision_ref="W:5", refs=["W:5"])
            check_scope(finding, decision, conflicts, {"timeline": []}, index, "Who adjusted the dial?", [])
            self.assertIsNone(decision["authorized"])

    def test_compare_only_similar_identifiers(self):
        self.assertTrue(incompatible({"id-84"}, {"id-4"}))
        self.assertFalse(incompatible({"id-84"}, {"id-84", "id-4"}))
        self.assertFalse(incompatible({"ab-84", "222"}, {"id-4", "333"}))

    def test_grant_for_a_different_item_in_same_batch(self):
        index = SimpleNamespace(passages={
            "L:1": SimpleNamespace(text="Approved AX-55 for plain packages."),
            "L:2": SimpleNamespace(text="No approvals for fragile packages.")})
        finding = dict(action="X:2", facts={}, fact_refs={})
        for kind, expected in [("fragile", None), ("plain", True)]:
            decision = dict(authorized=True, decision_ref="L:1", refs=["L:1", "L:2"])
            check_scope(finding, decision, {"contradictions": []}, {"timeline": []}, index,
                        f"Was AX-55 authorized for {kind} packages?", [])
            self.assertIs(decision["authorized"], expected)

    def test_withhold_conflicting_detail_and_grant(self):
        index = SimpleNamespace(passages={"L:1": SimpleNamespace(text="Approved for BX-15")})
        finding = dict(action="X:2", facts={"code": "BX-15", "changed": True, "place": "hall"},
                       fact_refs={"code": "L:1", "changed": "W:5", "place": "X:2"})
        decision = dict(authorized=True, decision_ref="L:1", refs=["L:1"])
        issue = {"contradictions": [{"claim": dict(document_id="W", line_start=5)}]}
        event = dict(when="2026-06-12T11:22:33+02:00", precision="stated",
                     exact_quote="11:22:33 Device BX-12 in hall", document_id="X", line_start=2)
        check_scope(finding, decision, issue, {"timeline": [event]}, index, "Who?", [])
        self.assertEqual(finding["facts"], {"place": "hall"})
        self.assertEqual(finding["fact_refs"], {"place": "X:2"})
        self.assertIsNone(decision["authorized"])

    def test_clock_join_uses_same_instant_and_excludes_approximate_time(self):
        def row(doc, time, serial, precision="stated"):
            return dict(when=f"2026-07-02T{time}", precision=precision,
                        exact_quote=f"{time[:8]} operator adjusted {serial}", document_id=doc, line_start=1)

        rows = [row("M", "10:12:13+02:00", "AB-51"),
                row("N", "08:12:13+00:00", "CD-09"),
                row("P", "08:12:13+00:00", "CD-10", "approximate"),
                row("Q", "10:12:13+00:00", "CD-11")]
        self.assertEqual(simultaneous_ids(rows, "M:1"), {"ab-51", "cd-09"})
