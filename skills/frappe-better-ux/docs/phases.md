# Phases in detail

`SKILL.md` has the commands. This page has the reasoning, the artefact
formats and the seven foundation contracts.

## Status words

Use one vocabulary in every table:

| Status | Meaning |
|---|---|
| built | exists and works in the repo |
| partly | ONE row that has a built half and a missing half (say which in notes) |
| doc-only | described in a runbook or step outside the app |
| mock-only | a mock-up exists, no code |
| planned | only in plan documents |

"Built" never means "exists in a document". A recount after a reviewer caught
runbook steps counted as screens dropped a count from 43 to 36.

## Phase 1. Discovery output

`discovery.<ver>.json` is sorted by key and by name. It lists, per app and
module: doctypes (fields with fieldname, fieldtype, options, reqd, hidden,
depends_on, in_list_view), doctype properties (`issingle`, `is_submittable`,
`istable`, `autoname`, `title_field`), custom fields and property setters the
app adds to other doctypes, reports (type, ref doctype, filters), workspaces
(content blocks), number cards, charts, pages, web forms, hooks keys and
patches. `capabilities.json` is separate because it describes the framework,
not the app.

## Phase 2. Capture design

Metadata first, pixels second. Field lists come from `frappe.get_meta`. They
are then checked against the rendered form. A field that exists in metadata
but is not rendered must have a reason (hidden, `depends_on`, another tab). A
rendered field that is not in metadata is a bug in the inventory.

One lane per surface family (a doctype and its list and report, a report, a
workspace). Each lane runs on its own and writes only its own files. Lanes
share the same boilerplate and differ only in a three-line scope. The rules
for states are in `docs/rubrics.md`.

## Phase 3. The triage pipeline

1. Enumerate (script): every surface becomes a row with a proposed category.
2. Refine (LLM, low-confidence rows only): fill `purpose`, `why`,
   `primary_user`.
3. Render (script): Markdown from the CSV, with counts recomputed.
4. Challenge (strong model, read-only): six axes in `docs/rubrics.md`.
5. Fix (one agent): apply each finding, or reject it with a one-line reason
   under "Review notes".

Dedupe rules: join built, mock and plan twins into one row (status is the best
honest state); group tiny fields into one "form section" row; merge a field
named twice, with "also"; keep the same concept at two scopes as two rows
that refer to each other.

## Phase 4. The seven foundation contracts

`00_FOUNDATION.md` has these numbered contracts. Every later agent cites them
by number.

| # | Contract | Content |
|---|---|---|
| 1 | Navigation tree | Top-level nodes, order, labels (max 24 characters), icons, roles, default state, badge source |
| 2 | Tokens and components | CSS prefix, variable aliases, the component list with structure, props, a11y, RTL, dark |
| 3 | Health contract | Check record shape, severity, scopes, surfaces, throttle and snooze rules, API signatures |
| 4 | Metrics contract | Metric record shape, cost tiers, cache key and TTL, snapshot and activity doctypes |
| 5 | Delivery | What ships as file (Sidebar, Dock, Workspace, Number Card), what ships as fixture or patch, v16 against v15 |
| 6 | Naming | File names, doctype names, CSS prefix, JS namespace, throwaway prefix |
| 7 | Build tasks | F-01 and up: id, files, depends_on, effort, risk, v15 fallback, acceptance |

## Phase 5. Mock-up gate and coherence

- Shared fixture: one JSON file (for example `mocks/shared/scenario.json`) holds the
  fictional company, the as-of date, due dates, setup progress, and the counts of
  blockers and warnings. Every mock reads it. A review that finds the same number
  differing between two mocks is a blocker, not a nit.
- Shared shell: one partial (`mocks/shared/shell.html`) draws the header, sidebar and
  search. A mock may add content, never its own chrome.
- Shared vocabulary: one glossary row per concept (one name per control and state). A
  second name for the same thing is a defect.
- Controls system: mocks use `templates/frappe/controls.css` and follow
  `references/controls-spec.md`.
- Lint gate: `node scripts/ui_lint.js --mocks <root>/mocks --prefix <prefix>` must exit 0
  (zero errors) before the review phase. Warnings go on the reviewer's list. See
  `docs/ui-lint.md`.

## Phase 5. What each role must not do

- The journeys role does not design screens.
- The layout role does not write copy beyond labels.
- The interaction role does not pick mechanisms.
- The feasibility role does not change the layout. It reports what cannot be
  built and offers the nearest option.
- The mock-up role does not invent features. Every element in a mock-up
  traces to a layout row. It does not invent numbers (they come from the shared
  fixture) or controls (they come from the controls system), and it runs the lint
  on every mock.
- The lead is the only one who resolves conflicts, and it lists the top five
  decisions and the open questions.

## Phase 8. Review lenses

| Lens | Asks |
|---|---|
| Product and UX | Is it clearly better than the benchmark? Are Home and onboarding intuitive? Are notifications helpful, not noisy? Which mock-ups look weak? |
| Framework feasibility | Is each mechanism claim true in the source? What fails on upgrade or uninstall? What does page load cost? Is the fallback realistic? Do two tasks edit one file? |
| Accessibility, RTL, copy, risk | Contrast, focus, keyboard, screen reader; right-to-left layout and strings; dark theme; no unsourced claims in the UI; privacy of logs and snapshots; notification fatigue |

Reviews are read-only and use a stronger model than the workers. Cap each at
about 900 words.

## Build and verify notes

- A build task is done when its acceptance line passes on every bench you
  support.
- Frappe JSON (workspaces, sidebars, number cards) is synced on `bench
  migrate`. Always run it and screenshot the result.
- Custom HTML Blocks are not file-synced. Ship them as fixtures filtered by
  your prefix, or as a patch.
- After a version change, rerun `discover.py probe`. Do not reuse an old
  `capabilities.json`.
