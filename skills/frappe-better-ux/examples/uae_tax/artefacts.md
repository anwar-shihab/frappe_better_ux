# Artefact index

Paths are relative to the run workspace (`root:` in `fbux.yaml`) unless they start with `docs/`, which
lives in the app repository. Names in the first column are the real names, generalised.

## 1. Shared state

| Artefact | What it contained | Stage |
|---|---|---|
| `CONTEXT.md` | The one index every agent reads first: path table, bench URLs, conventions, skills table, a dated NOTICE block at the top | 0 |
| `status/<swarm>.json` | One JSON per swarm: state, outputs, blockers, needs, provides | 0 onward |
| `status/done/<unit>.done` | One line per finished unit: ISO time and `ok`. The only dependency signal | all |
| `status/screenshots.jsonl` | Append-only register: time, lane, path, title, state (`real` or `proposed`), version | 2 onward |
| `status/notices.jsonl` | Log of broadcast notices | all |
| `contracts/<swarm>.json` | Machine hand-off between swarms: provides, needs, metrics needed, health checks, components, build tasks | 4 to 6 |

## 2. Inventory and map

| Artefact | What it contained | Stage |
|---|---|---|
| `discovery/discovery.<ver>.json` | Doctypes, fields, custom fields, reports, workspaces, number cards, charts, roles, hooks keys | 1 |
| `inventory/<lane>.json` and `.csv` | Per surface: fields, columns, filters, buttons, messages, roles, states | 2 |
| `docs/SCREEN_INVENTORY.md` | Merged inventory, one section per surface | 2 |
| `screens/real/<lane>/<ver>/<lane>_NN_<state>.png` | Real screenshots, 1440x900, numbered by state | 2 |
| `map/screen_map.csv` | 93 rows: id, category, name, kind, status, persona, frequency, where, purpose, also used in, notes. The source of truth | 3 |
| `map/SCREEN_MAP.md` | Rendered from the CSV: legend, "When you need to... go to..." table, per-category tables, counts, review notes | 3 |
| `map/GAPS.md` | Ranked gaps (risk first, then cost), persona journeys with built path and "coming" | 3 |

## 3. Foundation

| Artefact | What it contained | Stage |
|---|---|---|
| `notes/foundation/frappe_capability_researcher.md` | Matrix: mechanism, real in target version (yes or no), source file and line, v15 equivalent | 4 |
| `notes/foundation/benchmark_analyst.md` | Source read of the reference app and core: good and clumsy; 10 places to do better; 10 numbered lessons | 4 |
| `notes/foundation/navigation.md` | Three variants as HTML and screenshots, recommendation table, node table, icon sheet | 4 |
| `notes/foundation/design_system.md` | Tokens, 13 components, gallery in light and dark, left-to-right and right-to-left | 4 |
| `notes/foundation/health_engine.md`, `health_catalogue.md` | Check schema, API signatures, surfaces, preview mode; the catalogue of checks | 4 |
| `notes/foundation/metrics.md`, `contracts/metrics_catalogue.json` | Metric definitions, cost tiers, snapshot and activity doctypes | 4 |
| `docs/ux/00_FOUNDATION.md`, `contracts/foundation.json` | The binding document: conflicts, tree, tokens, health, metrics, delivery, naming, tasks | 4 |
| `mocks/foundation/design-system/` | CSS, JS helper and a gallery page | 4 |

## 4. Category swarms

| Artefact | What it contained | Role |
|---|---|---|
| `notes/<category>/journeys.md` | Per persona: journey, moments of truth, anxieties, failure and recovery, success measures | journeys |
| `notes/<category>/layout.md` | Every page, workspace, form and dialog: exact blocks, field placement, empty states, v15 variant | layout |
| `notes/<category>/interaction.md` | States, validation, copy strings, confirmations, keyboard, accessibility | interaction |
| `notes/<category>/feasibility.md` | Each design element mapped to a mechanism; build tasks with files, dependencies, effort, risk, fallback | feasibility |
| `mocks/<category>/`, `screens/proposed/<category>/` | 3 to 6 static HTML screens on the real desk CSS; screenshots registered as proposed | mockups |
| `plans/<category>/PLAN.md`, `contracts/<category>.json` | The lead's plan and contract; top five decisions and open questions | lead |

## 5. Plan and review

| Artefact | What it contained | Stage |
|---|---|---|
| `plans/BUILD_WAVES.json`, `plans/MASTER_PLAN.md` | Merged tasks in waves, file owners, critical path, risks | 7 |
| `notes/review_product.md`, `review_frappe.md`, `review_a11y_risk.md` | Findings with severity | 8 |
| `plans/FIRST_RELEASE_SLICE.md` | The first build slice after re-plan | 8 |

## 6. Orchestration

| Artefact | What it contained |
|---|---|
| `specs/<unit>.md` | One agent prompt: STEP 0 wait text (only with dependencies), shared brief, role body, FINISH text naming the unit's own marker |
| `units.yaml` | The plan. Same file gives byte-identical specs |
| `run_units.js` | A 13-line workflow script that starts each unit with "Read the spec file and execute it exactly as written" |
| `gen_specs.py` | The first, app-specific generator that became `swarmkit.py` |

## 7. What was app-specific

Role texts that name the tax domain, the category labels, the colour palette, the report names, the
user roles and the filing calendar. Everything else in the table is generic and is now a template
under `templates/` or a script under `scripts/`.
