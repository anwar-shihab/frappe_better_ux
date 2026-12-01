# frappe-better-ux (skill guide)

A method and a toolkit that takes a Frappe desk app from "forms and a few
shortcuts" to a product-like experience: Home and hub workspaces, sidebar and
dock with icons, number cards, charts, guided setup, health banners and
activity views. It targets Frappe v16 with a v15 fallback.

`SKILL.md` is the file an agent reads. This file is for you.

## What you get

| Output | What it is |
|---|---|
| Screen map | Every screen of the app in one CSV, grouped by how people use it, with a status and a reason per row |
| Real screenshots | One per state, in light, dark and right-to-left, plus a gallery page |
| Capability sheet | What your Frappe version really offers, each with file and line |
| Foundation document | Navigation tree, tokens, health and metrics contracts, naming, build tasks |
| Category plans | One plan and one machine-readable contract per category, with mock-ups |
| Build waves | Tasks ordered so that no two parallel builders edit one file |
| Reviews | Three independent reviews and a first-release slice |
| Before and after | Screenshot pairs for every changed screen |

You can stop after the design (phase 8). Building (phases 9 to 11) starts
only when you say so.

## Install

Copy the skill folder into your project, or into your user skills folder:

```bash
mkdir -p .claude/skills
cp -r skills/frappe-better-ux .claude/skills/
```

Requirements: Python 3.10+, PyYAML, Node 18+, Playwright (set `NODE_PATH` to
its install folder), a running bench with your app installed and fictional
data.

## Quick start (six commands)

Run from your own project folder (an empty folder, not the skill folder).
`SK` is the skill folder. Replace names with your own.

```bash
SK=/path/to/frappe-better-ux
cp $SK/templates/config/fbux.example.yaml fbux.yaml         # 1. edit app, prefix, product, benches
export FBUX_PASSWORD='your-dev-password'                    # 2. used by the browser login
python3 $SK/scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json   # 3. validate and write the resolved config
python3 $SK/scripts/swarmkit.py init --config fbux.yaml     # 4. create the work folder and CONTEXT.md
python3 $SK/scripts/discover.py live --resolved fbux.resolved.json --version v16   # 5. read the app
python3 $SK/scripts/triage.py --resolved fbux.resolved.json # 6. first screen map
```

Every script finds its files under `root` through `--resolved`, so always run
from the folder that holds `fbux.resolved.json`. `bench: command not found`:
set `benches.v16.bench_bin` or pass `--bench-bin`.

Then ask your agent: "Use the frappe-better-ux skill and continue from phase 2."
The agent follows `SKILL.md`.

## How a run goes

1. You describe the product in one sentence and list the personas.
2. Scripts read the app and the bench, and take the screenshots.
3. A script proposes categories. An agent corrects the doubtful rows. A
   stronger reviewer challenges the map.
4. Agents verify what the framework offers and write one binding foundation
   document.
5. One swarm per category designs journeys, layout, interaction, feasibility
   and mock-ups. A lead reconciles. A UI lint checks every mock against the
   controls system (zero errors before review).
6. Scripts merge the build tasks into waves. Three reviewers challenge the
   plan. You see the design.
7. If you say go, builders build wave by wave, and scripts verify the result.

## Choosing what to run

| You want | Run |
|---|---|
| An audit of the current desk | phases 0 to 3 |
| A new sidebar and dock only | phases 0, 1, 4 (navigation lane), 9 |
| The full design, no code | phases 0 to 8 |
| Everything | phases 0 to 11 |

## FAQ

**Does it change my site?** Discovery is read-only. Capture creates draft
documents with a throwaway prefix and deletes them. Only the build phase
changes your app, in your repo, on a branch.

**Does it need a language model?** The scripts do not. Phases 3 to 8 and 11
use agents for judgement, and the skill works best with one stronger model for
reviews.

**Can I use my own categories?** Yes. Edit `categories` in `fbux.yaml`. See
`docs/adapting.md`.

**My app has no workspaces.** The skill reports it as a gap and designs the
navigation from scratch.

**Only v15?** Set `target.version: 15` and `fallback: null`.

**Is it safe with client data?** Use a development site with fictional data.
The skill never needs real customer data, and the repository test searches for
leaks.

**An agent claims Frappe can do something.** Ask for file and line. The probe
and the feasibility reviewer exist for this.

**Something failed.** See `docs/troubleshooting.md`.

## Where to read more

| Page | Content |
|---|---|
| `docs/philosophy.md` | the thinking behind the method |
| `docs/phases.md` | detail per phase and the seven contracts |
| `docs/ui-lint.md` | the UI lint for mock-ups: rules, options, tuning |
| `references/controls-spec.md` | the controls system: variants, sizes, rows, banners, root causes, defect checklist |
| `docs/rubrics.md` | categories, rules, review axes, copy and navigation rules |
| `docs/config.md` | every config key |
| `docs/determinism.md` | what a script guarantees |
| `docs/orchestration.md` | running many agents, markers, sizing |
| `docs/adapting.md` | other situations |
| `docs/troubleshooting.md` | symptoms and fixes |
| `docs/glossary.md` | terms |
| `examples/` | a fictional app run end to end, and a case study |
