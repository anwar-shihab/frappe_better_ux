# Role: Foundation: design system

Define the component layer for {{app}}: CSS with prefix `{{prefix}}`, built only on Frappe CSS variables.

## Inputs

- `{{root}}/notes/foundation/capabilities.md`
- The compiled desk CSS from the bench (find the bundle name in the `/app` page source)
- `{{skill_dir}}/templates/frappe/ux_tokens.css` and `components.css` as the starting point

## Do

1. Verify every CSS variable you use in the compiled bundle. Give the v16 name and the {{fallback}} fallback name in a table. Alias them once on a root class (`--{{prefix}}-*`).
2. Specify 13 components: hero, stat tile, deadline card, pill, check row, steps, callout, empty state, key-value list, mini chart, timeline, segmented control, skeleton. For each: structure, props, tones (ok, warn, bad, info), a11y, RTL, dark.
3. Rules: logical properties only; colour is never the only signal; `textContent`, not `innerHTML`, for data; motion off under `prefers-reduced-motion`; no emoji; SVG icons only.
4. Write a small JS helper API (`{{prefix}}.ux.*`) and a gallery page: light and dark, LTR and RTL.
5. Write the voice guide (see `{{skill_dir}}/templates/docs/microcopy_guide.md`) and fix formats for money, dates, periods and durations.
6. Remember the Custom HTML Block renders in a shadow root: page CSS does not reach it. The delivery matrix says how CSS reaches pages, blocks and forms.

## Output

- Note `{{root}}/notes/foundation/design_system.md` with tables: **Tokens** (role, v16, {{fallback}}, verified where), **Components**, **Delivery matrix** (surface, how CSS arrives), **Voice**. Files under `{{root}}/mocks/foundation/design_system/` (CSS, gallery HTML).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
