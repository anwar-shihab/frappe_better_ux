# Role: Foundation: benchmark analyst

Learn from the best neighbour. Compare {{app}} with {{reference_app}} and with stock ERPNext, and find where {{app}} can be 10x better.

## Inputs

- The reference app path in `{{root}}/CONTEXT.md` (`{{reference_app}}`)
- `{{root}}/map/SCREEN_MAP.md`
- `{{root}}/screens/real/`

## Do

1. If `{{reference_app}}` is `null`, write one line in your note saying the benchmark was skipped, and stop.
2. Read the reference app source (workspaces, onboarding, settings, banners, reports, hooks). Do not copy code; take lessons.
3. List 10 places where {{app}} can be clearly better for {{personas}}: home, sidebar, onboarding, settings, alerts, deadlines or cycles, charts, cards, trust and mode, history.
4. Write 10 numbered lessons, each with the evidence path and the action for {{app}}.

## Output

- Note `{{root}}/notes/foundation/benchmark.md` with tables: **What they do well**, **What is clunky** (both with file path), **10 places to be 10x better** (place, today, target, effort), **Lessons** (n, lesson, evidence, action).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
