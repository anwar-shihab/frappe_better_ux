---
name: frappe-better-ux
description: >-
  Turn a Frappe desk app into a product-like UX: inventory and screenshot every
  screen, group screens by how users work, verify what the Frappe version offers,
  design home and hub workspaces, sidebar, dock, cards, charts, guided setup and
  health banners with parallel agent swarms, then build and verify in waves. Use
  when asked to redesign, modernise, audit or "make 10x better" the desk UI,
  workspaces, sidebar or navigation of a Frappe or ERPNext app (v16, v15 fallback).
---

# Frappe Better UX

## 1. The deliverable

Take a Frappe desk app that has forms, reports and a few shortcuts. Produce a
product-like desk experience: a Home workspace, one hub workspace per kind of
work, a sidebar and dock with icons, number cards and charts that answer real
questions, a guided setup, health banners, and activity views. You deliver
this in two parts. Part A is a verified design: a screen map, a foundation
document, one plan per category, mock-ups and a build-wave plan. Part B is the
built result with before/after screenshots. Stop after Part A unless the user
says to build.

The method has four rules:

1. Facts come from scripts. Judgement comes from the LLM, and only where a
   rubric asks for it, with a `why` on every row.
2. Look at real screens and read the real framework source before you design.
   Never design from memory of what Frappe can do.
3. Four roles: many cheap workers enumerate, one synthesiser decides, one
   stronger read-only reviewer challenges, one fixer edits.
4. Work is gated by marker files, not by workflow phases.

## 2. Before you start

You need:

- A running bench for the target version, with a site that has the app
  installed and fictional seed data. A second bench for the fallback version
  is optional.
- Python 3.10+ and PyYAML (orchestrator side only). Node 18+ and Playwright,
  found through `NODE_PATH`. No `npm install` in the skill.
- The app source on disk, and any project rules file (`AGENTS.md`,
  `CLAUDE.md`).

Do these steps in order:

1. Copy `templates/config/fbux.example.yaml` to `fbux.yaml` and edit it. Every
   key is explained in `docs/config.md`.
2. Export the login password: `export FBUX_PASSWORD=...` (the config names the
   variable, never the value).
3. Run the check:

```bash
python3 scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json
```

Exit 0 prints the resolved config as sorted JSON. Exit 2 means a config
error. Fix it before you continue.

Working directory: run every command from the project folder, the folder that
holds `fbux.yaml` and `fbux.resolved.json`. `root` in the config is made
absolute from that folder (default `./fbux-work`). Scripts that take
`--resolved fbux.resolved.json` find their inputs and outputs under `<root>`
themselves. Where a command names a path, write it as `<root>/...`. The skill's
own scripts are `<skill>/scripts/...`; the examples below shorten that to
`scripts/...`.

Intake with the owner (ask before you run anything, 5 questions, 10 minutes):
who are the personas (roles that open the desk), what are the 3 to 6 buckets of
work in their words, which screens are the daily ones, what would make the app
feel "10x better" to them, and what must not change (core doctypes, names).
Write the answers into `CONTEXT.md` (`project_rules`, `personas`). Do not guess
them from code.

If Playwright is missing, do metadata-only work and register manual
screenshots (see `docs/adapting.md`). If there is no second bench, skip the
fallback capture and the parity check.

## 3. Phase table

All paths below are under `root` from the config. "D" is deterministic
(script). "LLM" needs judgement.

