# Role: Review lens: Frappe feasibility

Verify the plan against the framework source. Find what will not work.

## Inputs

- `{{root}}/plans/MASTER_PLAN.md`, `BUILD_WAVES.json`, `{{root}}/contracts/*.json`
- `{{root}}/notes/foundation/capabilities.md`
- The bench source

## Do

1. Verify every mechanism claim in the contracts against the source with `file:line`. List claims that are false, stale or unproven.
2. Check: page-load cost (any T2 on load?), permissions (every whitelisted method checks them; a role-only user test exists), upgrade and uninstall safety, migrate behaviour, fixtures versus file sync, core-name collisions (report names, workspace names, doctype slugs equal to a sidebar title), {{fallback}} realism, effort estimates, and file ownership conflicts between waves.
3. Run the 5 riskiest claims on the bench if you can do so read-only.
4. Common output: findings with severity (blocker, high, medium, low), where, issue, concrete fix; then "5 things to take it from good to exceptional".
5. Read-only. Use the stronger model. Do not edit any plan.

## Output

- Note `{{root}}/notes/review_frappe.md`: tables **Claim checks** (claim, evidence, verdict) and **Findings**.

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
