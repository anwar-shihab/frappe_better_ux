# Capability matrix: what Frappe really offers

Read this file before you design anything. A design that needs a mechanism the bench
does not have is wasted work. The matrix below was verified on Frappe 16.61.0 and
15.107.0. Frappe changes fast, so run the probe on your own bench first.

Legend:

- **V** = verified in source or on a live bench (file and line given).
- **H** = hypothesis: designed, not run, or not found in source.
- Paths are relative to `frappe/frappe/` inside the bench (`<bench>/apps/frappe/frappe/`).
- Line numbers are for 16.61.0. They drift. Use the grep in the "Verify" column.

## 1. Run the probe first

```bash
python3 skills/frappe-better-ux/scripts/discover.py probe --bench <bench-path> > capabilities.json
```

The probe greps the bench source and does not touch the database. If the script is not
available, run these four checks by hand.

```bash
FR=<bench>/apps/frappe/frappe
grep -n '__version__' $FR/__init__.py                       # version
ls $FR/desk/doctype | grep -E '^(sidebar|dock|workspace_sidebar|custom_html_block|module_onboarding|form_tour)$'
ls $FR/public/js/frappe/ui/components 2>/dev/null | head -40   # v16 component library
grep -c '<symbol' $FR/public/icons/lucide/icons.svg 2>/dev/null   # Lucide icon count
```

Record the answer for every row of the matrix. A row with "no" on the target version
needs the fallback in `v15-fallback.md`.

## 2. Matrix

| Mechanism | v16 | Evidence (16.61.0) | Limits that matter | v15 |
|---|---|---|---|---|
| Workspace blocks: header, paragraph, spacer, card, shortcut, number_card, chart, onboarding, quick_list, custom_block | yes (V) | `public/js/frappe/views/workspace/blocks/index.js:8-28` | `col` is 1 to 12. A name inside a block must exist in the matching child table, or the block fails. | same list |
| Workspace nesting | weak (V) | `desk/doctype/workspace/workspace.py:67` (`parent_page`), `workspace.js:1218` | In v16 the Sidebar groups links. `parent_page` is the legacy tree. A public workspace needs a module (`workspace.py:175`). | `parent_page` is the only nesting |
| Sidebar (module-first) | yes (V) | `desk/doctype/sidebar/sidebar.py:1283,1426`; `boot.py:260`; sync `model/sync.py:18,59` | A module with no shipped Sidebar gets a computed, generic one. See `frappe-v16-navigation.md`. | absent |
| Dock (icon rail) | yes (V) | `desk/doctype/dock/dock.json`; `public/js/frappe/ui/sidebar/dock.js:363`; `model/sync.py:59` | Ship your own icon symbols. | absent |
| Workspace Sidebar doctype | inert (V) | `desk/doctype/workspace_sidebar/workspace_sidebar.py:4` ("inert archive"); `desk/RETIRING.md` | Do not ship it. Older guides still describe it. | absent |
| Desktop Icon grid | retiring (V) | `desk/RETIRING.md` | Used only when Desktop Settings sets the icon-grid page. Ignore it. | exists, different role |
| Number Card: Document Type, Report, Custom | yes (V) | `public/js/frappe/widgets/number_card_widget.js:113,205-215`; `desk/doctype/number_card/number_card.py` | One static colour. No colour by value. No server cache. | same |
| Dashboard Chart: Count, Sum, Average, Group By, Custom, Report | yes (V) | `desk/doctype/dashboard_chart/dashboard_chart.py:93,302,380` (cache key `chart-data:<name>`) | Custom source needs developer mode to create (`dashboard_chart_source.py:40`). | same |
| Custom HTML Block | yes, workspace only (V) | `desk/doctype/custom_html_block/custom_html_block.py:26-30`; `public/js/frappe/dom.js:402` | Open Shadow DOM. Page CSS does not reach inside. Not file-synced. | same doctype, shadow render at `dom.js:375` |
| HTML field in a form | yes (V) | HTML, HTML Editor, Heading, Button field types | Not shadowed. Use Frappe classes. | same |
| `frm.set_intro`, `frm.dashboard.add_comment`, `set_headline` | yes (V) | `public/js/frappe/form/form.js:1786`; `form/dashboard.js:667-692`; `form/layout.js:106` | One message slot. A non-permanent message clears after 10 s. | same |
| Form dashboard: sections, progress, indicators, heatmap | yes (V) | `public/js/frappe/form/dashboard.js` | Good for a per-document status strip. | same |
| Form Tour | yes (V) | `desk/doctype/form_tour`; sync `model/sync.py:18` list | Tours a form, list, page or workspace (driver.js). | same, fewer view types |
| Module Onboarding + Onboarding Step | yes (V) | `desk/doctype/onboarding_step/onboarding_step.json:67` (actions) | Rendered by the `onboarding` block. Needs `allow_roles`. | same |
| `frappe.ui.*` component library | yes (V) | `public/js/frappe/ui/components/` (alert, badge, empty_state, stat_card, stepper, progress, tabs, toast, skeleton, segmented_button, ...) | Some CSS is in a separate bundle. See `design-tokens-and-theming.md`. | absent |
| Form "display type" or wizard | **no** (V) | `core/doctype/doctype/doctype.json` has no such option | Build a guided flow with a Page, Dialog or Single doctype. | same |
| Notification Log + `enqueue_create_notification(dedupe_on=...)` | yes (V) | `desk/doctype/notification_log/notification_log.py:131-150` | `dedupe_on` exists in v16 only. | Notification Log, no `dedupe_on` |
| Lucide icon sprite | yes, about 1860 symbols (V) | `public/icons/lucide/icons.svg` | Names are checked by script, not by eye. | absent (timeless, espresso) |
| App icon sprite hook `app_include_icons` | yes (V) | `hooks.py:56` | Ship your own symbols for the dock. | exists (`hooks.py:36`) |
| Dark theme | yes (V) | `desk.bundle.*.css` token overrides under `[data-theme=dark]` | Tokens invert per theme. | yes |
| RTL | yes (V) | separate compiled RTL bundle | Use logical CSS properties only. | yes |

