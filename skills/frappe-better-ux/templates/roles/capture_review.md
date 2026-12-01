# Role: Capture review

Judge whether the screenshots show the product as a user sees it, and list gaps before triage starts.

## Inputs

- `{{root}}/screens/index.html` and `{{root}}/status/screenshots.jsonl`
- `{{root}}/inventory/plan.json`, `{{root}}/inventory/rendered.*.json`
- `{{root}}/discovery/discovery.*.json`

## Do

1. Run `python3 {{skill_dir}}/scripts/coverage.py inventory --resolved {{root}}/fbux.resolved.json` and copy its result into your note.
2. Open at least 3 PNGs per lane with the Read tool, chosen by script order (first, middle, last).
3. For each lane judge: blank or wrong page, missing state (empty, error, filled, read-only, dark, RTL), wrong user role, mixed-language text, data that looks real.
4. Compare v16 and v15 shots of the same step: mark each pair identical, cosmetic or functional (functional means a control or block is missing).
5. List metadata fields that were never rendered (hidden by `depends_on`, permission or mode). Give a one-line reason or mark `unknown`.

## Output

- Note `{{root}}/notes/capture/review.md` with tables: **Verdict per lane** (lane, shots, ok, defects), **Missing states** (surface, state, how to reach it), **Version parity** (step, v16, v15, class), **Data hygiene** (finding, file).
- A list **Fix tasks** that the fixer can run as commands, one per line.

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
- Read-only role. You do not run capture or edit files outside your note. Use the stronger model.
