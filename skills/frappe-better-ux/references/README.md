# References

Facts and recipes behind the `frappe-better-ux` skill. Read the file that matches your
current phase. Each file marks claims **V** (verified in source or on a live bench) or **H**
(hypothesis, not run). Evidence paths are relative to `frappe/frappe/` in the bench and were
checked on Frappe 16.61.0 and 15.107.0. Line numbers drift: run the "verify" commands on
your own bench.

## Index

| File | Phase | Read it to |
|---|---|---|
| `capability-matrix.md` | 1, 4 | learn what the bench really offers before you design |
| `frappe-v16-navigation.md` | 4, 9 | ship a Sidebar and a Dock; avoid the retired model |
| `workspaces-and-blocks.md` | 4, 5, 9 | build Home and hubs, number cards, charts, Custom HTML Blocks |
| `forms-and-guided-flows.md` | 5, 9 | add banners and guided setup without a wizard type |
| `design-tokens-and-theming.md` | 4, 5, 9 | use tokens, dark mode, RTL, icons and components |
| `controls-spec.md` | 4, 5, 8, 9 | draw buttons, pills, rows, banners and steppers one way; lint mocks (`ui_lint.js`) |
| `health-and-notifications.md` | 4, 5 | design the "needs attention" engine |
| `metrics-and-cost-tiers.md` | 4, 6 | choose numbers, cost tiers, snapshots, trends |
| `categorisation-rubric.md` | 3 | group screens by how people work (rules R01 to R14) |
| `navigation-heuristics.md` | 4, 5 | decide tree, Home and hub layout |
| `copy-and-voice.md` | 5, 8 | write labels, errors, empty states, formats |
| `capture-states.md` | 2, 10 | enumerate states, run Playwright, operate benches |
| `orchestration-sizing.md` | 0, 4 to 8 | size and order the agent swarm |
| `review-lenses.md` | 8, 10 | run the three independent reviews |
| `pitfalls.md` | all | sweep known mistakes at the end of each wave |
| `v15-fallback.md` | 9, 10 | degrade to Frappe v15 |

## Reading order for a new app

1. `capability-matrix.md` (run the probe).
2. `categorisation-rubric.md` and `capture-states.md` (inventory).
3. `frappe-v16-navigation.md`, `workspaces-and-blocks.md`, `navigation-heuristics.md`.
4. `design-tokens-and-theming.md`, `controls-spec.md`, `copy-and-voice.md`.
5. `health-and-notifications.md`, `metrics-and-cost-tiers.md`, `forms-and-guided-flows.md`.
6. `review-lenses.md`, `v15-fallback.md`, `pitfalls.md`.

## Conventions

- Placeholders: `{{app}}`, `{{module}}`, `{{prefix}}` are template placeholders. Replace
  them. Names like "Acme Rent" are fictional.
- Numbers such as 7 sections, 24 characters, 14 days, 45 days are OPINION from one case
  study. Treat them as config defaults, not law.
- Precedence when sources disagree: project rules (AGENTS.md, CLAUDE.md) > this skill >
  the official Frappe skills > guides and blog posts. Bench source beats all of them for
  facts about the bench.

## Bibliography

### Frappe source (read on the target bench)

| Topic | Path under `apps/frappe/frappe/` |
|---|---|
| Sidebar model, computed sidebar, slug rules | `desk/doctype/sidebar/sidebar.py` |
| Sidebar Item, Dock, Dock Item fields | `desk/doctype/sidebar_item/`, `desk/doctype/dock/`, `desk/doctype/dock_item/` |
| Retired model | `desk/doctype/workspace_sidebar/workspace_sidebar.py`, `desk/RETIRING.md` |
| Boot payload | `boot.py` (`module_sidebars`, `extend_bootinfo`) |
| File sync on migrate | `model/sync.py`, `utils/dashboard.py`, `utils/fixtures.py`, `migrate.py` |
| Dock UI | `public/js/frappe/ui/sidebar/dock.js` |
| Workspace and block types | `desk/doctype/workspace/`, `public/js/frappe/views/workspace/blocks/` |
| Number Card | `desk/doctype/number_card/`, `public/js/frappe/widgets/number_card_widget.js` |
| Dashboard Chart and source | `desk/doctype/dashboard_chart/`, `desk/doctype/dashboard_chart_source/` |
| Custom HTML Block and shadow DOM | `desk/doctype/custom_html_block/`, `public/js/frappe/dom.js` |
| Onboarding | `desk/doctype/module_onboarding/`, `desk/doctype/onboarding_step/` |
| Form banner, dashboard | `public/js/frappe/form/form.js`, `form/dashboard.js`, `form/layout.js` |
| Components | `public/js/frappe/ui/components/` |
| Icons | `public/icons/lucide/icons.svg`, `public/icons/espresso/icons.svg`, `hooks.py` (`app_include_icons`) |
| Theme | `public/js/frappe/ui/theme_switcher.js`, compiled `sites/assets/frappe/dist/css/desk.bundle.*.css` |
| Notifications | `desk/doctype/notification_log/notification_log.py` |

Good patterns to copy: `apps/erpnext/erpnext/<module>/sidebar/`, `.../workspace/`,
`.../dock/erpnext/erpnext.json`, `.../dashboard_chart/`, `.../number_card/`.

### Official Frappe skills (read by name, nothing copied here)

The repository `frappe/skills` has no licence file in the version we read, so this skill
links by name only. Skills used as style and judgment references: `ui-design`,
`review-ui-states`, `frappe-app-dev`, `code-style`, `frappe-code-review`, `guard-review`,
`deep-app-audit`, `technical-writing`, `ship-it`, `fix-issue`,
`resolve-backport-conflicts`. Clone the repository and open each `SKILL.md`.

### Method sources

- The case study in `examples/` (a regional compliance app taken from forms and shortcuts to
  a product-like desk).
- Playwright documentation for contexts, request API login and dialog events.
- The tiers, rubric and review lenses in this folder came from that run. They are OPINION
  until measured on your app.
