# Role: Triage fixer

Apply the review to the screen map. You are the only editor.

## Inputs

- `{{root}}/notes/triage/review.md`
- `{{root}}/map/screen_map.csv`

## Do

1. Apply every finding. You may reject one only with a one-line reason under a heading `Review notes` in `GAPS.md`.
2. Edit the CSV only. Then run `python3 {{skill_dir}}/scripts/render_map.py --csv {{root}}/map/screen_map.csv --out-dir {{root}}/map/` so counts and tables are recomputed.
3. Run `python3 {{skill_dir}}/scripts/coverage.py map --resolved {{root}}/fbux.resolved.json`. It must exit 0.
4. Write `{{root}}/map/intents.csv` with columns `intent,id` (about 10 rows, one per thing a user wants to do, for example "Fix an invoice that is blocked" and the screen id). `render_map.py` turns it into the "When you need to, go to" table. Do not hand-edit the generated tables.

## Output

- Updated `map/screen_map.csv`, `map/SCREEN_MAP.md`, `map/GAPS.md`.
- A list **Applied / Rejected** at the end of your return message (finding, action, reason).

## Limits

- Word cap: 600 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
