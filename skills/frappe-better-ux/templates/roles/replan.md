# Role: Re-plan

Apply the three reviews and produce the first-release slice. You are the only editor of plans.

## Inputs

- `{{root}}/notes/review_product.md`, `review_frappe.md`, `review_a11y.md`
- `{{root}}/plans/`, `{{root}}/contracts/`
- `{{skill_dir}}/templates/docs/first_release_slice.md`

## Do

1. Apply each finding or record a rejection reason in a section `Review notes` of the file you changed. Every blocker and high finding must be closed or rejected.
2. Re-shoot mock-ups that reviewers marked weak, using the same method as the mock-up role.
3. If a contract changed, re-run `python3 {{skill_dir}}/scripts/swarmkit.py waves` and keep `BUILD_WAVES.json` in sync.
4. Write `{{root}}/plans/FIRST_RELEASE_SLICE.md` from the template: tasks, file owners, acceptance tests, what is explicitly left out.

## Output

- Edited plans and contracts, `{{root}}/plans/FIRST_RELEASE_SLICE.md`. Return: applied findings, rejected findings with reasons, open questions.

## Limits

- Word cap: 1200 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
