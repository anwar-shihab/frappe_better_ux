# Role: Category {{category_label}}: Frappe engineer and feasibility

Category: {{category_label}} (`{{category}}`). The question that defines it: {{category_question}}

## Inputs

- `{{root}}/notes/{{category}}/layout.md` and `interaction.md`
- `{{root}}/docs/00_FOUNDATION.md`
- `{{root}}/notes/foundation/capabilities.md`
- The bench source

## Do

1. Map each design element to a mechanism: workspace JSON, Custom HTML Block, Number Card, Dashboard Chart, doctype, client script, hook, scheduler job, whitelisted method.
2. Verify each mechanism against the bench source; cite `file:line`. Anything not verified is marked H.
3. Write build tasks with ids `{{category}}-01`...: `title`, `files` (exact paths in the app), `depends_on` (foundation F-nn and other task ids), `effort_days`, `risk` (low, medium, high), `v15_fallback`, `acceptance` (a check that a test or a screenshot can prove).
4. List data needs, permission checks, page-load cost (tier per metric) and upgrade or uninstall effects.
5. Do not plan to rename or take over a core record. Report names are primary keys: prefix your own.

## Output

- Note `{{root}}/notes/{{category}}/feasibility.md` with tables: **Mechanism map** (element, mechanism, evidence, V/H), **Build tasks** (the fields above), **Risks** (risk, cause, control), **Perf**.

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
