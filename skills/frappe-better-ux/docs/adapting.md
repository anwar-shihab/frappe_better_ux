# Adapting the skill to your app

The defaults assume a normal Frappe app on v16 with a v15 fallback. These
recipes cover the other cases.

| Situation | What to do |
|---|---|
| The app has no workspaces | Discovery sets `workspace_count: 0`. Triage emits the gap `workspace-not-a-hub`. The navigation unit designs from scratch. |
| Several apps | Set `apps: [a, b]`. One sidebar per module. One dock entry per app. Give each app its own prefix or share one. |
| v15 only | Set `target: {version: 15, fallback: null}`. The probe drives templates to `workspace_v15_tree.json` (workspace tree with `parent_page`). No sidebar or dock files. Counts become number cards on Home. |
| v16 only | Set `fallback: null`. Skip parity and the second capture. |
| Custom desk pages, www routes or web forms | Add them under `surfaces_extra` or let discovery find them (`kind: page`, `web_form`, `www`). They are captured by route and categorised with the same rubric. Rule R12 (reachability) applies. |
| No calendar in the domain | Drop `cycle_close` from `categories`. |
| A different set of categories | Edit the `categories` list. Rename a label with `*_label`. Add `{id, question, frequency}` for a new one. It sorts before `admin_tools`. |
| No benchmark app | Set `reference_app: null`. The benchmark unit is not created. |
| No Playwright | Do a metadata-only inventory. Take screenshots by hand and register them in `status/screenshots.jsonl`. The phase 2 gate is "manual screenshots registered". |
| No second bench | No parity check, no fallback capture. |
| Right-to-left language | Set `capture.rtl_lang` (for example `ar`). Capture one pass per state with a throwaway user in that language. |
| Large app (hundreds of doctypes) | Split lanes by module. Keep each lane under about 30 minutes. Raise `max_workflows` only if RAM allows. |
| Only an audit, no redesign | Run phases 0 to 3. The screen map and GAPS are the deliverable. |
| Only a new sidebar | Run phases 0, 1, 4 (navigation lane only) and 9 with the `sidebar.json` and `dock.json` templates. |
| Regulated domain | Put the evidence rules in `project_rules`. Add a rule "no rule id in a user string" to the preamble through `notice`. |

## Extending the skill

- A new role: add `templates/roles/<name>.md` with sections Inputs, Do, Output
  structure and a word cap. Reference it from `units.yaml`.
- A new rule in triage: add one row to the rule table in `triage.py` with an id
  and a test.
- A new surface kind: add its states to `plan_states.py` and its row to
  `docs/rubrics.md`.
- Keep the stage DAG editable but do not remove the review step.

## What is app-specific in the original run

Do not copy: the domain rules, the report names, the role names, the prefix,
the seed company, the thresholds that depended on a regulator calendar.
Generic: the stages, the schema, the status words, the rule table, the review
axes, the gap taxonomy, the health engine pattern, the build-wave merge.
