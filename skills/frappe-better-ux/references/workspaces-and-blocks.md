# Workspaces, blocks, cards, charts and Custom HTML Blocks

How to build a product-like Home and hub pages from what Frappe ships. Facts are V
(verified, Frappe 16.61.0) unless marked H. Paths are relative to `frappe/frappe/`.

## 1. Architecture: one Home plus one hub per category

| Page | Purpose | Blocks (max 12 per page) |
|---|---|---|
| Home | Answer "what needs me now?" | Header, hero or readiness panel (Custom HTML Block), 3 to 4 number cards, one chart, activity list |
| Hub per usage category | Everything for one kind of work | Header, shortcuts, 2 to 3 cards owned by this hub, one report or list link block, "Back to Home" |

Rules:

- Each hub owns distinct numbers. Never repeat the same card on two pages.
- Every hub starts with a header block and ends with a "Back to Home" shortcut.
- The v16 Sidebar groups the pages (see `frappe-v16-navigation.md`). Do not build a deep
  `parent_page` tree on v16. v15 needs the tree (see `v15-fallback.md`).
- Core doctypes appear only as filtered shortcuts or filtered rows, never renamed.

## 2. Workspace content

A Workspace stores its layout as a JSON string in `content` plus child tables that hold the
named items. A block whose name has no matching child row fails to render.

Block types (`public/js/frappe/views/workspace/blocks/index.js:8-28`):
`header`, `paragraph`, `spacer`, `card`, `shortcut`, `number_card`, `chart`, `onboarding`,
`quick_list`, `custom_block`.

| Block `type` | `data` keys | Child table that must hold the name |
|---|---|---|
| header | `text`, `col` | none |
| paragraph | `text`, `col` | none |
| spacer | `col` | none |
| shortcut | `shortcut_name`, `col` | `shortcuts` |
| number_card | `number_card_name`, `col` | `number_cards` |
| chart | `chart_name`, `col` | `charts` |
| card | `card_name`, `col` | `links` (a Card Break row) |
| onboarding | `onboarding_name`, `col` | field `module_onboarding` |
| quick_list | `quick_list_name`, `col` | `quick_lists` |
| custom_block | `custom_block_name`, `col` | `custom_blocks` |

**Matching rule (V):** the name in a block (`number_card_name`, `chart_name`, `shortcut_name`,
`custom_block_name`, ...) is compared with the `label` of a row in the matching child table
(`public/js/frappe/views/workspace/blocks/block.js:8-12`). For Number Card and Custom Block
rows the child has only `number_card_name` / `custom_block_name` and `label`. Keep `label`
equal to the name in the block, or the block shows nothing and no error appears.

Example `content` value (a JSON string inside the workspace JSON):

```json
[
  {"id": "h1", "type": "header", "data": {"text": "<span class=\"h4\">Today</span>", "col": 12}},
  {"id": "b1", "type": "custom_block", "data": {"custom_block_name": "{{prefix}} Home Hero", "col": 12}},
  {"id": "n1", "type": "number_card", "data": {"number_card_name": "{{prefix}} Invoices To Fix", "col": 4}},
  {"id": "c1", "type": "chart", "data": {"chart_name": "{{prefix}} Monthly Totals", "col": 12}},
  {"id": "s1", "type": "shortcut", "data": {"shortcut_name": "Back to Home", "col": 3}}
]
```

Shipping a workspace: `<app>/<module_scrub>/workspace/<name>/<name>.json`, `public: 1`,
`module: <Module>`. A public workspace without a module is refused
(`desk/doctype/workspace/workspace.py:175`). Synced on `bench migrate`
(`model/sync.py:18`). Do not add a separate "ensure workspace" function: sync is enough.

Verify with ERPNext as the pattern: `erpnext/erpnext/buying/workspace/buying/buying.json`.

## 3. Number Cards

Three types: Document Type, Report, Custom.

Custom type in a standard card file (`<module>/number_card/<name>/<name>.json`):

```json
{
  "doctype": "Number Card",
  "name": "{{prefix}} Invoices To Fix",
  "label": "Invoices to fix",
  "type": "Custom",
  "method": "{{app}}.api.cards.invoices_to_fix",
  "is_standard": 1,
  "is_public": 1,
  "module": "{{module}}",
  "show_percentage_stats": 0,
  "color": "#2563eb"
}
```

The method (whitelisted) returns a number, or an object. The widget reads `value`, `route`
and `route_options` (`public/js/frappe/widgets/number_card_widget.js:113,205-215`).

```python
@frappe.whitelist()
def invoices_to_fix() -> dict:
    count = frappe.db.count("Sales Invoice", {"docstatus": 0, "my_flag": 1})
    return {"value": count, "route": ["List", "Sales Invoice"], "route_options": {"my_flag": 1}}
```

Facts and limits (V):

- The route in the return value makes the card click through to the exact filtered list.
- The colour is one static hex. There is no red or green by value.
- There is no server cache. Each card is one call per page load. Keep the method T0 or T3
  (see `metrics-and-cost-tiers.md`).
