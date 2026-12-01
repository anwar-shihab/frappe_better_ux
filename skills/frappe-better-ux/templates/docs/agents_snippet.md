<!-- Paste into the AGENTS.md or CLAUDE.md of the app that you redesign. Project rules win over the skill. -->
## UX work (skill: frappe-better-ux)

- Method: enumerate, decide, challenge, edit. Parallel lanes enumerate; one synthesiser decides; a stronger read-only model challenges; one fixer edits.
- Real screens before design. Every capability claim about Frappe cites `file:line` of the bench source or is marked H.
- All UX work uses the prefix `{{prefix}}` (CSS `.{{prefix}}-*`, JS `{{prefix}}.ux`, throwaway docs `ZZ {{prefix}} Tmp`).
- Never use real customer, tax, bank or personal data in a fixture, screenshot, issue or commit.
- Never rename or take over a core doctype, report or workspace. Prefix your own names.
- Never link to a feature that does not exist. Hide the row.
- User strings follow `{{root}}/docs/microcopy_guide.md`. No internal ids in user strings.
- Design agents write notes and static HTML only. Only a builder agent edits app source, only inside its wave.
- Workers never commit. The orchestrator commits once per finished wave.
- Stop and ask: a file you were not pointed at needs changing; anything destructive; real data in the change.
