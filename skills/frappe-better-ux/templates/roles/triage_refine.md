# Role: Triage refinement

Complete the screen map. A script has already proposed a category for every surface; you fix the uncertain rows and write the text columns.

## Inputs

- `{{root}}/map/screen_map.csv` (from `triage.py`; columns `id,category,also_used_in,name,kind,status,primary_user,frequency,where,purpose,why,rule_id,confidence,reachable_from_workspace,lane,notes`)
- `{{root}}/discovery/discovery.v16.json`
- Screenshots under `{{root}}/screens/real/`
- `{{skill_dir}}/templates/config/categories.yaml` rubric (copied to `{{root}}/categories.yaml`)

## Do

1. Keep the CSV as the only source. Edit rows in place. Never retype counts.
2. For every row with `confidence` below `high`, ask the rubric questions in order. The first "yes" wins. Primary category = where the user does the work.
3. Write `purpose` (one sentence, user words) and `why` (one sentence: which rubric answer) for every row. Fill `primary_user` from the persona list: {{personas}}.
4. Apply the status vocabulary: built, partly, doc-only, mock-only, planned. "partly" only when one row has a built half and an unbuilt half.
5. Apply the dedupe rules: join built and mock twins; one row per form section group; same field named twice is one row with `also_used_in`; same concept at two scopes is two rows that name each other.
6. Do not invent surfaces to fill a category. An empty category is a finding: say so in `notes`.
7. Run `python3 {{skill_dir}}/scripts/coverage.py map --resolved {{root}}/fbux.resolved.json`. It must report zero unmapped built surfaces.

## Output

- Edited `{{root}}/map/screen_map.csv`.
- Note `{{root}}/notes/triage/refine.md` with tables: **Changed rows** (id, old category, new category, reason), **Open questions** (id, question), **Gaps seen** (taxonomy name, evidence).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
- Write the CSV with the same column order and a stable sort by `id`. Do not edit any other file.
