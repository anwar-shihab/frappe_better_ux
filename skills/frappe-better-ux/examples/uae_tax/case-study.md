# Case study: from six shortcuts to a product-like desk

## 1. Starting state

| Item | Value |
|---|---|
| App | Frappe and ERPNext app for one country's VAT: a profile doctype, three code lists, a return report, a details report, custom fields on invoice forms, back-test tooling |
| Desk | 1 workspace: a header and 6 shortcuts. 0 number cards, 0 charts, no sidebar tree, no guided setup |
| Benches | Frappe 16 (design target) and Frappe 15 (fallback, separate git worktree) with fictional seed data |
| Reference | a regional compliance app used as the benchmark |
| Owner goal | Three usage buckets (onboarding, day-to-day, configuration), then more if needed; sub-workspaces, sidebar with icons, cards and charts; a guided experience instead of a bare form; proactive warnings; activity history |
| Rule of the repo | The project rules file wins over any skill; evidence ids stay in docs, never in user-visible text |

## 2. Timeline (relative, approximate, reconstructed from file timestamps; later stages were still running when this was written)

| When | What happened |
|---|---|
| T+0 min | The owner states the goal. The orchestrator starts the screen triage: 15 agents, 6 candidate categories. |
| T+12 min | Triage done: Opus review and fix applied. 93 map rows from 274 raw items. |
| T+12 min to T+30 | Field-level inventory and real screenshots start; the first attempt stalls on queueing (see stage 2). |
| About T+30 | Re-architecture: phases dropped, 64 unit specs, 32 small workflows, marker-file dependencies. |
| T+30 to T+47 | Six foundation lanes run in parallel and finish at about T+30 to T+45; the synthesis marker appears at about T+47. |
| During this time | A new rule arrives mid-run (official Frappe skills added). It reaches running agents through a notice block. |
| About T+50 onward | Five category swarms (journeys and layout first), then the insight swarm, dependency map, three Opus reviews, re-plan. |
| End of run | 810 inventory screenshots; about 1070 register lines including mock-ups; first release slice planned, not built. |

## 3. Stage by stage

The skill's 11 phases come from this run. Each row says what we did and what to copy.

| # | Stage | What we did | Gate that worked | Copy this |
|---|---|---|---|---|
| 0 | Intake | Wrote one shared index file (paths, benches, conventions), one status JSON per swarm, a `status/done/` folder | Every spec starts with "read the index first" | `swarmkit.py init` |
| 1 | Discover | Read doctypes, reports, workspaces and custom fields from code and from the live bench | Every built surface appears in a list | `discover.py`, `coverage.py discover` |
| 2 | Capture | 13 lanes plus 1 states lane drove Playwright at 1440x900 on both versions: one shot per state (new, filled, saved, error, submitted, each tab, each dialog, each menu) | No blank, login or Traceback screenshot; every plan step has a PNG or a logged error | `plan_states.py`, `capture.js`, `verify_pages.js` |
| 3 | Triage | Each screen got one of 6 categories, a status, a persona, a frequency. Synthesis removed twins (a mock and its built page). Opus reviewed. A fixer applied. | Counts recomputed by script; zero unmapped built surfaces | `triage.py`, `render_map.py` |
| 4 | Foundation | 6 lanes: capabilities, benchmark, navigation, design system, health, metrics. One synthesis agent resolved conflicts into binding contracts. | Every mechanism claim has a source file and line, or is marked as a guess | `templates/roles/fnd_*.md` |
| 5 | Category swarms | Per category: journeys and layout, then interaction and feasibility, then mock-ups, then a lead. | Contract JSON validates; every build task has files, dependencies, effort, risk, fallback | `templates/roles/*.md` |
| 6 | Insight | Same roles plus analytics. Starts only after every other lead. | Every metric traces to a source doctype and a cost tier | `insight_analytics.md` |
| 7 | Dependency map | Merge all build tasks into waves so no file has two owners in one wave | DAG acyclic; critical path printed | `swarmkit.py waves` |
| 8 | Review and re-plan | 3 independent Opus lenses (product, framework feasibility, accessibility and risk), then one re-plan | Every blocker closed or rejected with a reason | `review_*.md`, `replan.md` |
| 9 | Build waves | Not started in the case study; planned most-impactful first | Tests pass on both benches | `builder.md` |
| 10 | Verify | Not started; plan is before and after shots plus a page-error sweep | Zero console errors | `verifier.md` |
| 11 | Handoff | Not started | Every shipped task maps to a screenshot and a test | `handoff.md` |

