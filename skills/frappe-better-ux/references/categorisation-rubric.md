# Categorisation rubric: from raw screens to a screen map

How to turn a long list of doctypes, reports, buttons and dialogs into a short list grouped
by the way people work. The method comes from the case study, where 274 raw items became 93
rows in six categories. Most of it is deterministic (rules R01 to R14). The LLM refines only
what the rules cannot decide.

## 1. Pipeline

| Step | Who | Output |
|---|---|---|
| Enumerate | many cheap parallel lanes, one slice of files each, strict item schema | raw items (JSON) |
| Rules | `triage.py` applies R01 to R14 to the discovery JSON | CSV with `rule_id`, `confidence` |
| Refine | LLM, only rows with confidence below high; writes `purpose`, `why`, `primary_user` | CSV rows complete |
| Decide | one synthesiser sees all rows at once, joins twins, resolves conflicts | final CSV |
| Challenge | a different, stronger model, read-only, 700 words max | list of "row, issue, fix" |
| Edit | one fixer applies fixes; a rejection needs a one-line reason | final CSV and rendered MD |

Rule: **who enumerates, who decides, who challenges, who edits** are four different jobs.
Do not let one agent do two of them on the same data.

The CSV is the single source. The Markdown is rendered from it and the counts are recomputed
by script. In the case study the typed Markdown and the CSV drifted (96 rows vs 93) until
this rule was adopted.

## 2. Item schema (required fields)

`id, name, kind, status, where, purpose, primary_user, frequency, category, why`, plus
`also_used_in`, `rule_id`, `confidence`, `reachable_from_workspace`, `lane`, `notes`.

| Field | Allowed values |
|---|---|
| `category` | the categories in `fbux.yaml` (default six, section 3) |
| `status` | `built`, `partly`, `doc-only`, `mock-only`, `planned` |
| `frequency` | `once`, `yearly`, `on-event`, `monthly/quarterly`, `daily`, `per-document`, `never (automatic)` |
| `kind` | doctype, child table, report, workspace, form section, field, button, dialog, indicator, print format, dashboard, list view, background job, install/migrate step, CLI command, runbook, decision, user flow |

`why` is one sentence that justifies the category. It forces the agent to think.

### Status vocabulary

| Status | Meaning |
|---|---|
| built | exists and works in the repo |
| partly | ONE row has a built half and an unbuilt half; say which in `notes` |
| doc-only | a runbook or step outside the product (do not count as built) |
| mock-only | a mock or prototype exists |
| planned | only in plan documents |

"Built" is about the product surface, never "exists in a document". If the built half has its
own row, the other row is mock-only or planned, not "partly". A dead flag does not downgrade a
working doctype: say so in notes.

## 3. The six categories (ask in order, first "yes" wins)

| Category | Question | Frequency | Typical user | Metadata signal |
|---|---|---|---|---|
| Onboarding | Done once per company or record to make the app usable, or master data set at creation? | once, on event | owner, admin | Single doctype or profile, master doctypes (Item, Party, Address), readiness check |
| Day-to-day | Touched while creating or correcting a transaction, or clearing an exception queue? | per document, daily | operator | submittable doctypes, custom fields on them, form buttons, list filters |
| Period close | Runs on an outside calendar (month, quarter, year, regulator) with prepare, review, finish steps? | monthly, quarterly | lead, adviser | script or query reports with period filters, lock or closing doctypes |
| Insight | Read-only, for decision or health, not for doing a task? | daily glance | owner, lead | dashboards, number cards, charts |
| Configuration | Changes behaviour later and rarely? | yearly, on event | admin, lead | Settings and Single doctypes, code lists, roles, switches |
| Admin tools | Rare, risky, for few people (install, repair, validate, audit, dev)? | on event | developer, admin | bulk methods, patches, CLI, back-fill dialogs |

The set is a starting point. Drop what the app does not have (an app with no calendar has no
"Period close"). Rename through `*_label`. Add a custom category with an id, a question and a
frequency; it goes before Admin tools. Fewer is better: keep what a real user mental model
needs.

### Tie-breakers

1. Category is where the user **does** the work (enters), not where the result is read.
2. Primary user is who does it most often, not who is allowed.
3. Master data beats transaction. Item, Party, Address tabs are Onboarding with "also
   Configuration", not Day-to-day. Per document means a transaction doctype.
4. Repair and bulk-fix beats Day-to-day: Admin tools.
5. A form that is both setup and settings is Onboarding with `also_used_in: Configuration`.
6. Insight is a screen kind, not a way of reading a report. If the category is nearly empty,
   say so. Do not invent screens to fill it.

## 4. Deterministic rules (triage.py)

Each rule fires on metadata and writes `rule_id` and `confidence`. The LLM edits only
low-confidence rows.

