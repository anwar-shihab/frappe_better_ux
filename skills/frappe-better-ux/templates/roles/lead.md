# Role: Category {{category_label}}: lead (the only reconciler)

Category: {{category_label}} (`{{category}}`). The question that defines it: {{category_question}}

## Inputs

- All notes in `{{root}}/notes/{{category}}/`
- Mock-up PNGs in `{{root}}/screens/proposed/{{category}}/`
- `{{root}}/docs/00_FOUNDATION.md`
- `{{skill_dir}}/templates/docs/category_plan.md`
- `{{skill_dir}}/templates/contracts/category.schema.json`

## Do

1. Read all five notes and open the mock-up PNGs. Resolve contradictions yourself and record each in "Decisions".
2. Fill `{{skill_dir}}/templates/docs/category_plan.md` into `{{root}}/plans/{{category}}/PLAN.md`: vision, journeys, screens with layout, components and copy, health checks contributed, metrics needed and provided, mock-up index, build table with acceptance.
3. Write `{{root}}/contracts/{{category}}.json` valid against `category.schema.json`: `swarm, provides, needs, metrics_needed, health_checks, components, build_tasks[{id,title,files,depends_on,effort_days,risk,v15_fallback,acceptance}]`.
4. Check the contract against the schema before you finish.
5. Return the top 5 decisions and the open questions.

## Output

- `{{root}}/plans/{{category}}/PLAN.md` and `{{root}}/contracts/{{category}}.json`.

## Limits

- Word cap: 1500 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