- Standard cards sync through `sync_dashboards` on migrate (`utils/dashboard.py:91-121`,
  called at `migrate.py:186`). They are **not** in the importable-doctype list.
- Percentage stats (`show_percentage_stats`, `stats_time_interval`) work for Document Type
  cards. A Custom card has no native arrow (H for a workaround: put the delta in the label).
- Words on the card say what to do: "7 invoices need a category", not "Count: 7".
- Zero is a result. Show "All clear". A missing value shows "No data yet".

## 4. Dashboard Charts

| `chart_type` | Source of data | Notes |
|---|---|---|
| Count, Sum, Average | One doctype, filters, timespan, time interval | Native, fastest to build |
| Group By | One doctype, one field | Ignores sign rules. Do not use on mixed sign amounts. |
| Report | A Script or Query Report, `use_report_chart` | Reuses a report's chart |
| Custom | `Dashboard Chart Source` + `<module>/dashboard_chart_source/<name>/<name>.py` | `get(...)` whitelisted; use `@cache_source` |

- Chart shapes: Line, Bar, Percentage, Pie, Donut, Heatmap.
- Results are cached in Redis under `chart-data:<name>` (`dashboard_chart.py:380` shows the
  delete). The refresh button bypasses it.
- Creating a Dashboard Chart Source needs developer mode (`dashboard_chart_source.py:40`).
  Ship the source files in the app, then `migrate` imports them.
- Set `empty_state_message` (ERPNext does). Say what the chart shows in one plain sentence.
- A native chart cannot offer arbitrary windows ("last 10 days"). Use a Custom HTML Block
  with a segmented control for that.

## 5. Custom HTML Block

Fields: `html`, `script`, `style`, `roles`, `private`
(`desk/doctype/custom_html_block/custom_html_block.json`). The doctype is the same on v15.

How it renders (`public/js/frappe/dom.js:402-440`):

1. The block becomes a custom element with an **open Shadow DOM**.
2. `desk.bundle.css` is linked inside the shadow root. Frappe classes and CSS variables work.
3. `html` goes through `frappe.dom.remove_script_and_style`. `<script>`, `<style>` and
   `<link>` in the `html` field are removed. Put CSS in `style`, JS in `script`.
4. `script` runs in an IIFE that defines `root_element` (the shadow root). Use
   `root_element.querySelector(...)`, never `document.querySelector`. `frappe.call` works.
5. **Page-level app CSS does not reach inside.** The app CSS must be pasted in the `style`
   field of every block that uses it.
6. `private` is forced to 1 unless the user has Administrator, System Manager or Workspace
   Manager (`custom_html_block.py:30`). A fixture owned by an admin keeps it public.
7. It works only on a workspace page. A form cannot host it.

### Shipping a Custom HTML Block

It is not synced from a folder. Two options:

```python
# hooks.py: fixtures (runs in migrate, utils/fixtures.py, migrate.py:180)
fixtures = [{"dt": "Custom HTML Block", "filters": [["name", "like", "{{prefix}} %"]]}]
```

or a patch that calls `frappe.get_doc({...}).insert()`. Then:

1. Add a row to the workspace `custom_blocks` child table: `custom_block_name`, `label`.
2. Add `{"type": "custom_block", "data": {"custom_block_name": "<name>", "col": 12}}` to
   the workspace `content`.

### One source, many blocks

Keep one `ux.css` and one `ux.js`. A build script writes them into each block's fixture.
Add one test that asserts every copy equals the source (roughly 9 KB each in the case
study). The template `templates/frappe/blocks/build_blocks.py` does this.

```bash
python3 skills/frappe-better-ux/templates/frappe/blocks/build_blocks.py --check   # exit 1 if a copy drifts
```

### Safe block code

- Use `textContent` for data. Never `innerHTML` with server strings.
- Wrap the data call in try/catch and render a calm empty state on failure.
- Respect `prefers-reduced-motion`.
- Do not call any T2 method here (see `metrics-and-cost-tiers.md`).

## 6. Onboarding block

`Module Onboarding` + `Onboarding Step` records, referenced by the workspace field
`module_onboarding` and an `onboarding` block. Step actions
(`onboarding_step.json:67`): Create Entry, Update Settings, Show Form Tour, View Report,
Go to Page, View Docs, Complete Onboarding. `Update Settings` completes by itself when a
field equals a value. Set `allow_roles`. See `forms-and-guided-flows.md` for the pattern.

## 7. Verification

- After `bench migrate`, open each workspace on both benches. Check the browser console is
  clean and no block shows a red "not found" message.
- For each block name, query the child table:
  `frappe.get_doc("Workspace", "<name>").get("custom_blocks")`.
- Take screenshots in light, dark and RTL (see `capture-states.md`).
- Remember: if a block silently shows nothing, the name in `content` does not match the
  child table.

## 8. Generic or app-specific

Generic: everything above. App-specific: block names, the numbers on the cards, the
categories that name the hubs. A hub exists only when a category has at least three real
surfaces; otherwise fold it into Home.
