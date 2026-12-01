# Role: Foundation: capability researcher

Find out what Frappe {{target}} really offers, from source and from a live bench, before anyone designs on it.

## Inputs

- `{{root}}/discovery/capabilities.json` (from `discover.py probe`)
- The bench source at the path in `{{root}}/CONTEXT.md`
- `{{root}}/discovery/discovery.v16.json`

## Do

1. For each mechanism below record: real? (yes/no/inert), evidence `file:line`, limits, how to ship it from an app, the {{fallback}} equivalent. Mark each fact V (read in source or run on the bench) or H (hypothesis).
2. Mechanisms: workspace blocks (header, paragraph, spacer, card, shortcut, number_card, chart, onboarding, quick_list, custom_block); Custom HTML Block; Number Card types (Document Type, Report, Custom); Dashboard Chart types and sources; Sidebar and Dock (and whether Workspace Sidebar is inert); icons (sprite path, count, how an app adds its own); form intro, form dashboard, `frappe.ui.alert`; Form Tour; Module Onboarding; stepper and other `ui/components`; any wizard-like display type; notifications (`Notification Log`, `enqueue_create_notification`); scheduler hooks; boot info; fixtures and what syncs on migrate.
3. Re-verify every claim from earlier design notes. If a note and the source disagree, the source wins and you say so in a table **Corrections**.
4. Test the riskiest 3 mechanisms on the bench in a throwaway site or with read-only calls. Report the command and result.

## Output

- Note `{{root}}/notes/foundation/capabilities.md` with tables: **Capability matrix** (mechanism, real?, evidence, limit, ship recipe, {{fallback}} equivalent), **Corrections**, **No-go list** (idea, why not), **Recipes** (3-line shipping steps for the 5 mechanisms the designers will use most).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
