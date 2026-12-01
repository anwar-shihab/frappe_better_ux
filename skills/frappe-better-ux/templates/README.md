# Templates

Fill-in files for every step of the skill. Scripts and agents copy a template, replace the placeholders, and write the result. Nothing here runs by itself.

## Placeholder rules

- Syntax: the name in double curly braces, lower case with underscores, replaced by plain text substitution (Python `str.replace`, one call per key). No Jinja, no logic in templates.
- `placeholders.json` lists every placeholder, its group, a description and an example. A placeholder that is not in that file is an error.
- After filling, a text must contain no double curly brace. A leftover placeholder means a missing value: fail loudly, do not guess.
- Groups: `config` values come from `fbux.resolved.json`; `run` values belong to one unit or lane; `script` values are produced by a script; `doc` values are written by the author or agent; `frappe` values describe one module of the app you redesign.

Minimal filler (Python 3.10+):

```python
import json, pathlib, re

def fill(text: str, values: dict) -> str:
    for key in sorted(values):
        text = text.replace("{" * 2 + key + "}" * 2, str(values[key]))
    left = sorted(set(re.findall(r"\{\{([a-z_]+)\}\}", text)))
    if left:
        raise SystemExit("unfilled placeholders: " + ", ".join(left))
    return text

values = {"app": "acme_rent", "prefix": "acme"}   # plus every key the template uses
out = fill(pathlib.Path("templates/frappe/ux_tokens.css").read_text(), values)
```

## Folders

| Folder | What | Used by |
|---|---|---|
| `config/` | `fbux.example.yaml` (the run configuration), `plan.example.yaml` (a unit plan), `categories.yaml` (the categorisation rubric) | Phase 0, phase 3 |
| `roles/` | One file per agent role (26). Each has Inputs, Do, Output, Limits | `swarmkit.py gen` joins preamble + role + finish into `specs/<id>.md` |
| `docs/` | Document skeletons: `screen_map.md`, `gaps.md`, `foundation.md`, `category_plan.md`, `master_plan.md`, `first_release_slice.md`, `handoff.md`, `context.md`; plus `personas.md`, `microcopy_guide.md`, `adr.md`, `agents_snippet.md` | Phases 3 to 11 |
| `contracts/` | JSON Schema (draft-07 subset) for the hand-off files, with a valid example of each in `examples/` | `swarmkit.py validate`, reviews |
| `frappe/` | Starter files for the app you redesign: sidebar, dock, workspaces, number cards, Custom HTML Block with a build step, onboarding, tokens and components CSS, health engine, hooks. See `frappe/README.md` | Phase 9 (builders) |
| `orchestration/` | STEP 0, FINISH, preamble, notice text (owned by the orchestration lane) | `swarmkit.py gen` |

## Roles

| Role file | Swarm | Model | Word cap |
|---|---|---|---|
| `capture_lane`, `capture_review` | capture | default, stronger for review | 900 |
| `triage_refine`, `triage_review`, `triage_fix` | triage | default, stronger for review | 900, 700, 600 |
| `fnd_capabilities`, `fnd_benchmark`, `fnd_navigation`, `fnd_design_system`, `fnd_health`, `fnd_metrics` | foundation | default | 900 |
| `fnd_synthesis` | foundation | stronger | 1500 |
| `journeys`, `layout`, `interaction`, `feasibility`, `mockups` | one per category | default | 900 |
| `lead` | one per category | stronger | 1500 |
| `insight_analytics` | insight | default | 900 |
| `depmap` | planning | default | 1200 |
| `review_product`, `review_frappe`, `review_a11y` | review | stronger, read-only | 900 |
| `replan` | review | stronger | 1200 |
| `builder`, `verifier` | build, verify | default | 900 |

Order inside a category swarm: `journeys` and `layout` first, then `interaction` and `feasibility`, then `mockups`, then `lead`. Only the lead reconciles.

## Edit rules

- Change a template, then run the tests: every placeholder known, every role has an Output and a word cap, every JSON template parses, every example validates against its schema.
- Keep user-facing sample text fictional. The app in all examples is "Acme Rent".
- One new rule is one line in the matching file, with its reason.
