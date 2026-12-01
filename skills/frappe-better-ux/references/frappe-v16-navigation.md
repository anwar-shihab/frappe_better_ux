# Frappe v16 navigation: Sidebar, Dock, Workspace

This file explains how the v16 desk builds its left navigation, and how an app ships
its own. Facts are V (verified, Frappe 16.61.0) unless marked H. Paths are relative to
`frappe/frappe/`. Verify on your bench before you rely on a line number.

## 1. The model in one picture

```text
Dock (icon rail, one entry per Sidebar)  ->  Sidebar (module-first tree of links)
                                                 |-> Link -> Workspace | DocType | Report | Page | Dashboard | URL
                                                 |-> Section Break, Spacer
Workspace (page of blocks) is the "Home" a Sidebar opens first.
```

- `bootinfo.module_sidebars` carries the sidebars to the browser (`boot.py:260,671`).
- A module with no shipped Sidebar gets a **computed** one: workspace and doctypes flat,
  reports, dashboards and pages in sections (`desk/doctype/sidebar/sidebar.py:1283`
  `generate_items`, `:1426` `build_computed_base`). The header icon is the icon of the
  workspace named like the module, else `hammer` (`:1221`). It works, but it looks generic
  and ungrouped. This is the first thing to replace.
- `Workspace Sidebar` and `Desktop Icon` belong to the retired model.
  `desk/doctype/workspace_sidebar/workspace_sidebar.py:4` says "inert archive", and
  `desk/RETIRING.md` lists the icon grid for removal. Older guides and some regional apps
  still describe them. **Trust the bench source over any guide.** Do not ship them.

## 2. Ship a Sidebar

Path (module-rooted): `<app>/<module_scrub>/sidebar/<name>/<name>.json`. Synced on
`bench migrate` (`model/sync.py:18` lists `("desk", "sidebar")`). A sidebar may also be
rooted at the app (`sync.py:59`, `APP_ROOTED_DOCTYPES`). Use the module path, as ERPNext does
(`erpnext/erpnext/buying/sidebar/buying/buying.json`).

```json
{
  "doctype": "Sidebar",
  "module": "{{module}}",
  "title": "{{module}}",
  "header_icon": "layout-dashboard",
  "standard": 1,
  "app": "{{app}}",
  "items": [
    {"type": "Link", "label": "Home", "link_type": "Workspace", "link_to": "{{module}} Home", "icon": "house"},
    {"type": "Section Break", "label": "Day to day", "icon": "list-checks", "collapsible": 1},
    {"type": "Link", "label": "Invoices to fix", "link_type": "DocType", "link_to": "Sales Invoice",
     "route_options": "{\"my_flag\": 1}", "indent": 1}
  ]
}
```

Sidebar Item fields (`desk/doctype/sidebar_item/sidebar_item.json`): `type` (Link, Section
Break, Spacer), `label`, `link_type` (DocType, Page, Report, Workspace, Dashboard, URL),
`link_to`, `route`, `icon`, `child`, `indent`, `collapsible`, `keep_closed`, `show_arrow`,
`filters` (JSON), `route_options` (JSON), `navigate_to_tab`, `open_in_new_tab`,
`is_default_module`, `hidden`.

Rules from source (V):

