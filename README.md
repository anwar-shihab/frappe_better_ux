# frappe_better_ux

> Status: first snapshot. Review and hardening in progress; see skills/frappe-better-ux/SKILL.md.

A skill that turns a Frappe desk app into a product-like experience. It is a
repeatable process, not a theme: scripts collect the facts, parallel agents
design, a stronger reviewer challenges, and you decide when to build.

It was extracted from a real project that took a compliance app for ERPNext
from one workspace with six shortcuts to a planned product-grade desk. The
process, not the app, is what this repository keeps.

## Before and after

```text
BEFORE                                   AFTER
Workspace: header + 6 shortcuts          Dock: [Acme] [Settings]
                                         Sidebar: Home | Set up | Daily | Month-end | Insight | Tune
Forms, reports, lists                    Home: setup hero, deadline tile, 4 number cards,
No counts, no hints                            1 chart, activity timeline
"Where do I start?"                      Hubs: one per kind of work, each with its own numbers
                                         Banners: "3 invoices need a category [Fix]"
                                         Guided setup that ticks itself from real data
```

## What is inside

| Path | Content |
|---|---|
| `skills/frappe-better-ux/SKILL.md` | the instructions an agent follows |
| `skills/frappe-better-ux/README.md` | human guide |
| `skills/frappe-better-ux/docs/` | philosophy, phases, rubrics, config, orchestration |
| `skills/frappe-better-ux/scripts/` | discovery, triage, capture, verify, orchestration, UI lint |
| `skills/frappe-better-ux/templates/` | config, role prompts, contracts, Frappe files |
| `skills/frappe-better-ux/references/` | Frappe mechanics with file and line |
| `skills/frappe-better-ux/examples/` | a fictional app run end to end, and a case study |
| `tests/` | unit tests and a local smoke test |

## The method in one paragraph

Capture real screens and read the framework source. Group every screen by how
people use it (set up once, do daily, close a cycle, look, tune, repair). Let
one document decide navigation, design tokens, health and metrics. Let one
swarm per group design journeys, layout, interaction, feasibility and
mock-ups. Merge the build tasks into waves so parallel builders never touch
the same file. Have three reviewers challenge the plan. Build the high-impact
slice first, then verify with before and after screenshots.

## Install

Into Claude Code, per project:

```bash
git clone <repo-url> frappe_better_ux
mkdir -p your_project/.claude/skills
cp -r frappe_better_ux/skills/frappe-better-ux your_project/.claude/skills/
```

Or copy the folder into `~/.claude/skills/` for every project. The skill also
works as plain documentation and scripts without an agent.

Requirements: Python 3.10+, PyYAML, Node 18+, Playwright (resolved from
`NODE_PATH`), and a Frappe bench (v16, optional v15) with your app on a
development site that holds fictional data.

## Quick start

```bash
# work in your own project folder; $SK is where the skill lives
SK=your_project/.claude/skills/frappe-better-ux
mkdir fbux-project && cd fbux-project
cp $SK/templates/config/fbux.example.yaml fbux.yaml   # edit it
export FBUX_PASSWORD='dev-password'
python3 $SK/scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json
python3 $SK/scripts/swarmkit.py init --config fbux.yaml
python3 $SK/scripts/discover.py live --resolved fbux.resolved.json --version v16
python3 $SK/scripts/triage.py --resolved fbux.resolved.json
```

Run every command from that project folder. The scripts find their inputs and
outputs under `root` (default `./fbux-work`) through `--resolved`. If `bench`
is not on the bench user's PATH, add `--bench-bin <folder>` to `discover.py live`
or set `benches.v16.bench_bin`.

Then tell your agent: "Use the frappe-better-ux skill. Continue from phase 2."

## Example run

The folder `skills/frappe-better-ux/examples/acme-rent/` has a fictional rent
app with its config, discovery file, generated screen map, unit plan, two
schema-example contracts and the build waves. Every generated file was made by
the scripts (`bash tests/make_example.sh`), and a test fails when it drifts.
`skills/frappe-better-ux/examples/smoke_test.md` is a run against a stock
ERPNext app. Read
`skills/frappe-better-ux/examples/uae-case-study.md` for the story of the real
run: numbers, mistakes and fixes.

## FAQ

**Is this a theme or a UI kit?** No. It is a process plus tools. The output is
a plan, mock-ups and, if you ask, code in your own app.

**Which Frappe versions?** v16 is the target. v15 is the fallback, with a
workspace tree instead of a sidebar and dock.

**Will it change my app?** Only in the build phase, only in your repo, only
after you say go. Phases 0 to 8 do not edit your app.

**Do I need to trust the agents?** No. Facts come from scripts, claims about
the framework need file and line, a stronger model reviews, and a gate checks
each phase.

**Can I use my own categories and personas?** Yes. See
`skills/frappe-better-ux/docs/adapting.md`.

**Where does real customer data go?** Nowhere. Use a development site with
fictional data. A test in this repository searches for leaks.

**How do I contribute?** See `CONTRIBUTING.md`.

## Licence

MIT. See `LICENSE`.