| # | Phase | Executor | Output | Gate |
|---|---|---|---|---|
| 0 | Intake | D | `fbux.resolved.json`, `CONTEXT.md`, `status/` | Config valid. Bench URLs answer on `/api/method/ping`. |
| 1 | Discover | D | `discovery/discovery.<ver>.json`, `capabilities.json` | Every doctype, report, page, workspace, custom field, card and chart of the app is listed. Each mechanism has a yes/no. |
| 2 | Capture | D + LLM review | `inventory/plan.json`, `screens/real/`, `screens/index.html` | No blank, login or Traceback shot. Every plan step has a PNG or a logged error. |
| 3 | Triage | D + LLM | `map/screen_map.csv`, `map/SCREEN_MAP.md`, `map/GAPS.md` | All columns filled. Counts recomputed by script. Zero unmapped surfaces. |
| 4 | Foundation | LLM | `<root>/docs/00_FOUNDATION.md`, `contracts/foundation.json` | Every mechanism claim cites file:line. Seven contracts present and schema-valid. |
| 5 | Category swarms | LLM + D | `plans/<cat>/PLAN.md`, `contracts/<cat>.json`, mock-ups | Contract valid. Every build task has files, deps, effort, risk, fallback, acceptance. Run `ui_lint` on every mock before review: zero errors. |
| 6 | Insight | LLM | `contracts/insight.json` | Every metric traces to a source doctype and a cost tier. |
| 7 | Dependency map | D + LLM | `plans/BUILD_WAVES.json`, `plans/MASTER_PLAN.md` | No file owned by two tasks in one wave. DAG acyclic. |
| 8 | Review and re-plan | LLM (strong model) | `notes/review_*.md`, `plans/FIRST_RELEASE_SLICE.md` | Every blocker and high finding closed or rejected with a reason. |
| 9 | Build waves | LLM + tests | commits in the app repo | App tests pass. `bench migrate` is clean. No core doctype renamed. |
| 10 | Verify | D | `screens/after/`, `reports/verify.json` | Zero console errors and Tracebacks. A before/after pair per changed surface. |
| 11 | Handoff | D + LLM | `HANDOFF.md`, `screens/index.html` | Each shipped task links to a screenshot and a test. |

Phases 4 to 8 run as marker-gated units, never as workflow phases (section
4, phase 4). Phases 9 to 11 need an explicit go from the user.

## 4. The phases, one by one

Every script prints one JSON summary line on stdout. Exit 0 means ok, 1 means
a gate failed, 2 means a usage or config error. Every script that writes has
`--dry-run`. Same input gives the same bytes.

### Phase 0. Intake

Inputs: `fbux.yaml`.

```bash
python3 scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json
python3 scripts/swarmkit.py init --config fbux.yaml
curl -s http://a16.localhost:8000/api/method/ping
```

`init` creates the `root` folder tree, `CONTEXT.md` (the single index every
agent reads first) and `status/done/` (marker files).

LLM does: nothing. Read `CONTEXT.md` once to confirm that every path is
listed.

Gate: see table.

### Phase 1. Discover

Inputs: the running bench, or only the app repo (offline mode).

```bash
python3 scripts/discover.py live --resolved fbux.resolved.json --version v16
python3 scripts/discover.py offline --repo /path/to/app --app acme_rent --out <root>/discovery/offline.json
python3 scripts/discover.py probe --resolved fbux.resolved.json
python3 scripts/coverage.py discover --resolved fbux.resolved.json
```

`live` reads metadata (DocType, fields, properties, Custom Field, Property
Setter, Report, Workspace with content, Sidebar, Dock, Number Card, Dashboard
Chart, Custom HTML Block, Module Onboarding, Form Tour, roles, hooks keys,
Page, Web Form, patches). It never writes to the site. `probe` greps the
bench source (no database) and writes `capabilities.json`: which of Sidebar,
Dock, Workspace Sidebar, Custom HTML Block, Module Onboarding, Form Tour,
`frappe.ui.Stepper`, `frappe.ui.alert` exist, and which design tokens are in
the desk CSS, each with file:line.

