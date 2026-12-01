# Orchestration sizing: how many agents, in what order

Rules for running many agents on a UX redesign without stalling and without overloading the
machine. The method came from a run of 64 small units. The kit that enforces it is
`swarmkit.py` and `run_units.js`. Numbers are OPINION from one run: measure on yours.

## 1. What went wrong first

| Observation | Cause | Fix |
|---|---|---|
| 11 of 13 capture lanes and 4 of 6 foundation agents sat queued | one workflow runs at most `min(16, CPUs - 2)` agents at once; 2 on a 4-CPU machine | many small workflows |
| Nothing in phase N+1 started until all of phase N ended | phases are barriers | one phase only; dependencies as marker files |
| A waiting agent still held a slot | polling counts as running | start units with no dependencies first; cap waiters |

## 2. The model

1. Cut the work into **units**: one deliverable, under about 30 minutes, one lane of files.
2. Write one **spec file per unit** (`specs/<id>.md`). Same plan gives byte-identical specs.
3. A spec opens with **STEP 0** (wait for dependency markers) and ends with **FINISH**
   (write own marker).
4. Dependencies are **files**: `status/done/<dep>.done`. A unit starts when its inputs exist.
5. Launch units in **bins** (small workflows). Total width = workflows x per-workflow cap.
6. Workers never commit. The orchestrator commits once per finished wave.

### STEP 0 text (use verbatim, change the file names)

```text
STEP 0 - WAIT FOR DEPENDENCIES. Before anything else wait until ALL of these files exist:
<list>. Poll with Bash calls that each run an until-loop (check every 20 s, at most 9
minutes per call), repeat until they exist, for up to <wait_cap> minutes in total; if still
missing continue with what exists and say so. Waiting is cheap: do nothing else meanwhile.
```

Why 9 minutes: a single Bash tool call times out at 10 minutes. Why a cap: a missing marker
(a crash, a typo) must not freeze the run. The unit continues with what exists and says so.

### FINISH text

Write the outputs, create the marker (one line: ISO time and `ok`), update the swarm status
JSON, and return a short summary with file paths.

## 3. Sizing

| Resource | Rule |
|---|---|
| Per-workflow cap | `min(16, CPUs - 2)`: 4 CPUs = 2, 8 = 6, 18 or more = 16 |
| Workflows | `floor(RAM_GB / 2 / per_workflow)` when agents run browsers (Chromium uses 0.5 to 1 GB each) |
| Shared bench | about 3 or 4 capture agents before timeouts: `max_lanes_per_bench: 3` |
| Waiters | at most one third of slots (`max_waiters_ratio: 0.33`). Do not launch deep-chain units (leads, reviews) until their layer is within one level of ready. |
| Wait cap | 150 minutes by default (`wait_cap_min`) |
| Models | default model for research, capture and mock-ups; the strongest model at medium effort for synthesis, lead, review, re-plan and architecture |
| Unit size | 64 units in the case study; 13 were light pollers |

## 4. Unit DAG (default)

```text
cap-<lane> ... -> cap-review (strong) -> cap-fix
triage-refine -> triage-review (strong) -> triage-fix
fnd-capabilities | fnd-benchmark | fnd-navigation | fnd-design_system | fnd-health | fnd-metrics
   -> fnd-synthesis (strong)
for each category C: C-journeys, C-layout (wait synthesis)
   -> C-interaction, C-feasibility -> C-mockups -> C-lead (strong)
insight-* (wait all leads) -> depmap -> review-product | review-frappe | review-a11y (strong) -> replan (strong)
```

Rule: the lead is the only agent allowed to reconcile roles inside a swarm; the synthesis unit
is the only one allowed to reconcile foundation lanes.

## 5. Validation (run before launch)

`swarmkit.py validate` exits non-zero on: duplicate ids; a dependency that is not a unit; a
cycle (print it); two units claiming one output; an output outside the unit's own lane; a
spec without a FINISH that names its own id. Warnings: critical path times 20 minutes above
the wait cap; a unit with more than 12 dependencies.

## 6. Shared state

| File | Use |
|---|---|
| `CONTEXT.md` | the single index every agent reads first |
| `status/<swarm>.json` | `{swarm, state, outputs[], needs[], provides[], blockers[]}` |
| `status/screenshots.jsonl` | append-only screenshot register |
| `contracts/<swarm>.json` | the machine-readable hand-off between swarms |
| `notes/<swarm>/<role>.md` | one note per role, word-capped (900; synthesis and lead 1500) |

Each agent writes only its own lane. Use `printf '%s\n' '{...}' >> file` for append-only
files: a single-line append is atomic enough.

## 7. Late changes

Running agents cannot be messaged. Use a dated **NOTICE** block prepended to `CONTEXT.md`
(`swarmkit.py notice "text"`). Tell agents to re-read it at each milestone and add a "check
against X" heading to their note. State the precedence once in the index: project rules
beat this skill, this skill beats the official Frappe skills.

## 8. Resume and idempotence

- Specs say: "reuse existing outputs and redo only the gaps". Write the marker last.
- `swarmkit.py pending` lists units with no marker. Re-launch only those.
- After a stop, partial files remain. Idempotent specs make that safe.
- `swarmkit.py status`: a waiter whose dependency has no marker and no running producer is
  "stuck". Report it.

## 9. Git

- One worktree per version branch (v16 and v15). A branch mix-up on one working tree cost
  time in the case study.
- Workers do not commit or push. The orchestrator commits once per finished wave and pushes
  only when the owner asks.

## 10. Cadence

Report a short status after each workflow ends, with counts: waiting, running, done. Send
files to the owner at milestones (new screenshots, plans), not per file.

## 11. Spec skeleton (what a generated spec contains)

```text
STEP 0 ... (only when the unit has dependencies)
<shared preamble: read CONTEXT.md; product line; personas; goal; hard limits; tooling;
 "Be concrete"; word cap>
GOAL OF THIS UNIT: <one deliverable>
Inputs: <paths>
Do: <numbered steps>
Output: <exact file paths and table names>
FINISH: write the outputs, then create status/done/<id>.done (one line: ISO time + ok),
update status/<swarm>.json, return a concise summary with file paths.
```

Spec generation is deterministic: sorted unit ids, no timestamps in content. Two runs of
`swarmkit.py gen` give identical bytes. A test checks this.

## 12. Launch order

1. `swarmkit.py validate`. Fix every error.
2. `swarmkit.py launch` prints bins as JSON: each bin has up to `per_workflow` units, ready
   units first, at most one third waiters overall.
3. Run one workflow per bin, in the background. A runner script maps each unit id to the
   prompt "Read <root>/specs/<id>.md with the Read tool and execute it exactly as written".
4. Poll `swarmkit.py status`. When a workflow ends, launch the next bin whose units are within
   one level of ready.
5. After each finished wave, the orchestrator commits once.

## 13. Failure of a unit

| Symptom | Action |
|---|---|
| No marker, no recent output, workflow ended | re-launch only that unit; the spec is idempotent |
| Marker present, output missing | delete the marker, re-launch |
| Waiter stuck on a marker nobody produces | find the producer in `units.yaml`; fix the name; touch the marker only if the work is truly done |
| Output wrong | write a NOTICE, re-run the unit; do not edit another lane's file |