| Rule | Evidence | What to do |
|---|---|---|
| The title becomes the URL slug | `sidebar.py:103` `shell_slug` | Pick a short title with no `/ ? # % \` (`sidebar.py:100`). |
| A title that equals another sidebar, module or doctype slug is refused | `sidebar.py:124,274` (`shell_holding_slug`, `validate_title_has_its_own_url`) | Keep the title different from every doctype name. "Acme Rent", not "Lease". |
| A module with a shipped Sidebar gets no computed one | `sidebar.py:124` docstring | Ship a complete tree, not a partial one. |
| `filters` and `route_options` on a Link become list filters | `sidebar_item.json:158,164` | Use them for "needs attention" rows (see section 5). |
| Items have **no** badge, count or role field | `sidebar_item.json` field list | Badges need a small JS file (section 6). Roles come from the target doctype or workspace. |
| Icons accept Lucide names and own-sprite names | `public/js/frappe/utils/utils.js` `icon()`; `app_include_icons` | Check every name by script. |

## 3. Ship a Dock entry

The Dock is the narrow icon rail. One Dock document per app lists one entry per Sidebar.

Path: `<package>/dock/<app>/<app>.json`, for example `erpnext/erpnext/dock/erpnext/erpnext.json`.
Sync: `model/sync.py:59` (`APP_ROOTED_DOCTYPES = [("desk", "dock"), ("desk", "sidebar")]`).

```json
{
  "doctype": "Dock",
  "app": "{{app}}",
  "standard": 1,
  "user": "",
  "items": [
    {"link_type": "Sidebar", "link_to": "{{module}}", "title": "{{module}}", "icon": "layout-dashboard-duotone"}
  ]
}
```

- Dock Item fields: `link_type`, `link_to`, `url`, `icon`, `title`, `hidden`
  (`desk/doctype/dock_item/dock_item.json`).
- Icons ending in `-duotone` get a different tile style (`public/js/frappe/ui/sidebar/dock.js:363`).
  ERPNext uses `-soft` names from its own sprite. Frappe ships only a few dozen of each.
  A custom app that wants a good dock tile ships its own symbol (H for the exact tile look).
- Verify on your bench: `ls <bench>/apps/erpnext/erpnext/dock/erpnext/` shows the live pattern.

## 4. Icons

| Need | How |
|---|---|
| Use a Lucide icon | Name only, for example `receipt-text`. The sprite is `public/icons/lucide/icons.svg`. |
| Check that a name exists | `grep -c 'id="icon-NAME"' <sprite>`. Make the generator fail on a miss. |
| Own icon | `app_include_icons = ["/assets/<app>/icons/<app>.svg"]` in `hooks.py`; each `<symbol id="icon-<name>">`. |
| Espresso icons | `es-` prefix, 275 symbols (`public/icons/espresso/icons.svg`). |
| Emoji | Do not use. SVG only. |

Pick six icons that look different from each other (one per top-level section). Leaf rows
get no icon. Reject an icon that flips meaning in RTL (arrows with a bar), that clashes with
core (the settings gear), or that misleads (a landmark means "bank" to most users).

## 5. Link patterns that cost nothing

- **Filtered list as a link.** `link_type: DocType`, `link_to: Sales Invoice`,
  `route_options: {"status": "Draft"}`. The row reads "Draft invoices" and opens the list
  already filtered. Core doctypes appear only in this form, never as a global menu entry.
- **Report with default filters.** `link_type: Report`, `route_options` with the filters.
- **Home first, Settings last.** The first Link is the Home workspace. Put rare sections
  last and set `keep_closed: 1`.
- **Hide, do not dead-link.** For a feature that is not built, leave the row out. Use
  `hidden: 1` only for rows you plan to enable by script.

## 6. Counts (badges) on sidebar rows

Core has no field for a count. The pattern (H, designed and mocked, not shipped in the case
study):

1. One whitelisted method returns all counts: `{"rows": {"invoices-to-fix": 7, ...}}`.
2. One small file, loaded with `app_include_js`, calls it on app ready and on route change.
3. Cache the answer for 60 seconds in memory.
4. Append a pill inside `.sidebar-item-control[data-id="..."]`. Find the exact selector on
   your bench: it changes between versions.
5. Zero count: no pill. Call fails: no pill, no error toast.
6. Colour: amber = needs action, blue = progress, red dot = blocking.

The template `templates/frappe/sidebar_badges.js` implements this.

## 7. Design rules for the tree (summary)

The full rules are in `navigation-heuristics.md`. Short version:

- One top-level section per **usage category**, not per persona.
- At most 7 top-level sections. Labels at most 24 characters, sentence case.
- Icons on sections only.
- Rarely used sections start collapsed.

## 8. Role visibility

A Sidebar row inherits the permissions of its target. A user without read rights on a
doctype does not see the row (V for Link to DocType; H for Link to Workspace with `roles`).
Check with a throwaway user per persona on a real bench. The capture lane
(`capture-states.md`) records a role-by-surface matrix.

## 9. Upgrade and uninstall safety

- Sidebar and Dock documents are `standard: 1`. A later `bench migrate` overwrites site
  edits to them. Tell users to copy, not edit.
- Removing the app leaves nothing behind unless `before_uninstall` deletes custom data.
  Sidebar and Dock rows for your app go with the app files, but verify on your bench (H).
- Re-run the probe after every Frappe upgrade. If `Sidebar` no longer exists, switch to
  `v15-fallback.md`.

## 10. Verify checklist

```bash
cd <bench>
bench --site <site> console <<'PY'
print(frappe.db.exists("DocType", "Sidebar"), frappe.db.exists("DocType", "Dock"))
print(frappe.get_all("Sidebar", fields=["name", "module", "app", "standard"], limit=50))
print(frappe.get_all("Dock", fields=["name", "app"]))
PY
```

After `bench migrate`, open `/app` and check: the dock shows your icon, the sidebar header
shows your icon, every row opens a real page, no row 404s.
