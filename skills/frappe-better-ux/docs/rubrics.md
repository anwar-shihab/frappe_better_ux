# Rubrics

Rules the LLM must follow where it judges. Scripts use the same tables as data.

## Categories (ask in order, first yes wins)

| Category | Question | Frequency | Typical persona | Metadata signal |
|---|---|---|---|---|
| onboarding | Done once per company or record to make the app usable, or master data set at creation? | once, on event | owner, admin | profile or settings doctype, master doctypes the app extends, setup checklist |
| day_to_day | Touched while creating or correcting a transaction, or clearing an exception queue? | per document, daily | operator | submittable doctypes, custom fields on them, form buttons, list filters |
| cycle_close | Runs on an external calendar and has prepare, review, finish steps? | monthly, quarterly, yearly | lead, adviser | script reports with period filters, lock doctypes, checklists |
| insight | Read-only, for decision or health, not for doing a task? | daily glance to periodic | owner | dashboards, number cards, charts |
| configuration | Changes behaviour later and rarely? | yearly, on event | admin | single doctypes, code lists, roles, switches |
| admin_tools | Rare, risky, for few people? | on event | developer, admin, auditor | bulk or repair methods, patches, back-fill dialogs |

The set is a candidate list. Drop any category that has no real user need
(`cycle_close` for an app with no calendar). Rename with `cycle_label`. Add a
custom category with `{id, question, frequency}`; it sorts before
`admin_tools`. If a category is nearly empty, say so. Do not invent screens.

Tie-breakers:

1. Primary category is where the user WORKS. The other goes in
   `also_used_in`.
2. Master data beats transaction: an Item tab is onboarding, not day-to-day.
3. Repair and bulk fix beats day_to_day: it is admin_tools.
4. A form that is both setup and settings is onboarding, "also configuration".
5. Primary user is who does it most often, not who is allowed.
6. Category is where the work is entered, not where the result is read.

## Deterministic rules R01 to R14

| Rule | Signal | Proposed | Confidence |
|---|---|---|---|
| R01 | DocType `issingle=1`, module is the app | configuration | high |
| R02 | Non-single, not submittable, not custom, few fields, name has Settings, Profile or Setup, one record per company | onboarding | medium |
| R03 | Doctype with only Link or Data fields, autoname by field code or name, named Type, Category, Reason or Code | configuration | high |
| R04 | Master doctype (Item, Customer, Supplier, Address) that the app only adds custom fields to | onboarding, also configuration | medium |
| R05 | Submittable doctype, or child of one, with app custom fields | day_to_day | high |
| R06 | Script or query report with a from, to, period or fiscal filter | cycle_close | medium |
| R07 | Report with no period filter, or a report-builder report | insight | low |
| R08 | Number Card, Dashboard Chart, Dashboard, summary indicators | insight | high |
| R09 | Whitelisted method or button whose name has backfill, repair, fix, migrate, import, validate, test, reset; patches; install code; CLI | admin_tools | high |
| R10 | Doctype whose only permitted role is System Manager, or only a read role | admin_tools or configuration | low |
| R11 | doc_events on validate or before_submit | day_to_day (automatic flow) | medium |
| R12 | Workspace shortcut order: first three are primary; shortcuts under a Settings or Setup header are configuration; absence from every workspace sets `reachable_from_workspace` to n | modifier | medium |
| R13 | Custom Field with module of the app: group by target doctype | by R04 or R05 | high |
| R14 | Empty `scheduler_events` while a deadline concept exists | emit a GAP row | n/a |

### Extra rules X00 to X10 (surfaces the R-rules do not cover)

`triage.py --list-rules` prints R and X rules as JSON. The X rules are the same data
as the table below.

| Rule | Signal | Proposed | Confidence |
|---|---|---|---|
| X00 | Fallback: an app doctype or a group of form buttons that no other rule matched | day_to_day | low (the LLM decides) |
| X01 | `scheduler_events` entry (background job) | admin_tools | low |
| X02 | Workspace: has number cards, charts or custom blocks, else a plain shortcut list | insight, else day_to_day | medium, low |
| X03 | Custom HTML Block | insight | low |
| X05 | Module Onboarding (high), Form Tour (medium) | onboarding | high, medium |
| X06 | Workflow | day_to_day | medium |
| X07 | Notification | day_to_day | low |
| X08 | Print Format | day_to_day | medium |
| X09 | Web Form | day_to_day | low |
| X10 | Desk Page not matched by R09 | day_to_day | low |

Buttons are an attribute of their form, not screens of their own. Ordinary form buttons
become ONE row per doctype ("Buttons on <DocType>", labels in `notes`). Only buttons
named like an admin action (R09) keep a row each. The `needs_llm_by_lane` count in
the `triage.py` summary tells you how many rows each refinement agent gets: send one
agent per lane, never one agent per row.

Frequency hint: single doctype or one record per company means once;
submittable means per document; period filter means monthly or quarterly;
patch or CLI means on event. Map personas from role permissions: write plus
submit is operator, read-only is auditor, System Manager only is admin. Persona
names are per app, never assume "accountant".

## CSV columns