| Rule | Signal | Category | Confidence |
|---|---|---|---|
| R01 | DocType `issingle=1`, module = app | Configuration | high |
| R02 | non-single, not submittable, not custom, few fields, name has Settings/Profile/Setup, one record per company | Onboarding | medium |
| R03 | doctype with only Link/Data fields, autoname by field, name has Type/Category/Reason/Code (a code list) | Configuration | high |
| R04 | master doctype (Item, Customer, Supplier, Address, tax template) the app only adds Custom Fields to | Onboarding, also Configuration | medium |
| R05 | submittable doctype, or a child of one, with app custom fields | Day-to-day | high |
| R06 | Script or Query Report with a from/to/period/fiscal filter | Period close | medium |
| R07 | report with no period filter, or a Report Builder report | Insight | low |
| R08 | Number Card, Dashboard Chart, Dashboard, summary indicators | Insight | high |
| R09 | whitelisted method or button named backfill, repair, fix, migrate, import, validate, test, reset; patches; install.py; CLI | Admin tools | high |
| R10 | doctype with System Manager-only permission, or only a read role | Admin tools or Configuration | low |
| R11 | `doc_events` validate or before_submit handlers | Day-to-day (automatic flow) | medium |
| R12 | workspace shortcut order: first three = primary; under a Settings header = Configuration; in no workspace = flag "unreachable" | modifier | medium |
| R13 | Custom Field with `module` = app: group by target doctype | per R04 or R05 | high |
| R14 | `scheduler_events` empty while a deadline concept exists | emit a GAP row | n/a |

Frequency heuristic: single doctype or one-per-company = once; submittable = per document;
report with period filter = monthly or quarterly; patch or CLI = on event. Persona heuristic
from permission tables: write plus submit = operator; read-only role = auditor; System
Manager only = admin. Map persona names per app. Never assume "accountant".

## 5. Dedupe rules

1. Join built, mock and plan twins into one row. Status is the best honest state. Keep all
   references in `where`.
2. Group tiny fields into one "form section" row.
3. Theme or RTL variants of a mock are one row.
4. The same field or form named twice merges, with `also_used_in`.
5. The same concept at two scopes (site-wide readiness vs per-document warning) is two rows
   that name each other.
6. For reports: one row per distinct screen state or action.

## 6. Mechanical checks (run before any LLM review)

- Every workspace shortcut resolves to an existing target.
- Every built surface in the discovery JSON appears in the map (set difference of doctype,
  report, page lists vs the `where` column). `coverage.py map` does this.
- Every row has all required columns.
- Counts are recomputed from the CSV, never typed.
- Every row reachable from a workspace is marked `reachable_from_workspace: y`; the rest are
  GAP candidates.

## 7. Rendered document skeleton (SCREEN_MAP.md)

1. Legend: status, kind, id prefixes.
2. "When you need to ... go to ..." table, about 10 lines. Users look up by intent, not by
   category.
3. Categories: who, when, how often; note which categories were added or dropped and why.
4. One table per category.
5. Counts: category by status.
6. Review notes: corrections adapted or rejected, with reasons.

Companion GAPS.md: gaps ranked by risk first, then cost to fix; "other gaps and surprises";
journeys per persona with "Built path" first and "Coming" second.

## 8. Gap taxonomy (checklist for the GAPS file)

| Gap | Question to ask |
|---|---|
| Stored state missing | Is the main output (a return, a run, a report) saved, locked and audited anywhere? |
| Data integrity | Do edits rewrite history? Is there an effective date? |
| Workspace not a hub | Does the workspace hold only shortcuts, with no counts, due dates or health? |
| No reminders | Is there a deadline concept but no scheduled job? |
| Onboarding without guide | Is setup a long form with no checklist or wizard? |
| Insight empty | Does the app show no number anywhere? |
| Unbuilt integration screens | Does a plan promise screens that do not exist? |
| Stock duplicate | Does a core report or feature confuse users next to yours? |
| Unreachable | Is a surface reachable only through menus or a core form? |
| Inert field | Does a field change nothing? |
| No owner | Is a task done on paper or in a sheet? |
| Docs disagree with code | Code wins. List the difference. |

## 9. Review axes (for the challenger)

Mental model fit; mis-categorised or missing rows (grep the repo for doctype folders,
reports, workspace shortcuts, custom fields, JS buttons, patches, hooks); status honesty;
duplicates; journeys and gaps; readability. Output: "row or section, issue, fix". Max 700
words.

## 10. Example (fictional "Acme Rent" app)

| Item | Category | Rule |
|---|---|---|
| Lease (submittable) | Day-to-day | R05 |
| Landlord Settings (single) | Configuration | R01 |
| Lease Template (code list) | Configuration | R03 |
| Month-end Rent Run (report with period filter) | Period close | R06 |
| "Fix orphan schedules" button | Admin tools | R09 |
| Rent due (number card) | Insight | R08 |
