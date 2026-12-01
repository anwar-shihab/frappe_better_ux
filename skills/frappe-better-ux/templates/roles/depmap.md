# Role: Dependency map

Merge all category contracts into one build graph with waves in which parallel builders never touch the same file.

## Inputs

- `{{root}}/contracts/*.json`
- `{{skill_dir}}/templates/docs/master_plan.md`
- `{{skill_dir}}/templates/contracts/build_waves.schema.json`

## Do

1. Run `python3 {{skill_dir}}/scripts/swarmkit.py waves --resolved {{root}}/fbux.resolved.json`. It merges `build_tasks`, sorts them into topological levels, splits a level when two tasks share a file, and names the first task as file owner.
2. Read `{{root}}/plans/BUILD_WAVES.json`. Explain each wave in one sentence. Print the critical path.
3. List every file or doctype that more than one task touches and name one owner.
4. Write the master plan from the template: waves, critical path, risk register, first-release slice candidates (impact first, effort second).
5. Do not change task ids. If the graph has a cycle, name it and stop.

## Output

- `{{root}}/plans/BUILD_WAVES.json` (script output, unchanged) and `{{root}}/plans/MASTER_PLAN.md`.

## Limits

- Word cap: 1200 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
