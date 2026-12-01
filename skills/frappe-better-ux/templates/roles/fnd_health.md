# Role: Foundation: health, notifications and recommendations

Design one engine that tells users what is missing or wrong in {{app}}, in the same words everywhere.

## Inputs

- `{{root}}/map/GAPS.md`
- `{{root}}/notes/foundation/capabilities.md`
- `{{skill_dir}}/templates/contracts/health_catalogue.schema.json` and `{{skill_dir}}/templates/contracts/examples/health_catalogue.example.json`

## Do

1. Write the check catalogue. Each check: `id`, title, why, severity (blocker, warn, info), scope (company, site, user), detection and data source, cost tier (T0-T3), fix link, auto-fix yes/no, snooze rule, audience role, escalation.
2. Cover at least: setup missing, setup inactive, identifier invalid, period or cycle not set, master data without required classification, documents blocked, deadline near or overdue, filed result not recorded, code lists out of date, user lacks role, integration not configured, preview or sandbox mode on, version mismatch. Add checks that fit {{product}}.
3. Design five surfaces with identical wording and one primary fix button each: global desk banner strip, workspace panel, form banner, Notification Log, opt-in digest.
4. Rules: the engine advises and never blocks; severity escalates by date (warn becomes blocker N days before the deadline); show a verdict ("21 of 27 checks pass"), not a score; store `check_id` and `facts`, render text at read time in the viewer language; dedupe by fingerprint, at most one notification per check per day (info: weekly); snooze at most 30 days and ends early if the fingerprint worsens; blockers cannot be dismissed; never a startup modal.
5. Define data model, API signatures, scheduler cadence, cache keys, preview mode (Off, Preview, Live; computes, writes nothing, blocks nothing).
6. Mark every number (14 days, 7 days, 30 days) as OPINION until measured.

## Output

- Note `{{root}}/notes/foundation/health.md` with tables: **Check catalogue**, **Surfaces**, **Data model**, **API**, **Throttling and dismissal**. Contract data in `{{root}}/contracts/health_catalogue.json` (must validate against the schema). Mock-ups of banner, panel and a notification.

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
