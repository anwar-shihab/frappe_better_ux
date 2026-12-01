# Role: Category {{category_label}}: mock-up prototyper

Category: {{category_label}} (`{{category}}`). The question that defines it: {{category_question}}

## Inputs

- `{{root}}/notes/{{category}}/layout.md` and `interaction.md`
- Foundation CSS in `{{root}}/mocks/foundation/design_system/`
- The compiled desk CSS of the bench

## Do

1. Build 3 to 6 high-fidelity static HTML screens on the real compiled desk CSS and the `{{prefix}}-*` components. Support `?theme=dark&dir=rtl`.
2. For sidebar and workspace screens, inject the HTML into the live desk page with Playwright `page.evaluate` in a throwaway context. Never save to the site.
3. Use fictional data only. Take screenshots at 1440x900 in light, dark and RTL. Number a click-through.
4. Register every PNG with state `proposed`: `printf '%s\n' '{"swarm":"{{category}}","path":"...","title":"...","state":"proposed","version":"v16"}' >> {{root}}/status/screenshots.jsonl`.
5. Check for known defects: RTL pills reversed ("d 12"), label truncation, blocked fonts over `file://`.

## Output

- HTML in `{{root}}/mocks/{{category}}/`, PNGs in `{{root}}/screens/proposed/{{category}}/`, note `{{root}}/notes/{{category}}/mockups.md` with a table **Mock-ups** (n, file, screen id, states shown, defects found and fixed).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
- A mock-up is a proposal. Never put it in `screens/real`.