## 3. Recipes that follow from the matrix

| Goal | Mechanism | Where it is documented |
|---|---|---|
| Replace the generic sidebar | Shipped `Sidebar` JSON plus `Dock` JSON | `frappe-v16-navigation.md` |
| Home page with a hero, cards, charts | Workspace content blocks plus one Custom HTML Block | `workspaces-and-blocks.md` |
| Count that opens a filtered list | Custom Number Card returning `{value, route, route_options}` | `workspaces-and-blocks.md`, `metrics-and-cost-tiers.md` |
| Red, amber, green status | Custom HTML Block (a Number Card has one colour) | `workspaces-and-blocks.md` |
| "Needs attention" banner | Health engine plus one `app_include_js` file | `health-and-notifications.md` |
| Guided setup | Module Onboarding block plus a Page with `frappe.ui.Stepper` | `forms-and-guided-flows.md` |
| 7 / 10 / 30 day views | Custom HTML Block with a segmented control | `metrics-and-cost-tiers.md` |
| v15 equivalent of all the above | Workspace tree, Number Cards on Home | `v15-fallback.md` |

## 4. How to record a capability finding

Use one row per mechanism in your foundation note. Keep the same columns.

```text
| Mechanism | Real on target? (V/H) | file:line | Limit | Fallback |
```

Rules:

- Never write "real" without a file and line, or "H".
- If two sources disagree, the bench source wins. A guide, a blog post or another app
  is a hint only.
- Re-run the probe when the bench is upgraded. Frappe retires doctypes between minor
  versions (see `desk/RETIRING.md`).

## 5. Source of truth order

1. The bench source and a live `bench console` on the target version.
2. The official Frappe skills (names in `README.md` of this folder).
3. Other apps' code (ERPNext, HRMS, regional apps). They show what is possible, not
   what is current. One regional app described the retired Workspace Sidebar model while
   the bench source said "inert".
4. Documentation sites and posts. Use for orientation only.

## 6. Probe output: what `capabilities.json` should hold

Keep the file small, sorted and stable, so two runs on the same bench give the same bytes.

```json
{
  "frappe_version": "16.61.0",
  "doctypes": {"Sidebar": true, "Dock": true, "Workspace Sidebar": {"exists": true, "inert": true},
               "Custom HTML Block": true, "Module Onboarding": true, "Form Tour": true},
  "js": {"ui_components": ["alert", "badge", "stat_card", "stepper"], "ui_alert_primary_action": true},
  "icons": {"lucide_symbols": 1860, "sprite": "public/icons/lucide/icons.svg"},
  "tokens": {"ink-gray-9": true, "surface-base": true, "outline-gray-1": true},
  "evidence": {"Sidebar": "desk/doctype/sidebar/sidebar.py:1283"}
}
```

A downstream rule reads this file, never the prose of a note. For example: if
`doctypes.Sidebar` is false the templates step switches to the workspace tree
(`v15-fallback.md`), and no Sidebar or Dock file is generated.

## 7. Checks you can run by hand for each row

| Row | One-line check |
|---|---|
| Block types | `sed -n 1,30p $FR/public/js/frappe/views/workspace/blocks/index.js` |
| Number Card custom method | `grep -n "route_options" $FR/public/js/frappe/widgets/number_card_widget.js` |
| Chart cache key | `grep -n "chart-data" $FR/desk/doctype/dashboard_chart/dashboard_chart.py` |
| Shadow DOM | `grep -n "attachShadow" $FR/public/js/frappe/dom.js` |
| Custom block privacy | `grep -n "private" $FR/desk/doctype/custom_html_block/custom_html_block.py` |
| Sync lists | `grep -n "IMPORTABLE_DOCTYPES\|APP_ROOTED_DOCTYPES" $FR/model/sync.py` |
| Fixtures run in migrate | `grep -n "sync_fixtures\|sync_dashboards" $FR/migrate.py` |
| Notification dedupe | `grep -n "dedupe_on" $FR/desk/doctype/notification_log/notification_log.py` |
| Form banner | `grep -n "set_intro\|set_headline" $FR/public/js/frappe/form/form.js` |
| Stepper | `grep -n "frappe.ui.Stepper" $FR/public/js/frappe/ui/components/stepper.js` |

## 8. What to do when a row says "no"

| Missing | Do this |
|---|---|
| Sidebar or Dock | Use the workspace tree (`v15-fallback.md`). State it in the handoff. |
| Component library | Use your own layer. Do not import files from a newer Frappe. |
| `dedupe_on` | Own fingerprint dedupe. |
| Lucide | Own sprite through `app_include_icons`. |
| Custom HTML Block | Use workspace Paragraph and Shortcut blocks and Number Cards. Report the loss of colour states. |
| Everything | The app is not on a Frappe desk with workspaces. Stop and ask the owner. |

## 9. Keep the matrix honest

- Add a date and the bench version at the top of your foundation note.
- If a mechanism worked in a mock but was never run on the bench, mark it H and say "mock
  only".
- A reviewer (lens B in `review-lenses.md`) re-opens every file and line you cite.
