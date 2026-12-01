"""test_health_check.py - unit tests for health_check.py of {{app}}. Pure unittest, no site needed.
Copy next to the engine as {{app}}/health/test_engine.py and fix the import line."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import health_check as hc  # noqa: E402  (in your app: from {{app}}.health import engine as hc)

CHECK = {"id": "c1", "severity": "warn", "rule": {"fact": "n", "op": "gt", "value": 0},
         "escalate": {"date_fact": "due", "days_before": 7, "to": "blocker"}, "audience": ["Acme User"]}


def ctx(**kw):
    base = {"today": "2027-01-20", "facts": {"n": 3, "due": "2027-02-28"}, "roles": ["Acme User"]}
    base.update(kw)
    return base


class TestEvaluate(unittest.TestCase):
    def test_pass_when_rule_false(self):
        self.assertEqual(hc.evaluate(CHECK, ctx(facts={"n": 0}))["status"], "pass")

    def test_fail_keeps_severity_far_from_due(self):
        r = hc.evaluate(CHECK, ctx())
        self.assertEqual((r["status"], r["severity"]), ("fail", "warn"))

    def test_escalates_near_due_date(self):
        r = hc.evaluate(CHECK, ctx(today="2027-02-24"))
        self.assertEqual(r["severity"], "blocker")
        self.assertEqual(r["facts"]["days_left"], 4)

    def test_skipped_without_audience_role(self):
        self.assertEqual(hc.evaluate(CHECK, ctx(roles=["Guest"]))["status"], "skipped")

    def test_snooze_holds_until_fingerprint_changes(self):
        first = hc.evaluate(CHECK, ctx())
        snoozed = {"c1": {"until": "2027-02-01", "fingerprint": first["fingerprint"]}}
        self.assertEqual(hc.evaluate(CHECK, ctx(snoozed=snoozed))["status"], "snoozed")
        worse = hc.evaluate(CHECK, ctx(snoozed=snoozed, facts={"n": 9, "due": "2027-02-28"}))
        self.assertEqual(worse["status"], "fail")

    def test_blocker_cannot_be_snoozed(self):
        near = hc.evaluate(CHECK, ctx(today="2027-02-24"))
        snoozed = {"c1": {"until": "2027-03-30", "fingerprint": near["fingerprint"]}}
        self.assertEqual(hc.evaluate(CHECK, ctx(today="2027-02-24", snoozed=snoozed))["status"], "fail")

    def test_summary_verdict(self):
        results = [hc.evaluate(CHECK, ctx()), hc.evaluate(CHECK, ctx(facts={"n": 0}))]
        s = hc.summarise(results)
        self.assertEqual((s["verdict"], s["ready"], s["worst"]), ("1 of 2 checks pass", True, "warn"))

    def test_same_input_same_fingerprint(self):
        self.assertEqual(hc.fingerprint({"a": 1, "b": 2}), hc.fingerprint({"b": 2, "a": 1}))


if __name__ == "__main__":
    unittest.main()
