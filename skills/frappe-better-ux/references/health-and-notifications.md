# Health checks, banners and notifications

A pattern for telling users "something needs you" without nagging, blocking or slowing the
desk. It is a design pattern (H: designed and mocked in the case study, not yet shipped).
Frappe APIs named here are V (16.61.0) unless marked H. Paths are relative to `frappe/frappe/`.

## 1. Principles

1. **One catalogue, one engine, five surfaces.** The same check, the same wording, one fix
   button, shown in: a desk banner strip, a workspace panel, a form banner, the Notification
   Log, and an opt-in email digest.
2. **The engine advises. It never blocks a document.** A rule that must stop a save lives in
   a normal validator, not in the engine.
3. **A verdict, not a score.** "21 of 27 checks pass. Not ready to file." A percent is
   arbitrary and can be gamed.
4. **Silent states become visible.** An "active" switch that is off, a missing profile, a
   missing scheduler job: each is a check.
5. **No modal for a nag.** A strip on top of the page. Closing it hides it until tomorrow.
6. **Every threshold is OPINION** until the domain owner confirms it. Say so in the catalogue.

## 2. Check catalogue (the one data file)

One row per check. Keep it as JSON or a Python list. Use stable ids.

| Column | Meaning |
|---|---|
| `id` | stable, kebab-case, never reused |
| `title`, `detail` | translatable templates with `{0}` slots (never the finished sentence) |
| `severity` | `blocker` (output is wrong until fixed), `warn` (likely error), `info` (improvement) |
| `scope` | company, site, document |
| `area` | setup, data quality, deadline, integration, mode |
| `detection` | how it is computed (query, pure function) |
| `cost_tier` | T0, T1, T2, T3 (see `metrics-and-cost-tiers.md`) |
| `fix` | `{label, route, route_options}` or `{method, confirm}` |
| `dismiss_mode` | `none` (blockers), `snooze`, `acknowledge`, `dismiss_with_reason` |
| `audience` | roles that see it |
| `escalates` | optional: `{"to": "blocker", "days_before_due": 7}` |

The template `templates/frappe/health_check.py` has a pure `evaluate(check, ctx)`.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Result:
    status: str          # "pass" | "fail" | "n/a" | "error"
    severity: str
    count: int = 0
    facts: dict | None = None

def evaluate(check: dict, ctx: dict) -> Result:
    """Pure: takes plain dicts, touches no database. Test it without a bench."""
    missing = ctx.get("lines_missing_category", 0)
    if ctx.get("is_active") is False:
        return Result("n/a", check["severity"])
    if missing:
        return Result("fail", check["severity"], missing, {"missing": missing})
    return Result("pass", check["severity"])
```

## 3. Architecture

```text
doc_events (INCR a revision counter only, no compute)
  -> get_checks(): serve cache if (revision, age < 15 min) match
       else recompute T0/T1 inline, read T2/T3 from the snapshot
       stale snapshot -> enqueue refresh, return stale: true