`id,category,also_used_in,name,kind,status,primary_user,frequency,where,purpose,why,rule_id,confidence,reachable_from_workspace,lane,notes`

Frequency values: `once`, `yearly`, `on-event`, `monthly/quarterly`, `daily`,
`per-document`, `never (automatic)`.

## Review axes for the screen map

1. Mental model: would a user look for this screen here?
2. Mis-categorised or missing rows (grep the repo for doctype folders,
   reports, shortcuts, custom fields, buttons, patches, hooks).
3. Status honesty (the `built`, `doc-only` test).
4. Duplicates and twins.
5. Journeys and gaps: top five screens per persona, built path first.
6. Readability.

## Gap taxonomy

Check for each: stored state missing (no record or lock of the main output);
data integrity (edits rewrite history); workspace is not a hub (shortcuts
only); no reminders or scheduled jobs; onboarding without a checklist;
insight empty; unbuilt integration screens; duplicate of a stock feature;
surface reachable only through core forms; inert fields; no owner; documents
disagree with code (code wins). Rank by risk first, then cost to fix.

## Capture states

| Surface kind | One screenshot for each |
|---|---|
| form | new; filled; saved; error (required missing); each tab; each collapsed section opened; each `depends_on` branch; submitted and cancelled when submittable; each dialog and menu |
| list | default; filtered by the app's field; filter picker; report view with Pick Columns; empty |
| report | initial; each filter set; empty period; error filters; refreshed; Tools menu; export dialog |
| workspace and sidebar | per role: full page, each shortcut target, refused target, breadcrumbs, narrow width |
| global | permission denied; missing prerequisite; right-to-left; dark; long text |

Always include "an existing record where the app's field is unset". It
exposes gaps. Use `reveal(fieldname)` to open a tab or section before a shot
and use `cur_frm` through `page.evaluate` instead of fragile clicks.

## Navigation rules

- Top-level nodes map 1:1 to categories, not to personas. Personas are served
  by landing page and Home content.
- At most 7 top-level sections, about 12 blocks per workspace, labels up to 24
  characters, sentence case.
- Order follows the work cycle: Home, set up, daily, close, insight, tune.
  Settings last. Rare sections start collapsed. A setup section hides at 100%.
- Icons on sections only, leaf rows none. Check every icon name against the
  sprite with a script. Reject icons that flip meaning in right-to-left, clash
  with core icons, or mislead.
- Each hub owns its numbers. Do not repeat a card across workspaces. Every hub
  starts with a header and ends with "Back to Home".
- Core doctypes appear only as filtered rows ("Invoices to fix"). Never rename
  them. Hide rows for unbuilt features.
- Counts: the core sidebar item has no badge field. One small JS file makes ONE
  cached call (60 seconds) and adds pills. Amber means needs action, blue means
  progress, red dot means blocking. Zero shows no pill. Failure shows nothing.

## Home and numbers

- Hero banner while setup is incomplete. Deadline card coloured by days left.
  About four number cards, one chart, one activity timeline.
- Zero is a result ("All clear"). Null is "No data yet".
- A card says what to do ("7 invoices need a category") and links to the
  filtered list.
- Use a native number card or chart when one colour suffices and data is
  stored. Use a Custom HTML tile when you need red, amber, green or a
  deadline.
- A 7, 10 or 30 day view is a Custom HTML block with a segmented control.

## Health and notifications

- One engine, one catalogue, five surfaces: desk banner, workspace panel, form
  banner, Notification Log, opt-in digest. Same wording, one fix button.
- The engine advises. It never blocks a document.
- Severity: blocker (output wrong until fixed), warn (likely error), info
  (improvement). A warn can escalate to blocker N days before a deadline.
- Show a verdict, not a score: "21 of 27 checks pass".
- Store `check_id` and `facts`. Render the sentence when read, in the viewer's
  language.
- Throttle: one notification per check per day, info weekly, three or more new
  fold into one. A snooze ends early if the fingerprint worsens. A blocker
  cannot be dismissed. A warn dismissal needs a reason.
- Tiers: T0 one indexed query, T1 pure Python, T2 work per line (nightly only),
  T3 read of a stored snapshot. A page never runs T2.
- Thresholds in the catalogue are OPINION until measured on seeded data.

## Copy and voice

- Calm, second person, sentence case, verb-first buttons. No exclamation marks
  or emoji.
- Error: what (about 6 words), why (one sentence), what to do (a button).
- Warning names the consequence. Empty state says what the area shows and
  gives one action.
- Fix formats once: money, dates, periods, durations.
- No internal ids in user strings.
- Right-to-left: mark Arabic drafts "for review", wrap Latin tokens in `<bdi>`,
  keep labels short.

## Components and theming

- Use framework CSS variables only. Alias them once on a root class
  (`--<prefix>-*`) so one edit re-themes everything. Keep fallback names for
  the previous major version.
- Logical CSS properties only (`margin-inline-start`). Use `textContent`, not
  `innerHTML`. Tones: ok, warn, bad, info. Colour is never the only signal.
  Turn motion off under reduced-motion.
- A Custom HTML Block renders in a shadow root. Page CSS does not reach it. A
  build step pastes one CSS and JS source into every block, and a test checks
  the copies match.
