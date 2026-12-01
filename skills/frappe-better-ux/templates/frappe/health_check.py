"""health_check.py - pure health-check evaluation for {{app}}. No database, no frappe import.

Copy to {{app}}/health/engine.py. The caller (a whitelisted method or a scheduler job) gathers FACTS
with cheap queries and passes them in ctx; evaluate() only decides. Because it is pure it is unit-tested
without a site. The engine advises and never blocks a document.

check = {
  "id": "lease_without_start_date", "severity": "warn",            # blocker | warn | info
  "rule": {"fact": "leases_without_start", "op": "gt", "value": 0}, # op: eq ne gt ge lt le empty not_empty in
  "audience": ["Acme User"],                                        # optional; empty = everyone
  "escalate": {"date_fact": "next_run_date", "days_before": 7, "to": "blocker"},   # optional
  "dismissible": true
}
ctx = {"today": "2027-01-28", "facts": {...}, "roles": ["Acme User"],
       "snoozed": {"<check id>": {"until": "2027-02-04", "fingerprint": "ab12..."}}}
A check FAILS when its rule is true (the bad condition holds).
"""
import hashlib
import json
from datetime import date

SEVERITY_RANK = {"info": 0, "warn": 1, "blocker": 2}
_OPS = {
    "eq": lambda a, b: a == b,
    "ne": lambda a, b: a != b,
    "gt": lambda a, b: a is not None and a > b,
    "ge": lambda a, b: a is not None and a >= b,
    "lt": lambda a, b: a is not None and a < b,
    "le": lambda a, b: a is not None and a <= b,
    "empty": lambda a, b: a in (None, "", 0, [], {}),
    "not_empty": lambda a, b: a not in (None, "", 0, [], {}),
    "in": lambda a, b: a in (b or []),
}


def fingerprint(facts: dict) -> str:
    """Stable short hash of the facts; a snooze ends early when it changes for the worse."""
    raw = json.dumps(facts, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _days_between(today: str, other: str):
    return (date.fromisoformat(other[:10]) - date.fromisoformat(today[:10])).days


def evaluate(check: dict, ctx: dict) -> dict:
    """Return {id, status, severity, facts, fingerprint}. status: pass | fail | snoozed | skipped."""
    cid = check["id"]
    base = {"id": cid, "severity": check.get("severity", "info"), "facts": {}, "fingerprint": ""}

    audience = check.get("audience") or []
    roles = ctx.get("roles")
    if audience and roles is not None and not set(audience) & set(roles):
        return dict(base, status="skipped")

    rule = check["rule"]
    facts_all = ctx.get("facts", {})
    value = facts_all.get(rule["fact"])
    if not _OPS[rule["op"]](value, rule.get("value")):
        return dict(base, status="pass")

    facts = {rule["fact"]: value}
    severity = base["severity"]
    esc = check.get("escalate")
    if esc:
        due = facts_all.get(esc["date_fact"])
        if due:
            left = _days_between(ctx["today"], due)
            facts[esc["date_fact"]] = due
            facts["days_left"] = left
            if left <= esc["days_before"] and SEVERITY_RANK[esc["to"]] > SEVERITY_RANK[severity]:
                severity = esc["to"]
    fp = fingerprint(facts)
    out = dict(base, status="fail", severity=severity, facts=facts, fingerprint=fp)

    snooze = (ctx.get("snoozed") or {}).get(cid)
    dismissible = check.get("dismissible", True) and severity != "blocker"
    if snooze and dismissible and snooze.get("until", "") >= ctx["today"][:10] and snooze.get("fingerprint") == fp:
        out["status"] = "snoozed"
    return out


def summarise(results: list) -> dict:
    """Verdict, not score: '21 of 27 checks pass'. Skipped checks are not counted."""
    counted = [r for r in results if r["status"] != "skipped"]
    passed = sum(1 for r in counted if r["status"] == "pass")
    failing = [r for r in counted if r["status"] == "fail"]
    worst = max((r["severity"] for r in failing), key=SEVERITY_RANK.get, default=None)
    return {
        "passed": passed,
        "total": len(counted),
        "worst": worst,
        "verdict": "%d of %d checks pass" % (passed, len(counted)),
        "ready": worst != "blocker",
    }


if __name__ == "__main__":
    demo = {"id": "demo", "severity": "warn", "rule": {"fact": "n", "op": "gt", "value": 0}}
    print(json.dumps(summarise([evaluate(demo, {"today": "2027-01-28", "facts": {"n": 2}})]), sort_keys=True))
