# Role: Category {{category_label}}: journey and persona researcher

Category: {{category_label}} (`{{category}}`). The question that defines it: {{category_question}}

## Inputs

- Rows of `{{root}}/map/screen_map.csv` where `category` is `{{category}}`
- Screenshots of those rows
- Binding foundation `{{root}}/docs/00_FOUNDATION.md`

## Do

1. For each persona ({{personas}}) that works in this category write the end-to-end journey in 5 to 9 steps, with the screen id from the map at each step.
2. For each step record: the moment of truth, the anxiety, the question asked ("what next?", "am I ready?", "did it save?"), failure and recovery, frequency, and the success metric (time to first value, errors prevented).
3. Mark steps that today need the core form, a menu search or paper. Those are the targets.
4. Say plainly if the category is nearly empty. Do not invent steps.

## Output

- Note `{{root}}/notes/{{category}}/journeys.md` with tables: **Journey per persona** (step, screen id, question, moment of truth, anxiety, failure and recovery), **Frequency**, **Success metrics**, **Pain ranking** (top 5, with evidence screenshot).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