Stages 9 to 11 were designed from the specs and the plan, not observed. The skill treats them as
the contract, not as proven practice.

### Stage 2 in detail: the slowest stage

- Each lane read real Frappe metadata first (fields, columns, filters, buttons, roles), then drove the browser.
- Lanes: profile, code lists, custom-field catalogue, sales invoice, purchase invoice, journal entry, return report, details report, print and export, admin tools, master data, workspace and roles, states and errors.
- A merge agent combined lane JSON into one inventory. A v15 parity lane compared the two versions. An Opus review checked completeness; a fixer filled gaps.
- Interrupted runs were common. The fix was an idempotent spec: "reuse existing PNGs, fill gaps only".

## 4. Effort numbers

| Metric | Observed |
|---|---|
| Triage agents | 15 workers + 1 synthesis + 1 Opus reviewer + 1 fixer |
| Raw items to map rows | 274 to 93 (a ratio of about 3:1 from twins and duplicates) |
| Inventory lanes | 13 capture + 1 states + merge + parity + review + fix |
| Foundation lanes | 6 + 1 synthesis (3,000-word binding document) |
| Category swarms | 5, each 5 specialists + 1 lead; insight swarm 6 + lead |
| Unit specs at relaunch | 64 (one markdown file each), launched as 32 workflows of 2 |
| Review lanes | 3 Opus (medium effort) + 1 re-plan |
| Machine | 4 CPUs: the per-workflow cap was 2 agents (min of 16 and CPUs minus 2) |
| Width achieved | about 19 agents at once, from 32 workflows x 2, limited by RAM and the shared dev server |
| Screenshots | 810 real inventory shots; register grew past 1,000 lines with mock-ups |
| Wall time to the foundation contract | about 47 minutes after the first triage agent started (approximate); the stalled first attempt cost part of that |
| Map review outcome | no correction rejected; 2 adapted |

## 5. Surprises and how we handled them

| Surprise | Effect | Fix |
|---|---|---|
| The workflow engine capped each workflow at 2 agents; phases made everything wait for the slowest lane | 11 of 13 capture lanes and 4 of 6 foundation agents sat idle | Drop phases. One markdown spec per unit, a generic runner, dependencies as marker files |
| Frappe 16 has no form "display type" that turns a form into a wizard | The owner's "guided multi-step form" idea needed another mechanism | Capability research before design: a setup page, dialogs, a form intro, a module onboarding and form tours |
| The `Workspace Sidebar` doctype exists but is inert in 16.x; the live model is `Sidebar` plus `Dock` | One lane's navigation design used the inert doctype | Source-verified capability matrix; the synthesis agent let the verified note win |
| Sidebar items have no badge field | Counts and pills need a small JS call | One cached boot-time call that returns all counts |
| A custom HTML block renders in a shadow root | Page CSS does not reach it | One CSS and JS source, pasted into each block by a build script; a test asserts all copies match |
| An agent called a runbook step a "built screen" | 43 "built" surfaces; the real number was 36 | Added the status `doc-only`; the reviewer checks it |
| A rule arrived mid-run | Running agents cannot be messaged | A dated NOTICE block at the top of the shared index, plus a "check against X" heading in every note |
| Several agents used one dev server | Timeouts and half-loaded pages | Retries (3 per navigation), a lane cap per bench, fresh browser context per step |
| One working tree used for two branches | Wrong-branch commits | One git worktree per supported Frappe version |

## 6. Lessons

1. Look before you design. Real screenshots and a source-verified capability list removed whole classes of fantasy.
2. One source for counts. The CSV is the source; the Markdown map is rendered from it. Typed totals drifted (96 against 93) before this rule.
3. Status must be honest. "Doc-only" and "mock-only" stop inflated built counts.
4. A category is where the work happens, not what the screen is about. This one rule fixed most of the review corrections.
5. Dependencies belong in files, not in phases. A unit starts when its inputs exist. Waiting costs no tokens.
6. Judgement goes to the stronger model at a few points only: synthesis, leads, reviews, re-plan.
7. A note has a word cap and fixed tables. Short, structured notes are easy to merge.
8. Keep real and proposed apart. Separate screenshot trees and a register field `state` stop mock-ups being mistaken for the app.
9. Workers never commit. The orchestrator commits once per finished wave.
10. Stop at the plan unless the owner says build. Design is cheap to change; code is not.
