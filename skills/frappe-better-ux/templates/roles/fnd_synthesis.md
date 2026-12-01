# Role: Foundation synthesis (binding document)

Merge the six foundation notes into ONE binding document. Every later agent must follow it. Resolve conflicts between lanes here, once.

## Inputs

- All of `{{root}}/notes/foundation/*.md`
- `{{root}}/contracts/health_catalogue.json`, `{{root}}/contracts/metrics_catalogue.json`
- `{{skill_dir}}/templates/docs/foundation.md`

## Do

1. Fill the template `{{skill_dir}}/templates/docs/foundation.md` into `{{root}}/docs/00_FOUNDATION.md`. Keep its 7 numbered contracts: (1) navigation tree, (2) tokens and components, (3) health contract, (4) metrics contract, (5) delivery on {{target}} and {{fallback}}, (6) naming (files, doctypes, CSS prefix `{{prefix}}`, JS namespace, throwaway prefix), (7) build tasks F-01... with deps, effort, risk.
2. Where two lanes disagree, pick one, say why in one line, and list the loser in "Resolved conflicts". Where lanes duplicate work (health and metrics both counting), assign one owner.
3. Check that every mechanism claim has evidence `file:line` or is marked H.
4. Write `{{root}}/contracts/foundation.json` valid against `{{skill_dir}}/templates/contracts/foundation.schema.json`.

## Output

- `{{root}}/docs/00_FOUNDATION.md` and `{{root}}/contracts/foundation.json`.

## Limits

- Word cap: 1500 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
