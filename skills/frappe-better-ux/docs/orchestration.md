# Orchestration: running many agents without a bottleneck

## The problem we hit

A first attempt used workflow phases: Foundation, Synthesis, Categories,
Insight, Reviews. On a 4-CPU machine only 2 agents ran at once, because one
workflow runs at most `min(16, CPUs - 2)` agents. Eleven of 13 capture lanes
and four of six foundation agents sat in the queue. A phase also waits for
every agent in the previous phase.

## The fix: one spec per unit, markers for order

1. Cut the work into units. One unit is one deliverable, one lane of files,
   under about 30 minutes.
2. Write one spec file per unit: `specs/<id>.md`.
3. Start many small workflows (each of `per_workflow` units). Width is the
   number of workflows times the per-workflow limit.
4. A spec starts with STEP 0 (wait for marker files) and ends with FINISH
   (write own marker). No phases.

STEP 0 text (from `templates/orchestration/step0.md`):

> Before anything else, wait until ALL of these files exist: `<markers>`. Poll
> with Bash calls that each run an until-loop (check every 20 s, at most 9
> minutes per call). Repeat until they exist, for up to `<wait_cap>` minutes in
> total. If still missing, continue with what exists and say so. Waiting is
> cheap: do nothing else meanwhile.

FINISH text: write the outputs, create `status/done/<id>.done` (one line: ISO
time and `ok`), update `status/<lane>.json`, and return a short summary with
file paths.

The 9-minute limit exists because a single tool call times out at 10 minutes.
The cap exists so a missing marker cannot hang the run for ever.

## Commands

```bash
python3 scripts/swarmkit.py plan --config fbux.yaml       # writes units.yaml
python3 scripts/swarmkit.py validate --config fbux.yaml   # exit 1 on any error
python3 scripts/swarmkit.py gen --config fbux.yaml        # writes specs/
python3 scripts/swarmkit.py launch --config fbux.yaml     # prints bins as JSON (--plain: one id per line)
python3 scripts/swarmkit.py status --config fbux.yaml     # done, waiting, stuck
python3 scripts/swarmkit.py pending --config fbux.yaml    # units without a marker
python3 scripts/swarmkit.py notice "Use the new rule X" --config fbux.yaml   # broadcast
python3 scripts/swarmkit.py waves --config fbux.yaml      # build waves (warns when no contract has build_tasks)
```

`validate` checks: ids are unique; every dependency exists; no cycles (the
cycle is printed); no two units write the same output; outputs stay inside the
unit's lane; every spec ends with FINISH naming its own id; it warns when the
longest chain times 20 minutes is longer than the wait cap, and when a unit has
more than 12 dependencies.

`launch` sorts units into levels and packs them into bins of `per_workflow`
units. Each bin mixes ready and waiting units, ready first. Waiters are at most
`max_waiters_ratio` (a third) of all slots, because a waiting agent still holds
a slot. Run each bin with `scripts/run_units.js`, with args
`{name, units, opus}`. The runner's prompt is "Read `<root>/specs/<id>.md` with
the Read tool and execute it exactly as written".

## No workflow engine

`run_units.js` needs the Claude Code Workflow engine. Without it the plan still
works, because order lives in marker files and not in the engine:

1. `swarmkit.py gen` writes `<root>/specs/<id>.md`. `swarmkit.py launch --plain` prints the
   unit ids, ready units first.
2. Start one headless agent per unit with any harness, for example
   `claude -p "Read <root>/specs/<id>.md with the Read tool and execute it exactly as written" --model <model>`
   (use the stronger model for the units that `launch` marks `opus`). Cap the number of agents at once at
   `per_workflow` x `max_workflows` from `swarmkit.py validate`.
3. Every spec starts with STEP 0, so an agent started early polls for its dependency markers and does nothing else.
   You may start all units at once; a waiting agent is cheap but holds a slot, so start the deep ones late.
4. `swarmkit.py status` shows done, waiting and stuck units. A crashed agent is restarted with the same spec;
   specs are idempotent and end by writing the marker.

## Shared state

| File | Use |
|---|---|
| `CONTEXT.md` | Single index every agent reads first: paths, benches, conventions, precedence, skills. |
| `status/done/<id>.done` | One marker per finished unit. Written last. |
| `status/<lane>.json` | `{lane, state, outputs, needs, provides, blockers}`. |
| `status/screenshots.jsonl` | Append-only register. One JSON object per line: `ts, lane, path, title, state, version`. `state` is `real` or `proposed`. |
| `contracts/*.json` | The only machine-readable hand-off between swarms. |

Each unit writes only its own lane. Units never edit each other's files.

## Late changes

Running agents cannot be messaged. To broadcast a new rule, run `swarmkit.py
notice`. It puts a dated NOTICE block at the top of `CONTEXT.md`. Specs tell
agents to re-read the top of `CONTEXT.md` at each milestone and to add a "Rule
check" heading to their note. A late rule means a re-read, not a re-run.

## Resume

Specs are idempotent: "reuse existing outputs and fill only the gaps", and the
marker is written last. To resume, run `swarmkit.py gen --pending` and
`launch` again. Finished units are skipped.

## Sizing

| Resource | Rule |
|---|---|
| Per-workflow limit | 4 CPUs gives 2, 8 gives 6, 18 or more gives 16 |
| Browser agents | about 0.5 to 1 GB each. Start with RAM_GB / 2 |
| One shared bench | about 3 or 4 capture agents before timeouts. Use `max_lanes_per_bench` |
| Waiters | at most a third of slots. Do not start deep units (leads, reviews) until their inputs are one level from ready |
| Models | default model for research and mock-ups. Stronger model for synthesis, lead, review, re-plan and architecture |

## Commit discipline

Workers never commit or push. The orchestrator commits once when a wave
finishes. Use a separate git worktree for each supported framework version so
one checkout never holds two branches.

## Status reporting

Report after each finished milestone (new screenshots, plans), not after each
file: counts of done, running or waiting, and blocked. A waiter whose
dependency has no marker and no producer is "stuck". Fix the typo or run the
missing unit.