LLM does: reads `capabilities.json`. If it conflicts with a note or a doc
(for example a doc says a doctype is the live model but the source says "inert
archive"), the source wins. Write the conflict in `CONTEXT.md`.

Gate: `coverage.py discover` exit 0.

### Phase 2. Capture

Inputs: discovery JSON, the benches.

```bash
python3 scripts/plan_states.py --resolved fbux.resolved.json
node scripts/capture.js --resolved fbux.resolved.json --plan <root>/inventory/plan.json --version v16 --list-lanes
node scripts/capture.js --resolved fbux.resolved.json --plan <root>/inventory/plan.json --version v16 --lane <lane>
node scripts/verify_pages.js --resolved fbux.resolved.json --version v16 --plan <root>/inventory/plan.json
node scripts/parity.js --a <root>/screens/real/<lane>/v15 --b <root>/screens/real/<lane>/v16
python3 scripts/index_shots.py --register <root>/status/screenshots.jsonl --out <root>/screens/index.html
node scripts/cleanup.js --resolved fbux.resolved.json --version v16 --created <root>/inventory/created.<lane>.jsonl
```

`plan_states.py` lists one step per distinct state of every surface (see
`docs/rubrics.md`, section "Capture states"). Names are
`<lane>_<NN>_<state>.png`. `capture.js` skips PNGs that exist, so a re-run
fills gaps only.

LLM does: a review lane opens a sample of PNGs and the `rendered.<ver>.json`
files. It flags blank, cut-off, login or wrong-state shots by number. A fix
lane re-captures only those numbers (`--only 6,9`).

Gate: `verify_pages.js` exit 0 on the app's own pages. Problems it reports on
screens the app does not own (a stock report that needs a filter) are findings
for the owner, not a failed gate.

CHECKPOINT 1 (show the user): send the owner the index (`<root>/screens/index.html`)
and the list of lanes. Ask: "Is anything missing, wrong state, or off limits?"
Do not start phase 3 before a yes or a list of fixes.

### Phase 3. Triage

Inputs: discovery JSON.

```bash
python3 scripts/triage.py --resolved fbux.resolved.json
python3 scripts/render_map.py --resolved fbux.resolved.json
python3 scripts/coverage.py map --resolved fbux.resolved.json
```

`triage.py` applies rules R01 to R14 and gives each row a proposed
category, a `rule_id` and a confidence. The LLM refines only rows with
confidence below high, and writes `purpose`, `why` and `primary_user`. A
strong reviewer then challenges the map using the six axes in
`docs/rubrics.md`. One fixer applies the findings. The CSV is the single
source. Never edit the rendered Markdown by hand.

Gate: `coverage.py map` exit 0.

### Phase 4. Foundation

Inputs: `map/`, `capabilities.json`, screenshots.

Six lanes run in parallel, then one synthesiser:

- capabilities (what the version really offers, with file:line),
- benchmark (only when `reference_app` is set),
- navigation (three variants as real HTML; recommend one),
- design system (tokens, components, gallery),
- health (check catalogue and engine),
- metrics (catalogue with cost tiers T0 to T3).

The synthesiser writes ONE binding document, `<root>/docs/00_FOUNDATION.md`, with
seven numbered contracts (see `docs/phases.md`), and
`contracts/foundation.json`. All later units must follow it. A deviation goes
to "open questions", never into silent divergence.

```bash
python3 scripts/swarmkit.py plan --config fbux.yaml
python3 scripts/swarmkit.py validate --config fbux.yaml
python3 scripts/swarmkit.py gen --config fbux.yaml
python3 scripts/swarmkit.py launch --config fbux.yaml
```

`plan` writes a default `units.yaml` (a DAG you may edit). `gen` renders one
spec per unit. `launch` prints the bins to start (see `docs/orchestration.md`).
Run units with `scripts/run_units.js` (Claude Code Workflow engine). With no
workflow engine, start one headless agent per spec file in the order that
`launch --plain` prints (units without waiting first). Every spec starts with
STEP 0, so an agent that starts early waits for its marker files by itself.
See `docs/orchestration.md`, section "No workflow engine".

Gate: contracts validate against `templates/contracts/foundation.schema.json`.

### Phase 5. Category swarms

One swarm per kept category. Five roles in a fixed partial order, then a lead:

| Role | Waits for | Writes |
|---|---|---|
| journeys | foundation | per persona: journey, moments of truth, anxieties, recovery |
| layout | foundation | every page: exact block list, field placement, empty states |
| interaction | journeys, layout | states, validation, microcopy, EN and RTL strings |
| feasibility | journeys, layout | each element mapped to a mechanism, build tasks with v15 fallback |
| mockups | layout, interaction | 3 to 6 static HTML screens on real desk CSS, light, dark, RTL |
| lead | all five | `PLAN.md` and `contracts/<cat>.json`; only the lead reconciles |

Mock-up screenshots go to `screens/proposed/` and are registered with
`state: proposed`. They are never mixed with real screens.

Coherence rule: one scenario, one shell, one vocabulary. Before the first mock,
write one shared fixture (company name, as-of date, due dates, setup progress,
counts of blockers and warnings; fictional) and one shell partial (header,
sidebar, search). Every mock renders from them; none invents its own numbers or
chrome. Keep a glossary of the names for each concept (one name per control,
state and count) and use only those words in labels and copy. A cross-screen
pass that compares the same number on every mock is part of the lead's work.

#### Controls system

Every button, pill, row, banner, stepper and key-value table in a mock uses one
vocabulary: `references/controls-spec.md` and the starter stylesheet
`templates/frappe/controls.css` (the `prefix` placeholder). In short:

- Five button variants (primary, secondary, tertiary, destructive, icon), one box
  model, 32px (28px in compact tables), one radius, labels never wrap.
- One enabled primary per view, at the inline end of the header. Secondary is an
  outline, never a grey fill: grey means disabled.
- Row actions are tertiary buttons in a fixed end-aligned lane; rows in a list
  have one height; done rows keep normal contrast.
- Muted text is at least 4.5:1, content text at least 13px, hit areas at least
  32px, and the focus ring is always visible.

Phase gate: run the lint on every mock before it goes to review, and fix until
there are zero errors.

```bash
node scripts/ui_lint.js --mocks <root>/mocks --prefix <prefix> --out <root>/reports/ui_lint.json
```

Exit 1 means at least one error-level finding. The report is sorted and has no
timestamps, so a re-run on unchanged mocks is byte-identical. Allowed sets are
in `scripts/ui_lint_rules.json`; see `docs/ui-lint.md`.

Gate: contract valid; build tasks complete; `ui_lint` reports zero errors.

CHECKPOINT 2 (show the user): before phase 6, show the owner each category's
mock-ups (labelled PROPOSED) and `PLAN.md` summary. Ask which to keep, cut or
change. Record the answer as an ADR (`templates/docs/adr.md`). Late owner
decisions go in as a NOTICE (`swarmkit.py notice`), never as a restart.

### Phase 6. Insight

Same roles plus an analytics role. It waits for all category leads and
consumes their `metrics_needed` and `health_checks`. If the app has little to
read, say so; do not invent screens to fill the category.

### Phase 7. Dependency map

```bash
python3 scripts/swarmkit.py waves --config fbux.yaml
```

Merges `build_tasks` from all contracts into topological waves. If two tasks
touch one file, they go to different waves. The first task in sort order owns
the file. The LLM then writes the rationale in `MASTER_PLAN.md`.

### Phase 8. Review and re-plan

Three read-only reviews with a stronger model, in parallel:

- product and UX,
- framework feasibility (checks every mechanism claim against the source),
- accessibility, RTL, copy and risk.

Each finding has a severity (blocker, high, medium, low), a location, the
issue and a concrete fix, plus "5 things to take it from good to
exceptional". A re-plan agent applies each finding or records a rejection
reason, redoes weak mock-ups, and writes `FIRST_RELEASE_SLICE.md`.

Stop here and show the user the design unless they asked for the build.

### Phase 9. Build waves

Builder units work in the app repo, one branch per version (a git worktree
for the fallback version). Workers never commit; the orchestrator commits
once per finished wave. Use the templates in `templates/frappe/` as the
starting files. Every build task must satisfy its acceptance line from the
contract.

### Phase 10. Verify

```bash
python3 scripts/plan_states.py --resolved fbux.resolved.json --out <root>/inventory/plan.after.json --after
node scripts/capture.js --resolved fbux.resolved.json --plan <root>/inventory/plan.after.json --version v16 --list-lanes
node scripts/capture.js --resolved fbux.resolved.json --plan <root>/inventory/plan.after.json --version v16 --lane <lane>
node scripts/verify_pages.js --resolved fbux.resolved.json --version v16 --plan <root>/inventory/plan.after.json
```

Light, dark and RTL on v16. Light on v15.

### Phase 11. Handoff

```bash
python3 scripts/index_shots.py --register <root>/status/screenshots.jsonl --out <root>/screens/index.html --compare <root>/screens/real <root>/screens/after
```

The LLM writes `HANDOFF.md` from `templates/docs/handoff.md`: what shipped,
screenshot and test per task, open questions.

## 5. Precedence

When rules conflict, the higher line wins:

1. The project's own `AGENTS.md` or `CLAUDE.md`.
2. This skill.
3. The official Frappe skills: `ui-design`, `review-ui-states`,
   `frappe-app-dev`, `technical-writing`.

Use the Frappe skills for general rules (restraint, one primary action,
states, short sentences). Use this skill for the process. State the
precedence once in `CONTEXT.md`.

## 6. Never

- Never put real customer or taxpayer data in code, fixtures, mock-ups,
  issues or screenshots. Use fictional data and label it.
- Never ship a link to a screen that does not exist. Hide unbuilt rows.
- Never rename a core doctype or reuse a core report name (a report name is
  a primary key; yours will replace the core record).
- Never use a modal for a nag. Banners only, and only for blockers.
- Never show an internal rule or claim id in a user string.
- Never run a heavy (T2) query when a page loads.
- Never use `--force` push. Workers never commit or push.
- Never edit another unit's output file.
- Never claim a Frappe mechanism without file:line from the bench source, or
  the mark "H" (hypothesis, not run).
- Never present a mock-up as a real screen.
- Never ship a mock with a lint error, or write button, pill or row CSS outside the
  controls stylesheet.
- Never let two mocks tell different stories: one scenario, one shell, one vocabulary.

## 7. Outputs

| Path under `root` | What | Source |
|---|---|---|
| `fbux.resolved.json` | resolved config | script |
| `discovery/`, `capabilities.json` | facts | script |
| `screens/real/`, `screens/index.html` | real screenshots and gallery | script |
| `map/screen_map.csv`, `SCREEN_MAP.md`, `GAPS.md` | the screen map | script + LLM |
| `<root>/docs/00_FOUNDATION.md`, `contracts/*.json` | binding design | LLM |
| `plans/<cat>/PLAN.md`, `plans/MASTER_PLAN.md`, `plans/BUILD_WAVES.json` | plans | LLM + script |
| `screens/proposed/`, `mocks/` | mock-ups, labelled proposed | LLM |
| `reports/ui_lint.json` and `.md` | lint report for the mocks (zero errors) | script |
| `notes/review_*.md`, `plans/FIRST_RELEASE_SLICE.md` | reviews and slice | LLM |
| `screens/after/`, `reports/verify.json`, `HANDOFF.md` | verification and handoff | script + LLM |

## 8. More

- `README.md` in this folder: human guide and quick start.
- `docs/philosophy.md`: why the method works.
- `docs/phases.md`: detail per phase, the seven contracts.
- `docs/rubrics.md`: categories, rules R01 to R14, status words, review axes, copy and navigation rules.
- `docs/config.md`, `docs/determinism.md`, `docs/orchestration.md`, `docs/adapting.md`, `docs/troubleshooting.md`, `docs/glossary.md`.
- `references/*.md`: Frappe mechanics with file:line (verify on your bench). The controls
  rules are in `references/controls-spec.md`; mistakes to sweep are in `references/pitfalls.md`.
- `docs/ui-lint.md`: the UI lint, its rules and how to tune them.
- `examples/`: a fictional app run end to end, and a short case study.