nightly cron: evaluate all scopes after the snapshot job; write findings only on change
date checks (due soon, overdue): pure, always computed at read time
```

- Never run a T2 check on a page load.
- Write a finding row only when status or counts change (about 10 writes a day, not one per
  save).
- Store `check_id` + `facts`. Render the sentence at read time with `_()` in the viewer's
  language and `formatdate`/`fmt_money` for values.

## 4. Data model (rename for your app)

| Doctype | Key fields |
|---|---|
| Health Finding | scope, check_id, subject_key, status (Pass, Fail, Not applicable, Error), severity, count, fingerprint, facts (JSON), first_seen, last_changed, last_notified, notified_fingerprint |
| Health Dismissal | scope, check_id, subject_key, user (blank = everyone), mode (Snooze, Acknowledge, Dismiss), until, fingerprint, reason |
| Health Settings (Single) | digest_enabled, digest_weekday, notify_roles, max_snooze_days (30), info_renotify_days (7) |

Start every new field in your project's own registry or schema file if it has one (read
the project rules first).

## 5. API (all type-annotated, permission-checked on entry)

| Signature | Rule |
|---|---|
| `get_checks(scope=None, surface=None, include_passed=0) -> dict` | `{as_of, stale, mode, verdict, counts{blocker,warn,info,passed,total}, checks[...]}` |
| `run(scope=None, check_ids=None, force=0) -> dict` | manager only; 1 run per 60 s per scope |
| `dismiss(scope, check_id, mode="snooze", days=7, subject=None, reason=None) -> dict` | blockers refuse; warn snooze up to 30 days; info anyone |
| `restore(scope, check_id, subject=None) -> dict` | removes the dismissal |
| `apply_fix(scope, check_id, confirm=0) -> dict` | only checks flagged auto-fix; logged |
| `get_banner() -> dict` | boot-sized: counts, top item, days to due; reads cache only |

Every entry point calls one shared permission check (company or scope access). Test each as a
role-less user and as Guest: reports and APIs that skip it leak data.

## 6. Surfaces and their rules

| Surface | Rule |
|---|---|
| Desk banner strip | Only for roles that can act, only when a blocker exists, or a warning near the deadline (14 days). One strip, never a modal. Close hides until tomorrow (localStorage, cosmetic). Not core: add one `app_include_js` file that reads `frappe.boot.<key>` (fill it from `extend_bootinfo`, `hooks.py:573` shows the hook). |
| Workspace panel | Custom HTML Block: verdict, rows with one action each, snooze menu, "Run checks now", collapsed "21 checks passed". |
| Form banner | Checks for that doctype, worst first, two shown, the rest in a list. Use `frappe.ui.alert` on v16, `frm.set_intro` on v15. |
| Notification Log | Type Alert. One entry when a check appears or gets worse. At most 1 per check per day (info: 7 days). Three or more new items fold into one entry. |
| Email digest | Opt-in, weekly, `frappe.sendmail`, top 5 items and one button. |
| Sidebar dot | Same `get_banner` call as the sidebar counts (one request). |

Notification API: `enqueue_create_notification(users, doc, dedupe_on=[...])` skips creating a
duplicate for a recipient (`desk/doctype/notification_log/notification_log.py:131-150`). It
exists on v16 only. On v15 write your own dedupe from the fingerprint.

## 7. Dedupe, throttle, dismiss

- **Fingerprint** = hash of the facts that matter (count bucket, subject ids). A notification
  is sent only when the fingerprint changes and the throttle allows.
- **Snooze** ends early when the fingerprint worsens (more lines, a new subject) or when date
  escalation turns the check into a blocker.
- **Blockers cannot be dismissed.** A warn dismissal needs a reason (managers only).
- **Acknowledge** holds until the fact it acknowledges changes.
- Each dismissal writes an activity row. Nothing is deleted.

## 8. Preview mode (optional, for apps that change documents)

Three honest states instead of one silent switch: Off, Preview, Live.

- In Preview the engine computes and writes nothing and blocks nothing. Each save adds a
  counter: "would have set 12 lines, would have blocked 1".
- A persistent flask pill sits in the page head and the form sidebar.
- "Switch to Live" is gated on zero blockers.
- Risk: a report must carry "Preview: values not written" so nobody files from empty data.

## 9. Activity views (7, 10, 30 days)

A native chart cannot offer "last 10 days". Use a Custom HTML Block with a segmented
radiogroup, four stat tiles, a per-day bar chart and a filterable list. Back it with an
append-only activity doctype. Retention: 180 days by default, longer where a legal rule says
so (cite the rule id in docs, never in the UI). Engine decisions are daily totals from a
cache hash, never one row per document.

## 10. Wording

- Say the consequence: "3 invoices have no category. They are left out of your return."
- One verb button: "Fix them".
- No internal ids in user text. No claim or rule ids.
- Error = what (6 words) / why (one sentence) / what to do (button).

## 11. Checks to test

- `evaluate` for each check: pass, fail, n/a, error.
- Date escalation at the day boundary.
- Throttle: second event on the same day makes no new notification.
- Dismiss: blocker refuses; snooze ends when the fingerprint worsens.
- Banner: guest and unrelated role see nothing; failure of the call shows nothing.
