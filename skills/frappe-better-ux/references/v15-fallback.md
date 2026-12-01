# v15 fallback

v16 is the design target. v15 must degrade gracefully, never break. This file lists, per
mechanism, what changes on Frappe v15 (15.107.0 checked). Always run the probe on the actual
v15 bench: minor versions differ.

## 1. Summary table

| Area | v16 | v15 fallback | Status |
|---|---|---|---|
| Left navigation | `Sidebar` + `Dock` JSON | Workspace tree with `parent_page` (Home plus children), icon as feather name or emoji name, same labels | V (doctypes absent: `ls desk/doctype`) |
| Counts on rows | sidebar JS pills | Number Cards on Home | H |
| Workspace blocks | all ten block types | same list | V |
| Number Card, Dashboard Chart, Chart Source | yes | same | V |
| Custom HTML Block + shadow render | yes | same doctype and shadow render (`public/js/frappe/dom.js:375`) | V; H on the desk-CSS link |
| Module Onboarding, Form Tour | yes | same, fewer view types | V |
| `frappe.ui.*` components | yes | absent; use `.indicator-pill`, `.alert`, `.frappe-card` and your own layer | V |
| `frappe.ui.alert` banner | yes | `frm.set_intro`; one slot, so show the worst plus "and N more" | V |
| `frappe.ui.Stepper` | yes | own `<ol>` stepper, or tabs | V |
| `enqueue_create_notification(dedupe_on=)` | yes | `Notification Log` without `dedupe_on`; dedupe by fingerprint yourself | V |
| Lucide icons | 1860 symbols | `timeless` and `espresso` sprites only; or your own via `app_include_icons` (`hooks.py:36`) | V |
| Dark mode, RTL | yes | yes | V |
| Dock duotone icons | yes | none | V |
| Desktop icon grid | retiring | the home screen on v15 in many sites; leave it alone | H |

## 2. Shipping the fallback

### Workspace tree

Ship a second JSON for v15 (`workspace_v15_tree.json`):

- Home: `parent_page: ""`, `public: 1`, `module`, `icon` (feather name).
- Each hub: `parent_page: "<Home name>"`.
- Counts that would be sidebar pills become Number Cards on Home.
- Keep the same labels and order as the v16 Sidebar.

### Guard by version

A v16 `sidebar/` or `dock/` folder in an app that is also installed on v15 must not break
import. In the case study the plan was to keep v16 files on the `develop` branch and the v15
tree on the `version-15` branch (one git worktree each). Both approaches work (H: the single
branch guard was not tested). Check on a clean v15 bench: `bench migrate` is silent and the
app installs.

Rule for a single codebase: a patch or `after_migrate` function that creates the v15 tree
runs only when `frappe.db.exists("DocType", "Sidebar")` is false.

```python
def after_migrate():
    if frappe.db.exists("DocType", "Sidebar"):
        return  # v16: Sidebar and Dock JSON handle navigation
    ensure_v15_workspace_tree()
```

### Components

- Banners: use `frm.set_intro` and a Custom HTML Block panel on the workspace.
- Stat tiles, pills, check rows: your own `.{{prefix}}-*` layer (see
  `design-tokens-and-theming.md`). It uses the v15 fallback variables.
- Icons: pick names present in both sprites or ship your own symbols.
- Notifications: add your own dedupe because `dedupe_on` does not exist.

## 3. Test matrix

| Check | v16 | v15 |
|---|---|---|
| `bench migrate` clean | required | required |
| Home loads, no console error | light, dark, RTL | light |
| Every sidebar or tree row opens a page | yes | yes |
| Number cards show data | yes | yes |
| Custom HTML Block renders | yes | yes (verify shadow styles) |
| Banner shows | `frappe.ui.alert` | `set_intro` |
| App tests | pass | pass |

Capture both versions with the same plan (see `capture-states.md`). Compare pairs with
`parity.js`: layout differences are cosmetic, missing data is functional.

## 4. v15-only target

Set `target.version: 15` and `fallback: null`. The probe drives the templates: the Home and
hub files use the workspace tree, and no dock or sidebar files are generated.

## 5. Backports

When a change must land on both branches, use one commit per branch and keep the file lists
identical where the mechanism is shared. The Frappe `resolve-backport-conflicts` skill covers
Mergify conflict markers. Do not cherry-pick v16-only files (Sidebar, Dock) onto v15.

## 6. Example: Home workspace for v15 (fictional app)

```json
{
  "doctype": "Workspace",
  "name": "Acme Rent Home",
  "label": "Acme Rent",
  "module": "Acme Rent",
  "public": 1,
  "parent_page": "",
  "icon": "home",
  "content": "[{\"id\":\"h1\",\"type\":\"header\",\"data\":{\"text\":\"Today\",\"col\":12}},{\"id\":\"n1\",\"type\":\"number_card\",\"data\":{\"number_card_name\":\"Rent due this week\",\"col\":4}}]",
  "number_cards": [{"number_card_name": "Rent due this week", "label": "Rent due this week"}]
}
```

A hub for v15 is the same shape with `"parent_page": "Acme Rent Home"`. Run `bench migrate`, then
open the desk: the hubs appear as children of Home in the workspace sidebar.

## 7. What not to do on v15

- Do not call `frappe.ui.alert`, `frappe.ui.stat_card`, `frappe.ui.Stepper`: they do not
  exist. Guard with `if (frappe.ui && frappe.ui.alert)` and fall back, or do not call them.
- Do not use Lucide names in a workspace `icon` without checking: on v15 the icon field takes
  names from the older sprites (H: confirm on your bench).
- Do not rely on `dedupe_on`.
- Do not assume the sidebar markup of v16. Keep selectors in config.
- Do not run v16 template generators (Sidebar, Dock) on a v15 target. The probe result
  (no `Sidebar` doctype) must switch the generators to the tree.

## 8. How to find v15 differences quickly

```bash
V15=<bench15>/apps/frappe/frappe
V16=<bench16>/apps/frappe/frappe
diff <(ls $V15/desk/doctype) <(ls $V16/desk/doctype)          # doctypes present on one side only
diff <(ls $V15/public/js/frappe/ui) <(ls $V16/public/js/frappe/ui)
diff <(ls $V15/public/icons) <(ls $V16/public/icons)
```

Record the result in the capability note under "v15 equivalent".
