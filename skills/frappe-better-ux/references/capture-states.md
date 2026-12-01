# Capture: states, screenshots, Playwright and bench operations

How to inventory and photograph every screen of a Frappe app so that design starts from
facts. Rule: **metadata first, pixels second**. Field lists come from Frappe metadata, then
are checked against what the browser rendered.

## 1. Metadata sources (what `discover.py` reads)

| Source | How | Why |
|---|---|---|
| DocType and fields | `frappe.get_meta(dt).fields`; keep label, fieldname, fieldtype, options, reqd, read_only, hidden, depends_on, mandatory_depends_on, read_only_depends_on, default, permlevel, in_list_view, in_standard_filter, description, is_custom_field, insert_after | field table |
| DocType properties | autoname, title_field, search_fields, sort_field, track_changes, is_submittable, istable, issingle | list and form behaviour |
| Custom Field | `get_all("Custom Field", filters={"module": ...})` with `insert_after`, `collapsible` | which core forms the app touches |
| Property Setter | `get_all("Property Setter", filters={"module": ...})` | changed core properties |
| Client scripts | grep `public/js`, `doctype_js` in hooks, Client Script docs | buttons, dialogs, messages |
| Report | Report doc plus `<report>.json/.py/.js` | filters, columns, menus |
| Workspace | `get_all("Workspace")`, then `get_doc` content JSON; Sidebar, Dock (v16) | navigation inventory |
| Role and DocPerm | `get_all("Role")`, `DocPerm`, `Custom DocPerm` | permission matrix |
| hooks.py | parse `doc_events, doctype_js, fixtures, after_install, scheduler_events, override_*` | triggers |
| Patch log | `tabPatch Log` rows | install state |
| Messages | grep `msgprint`, `throw`, `_(` with file and line | message register |
| Form API | `/api/method/frappe.desk.form.load.getdoctype?doctype=X` | the same meta the browser gets |

Run read-only. Do not install anything into the bench.

## 2. State enumeration per surface kind

| Kind | States to capture, in order |
|---|---|
| Form | new empty, filled unsaved, saved, one per tab, each collapsed section expanded, each `depends_on` toggle value, error on save, **existing record with your field unset**, submitted (read only), cancelled, link dropdown open, select expanded, child row open |
| List | default, filtered by your field (`?field=value`), filter picker searched for your field, report view with Pick Columns, empty |
| Report | initial, each filter set, empty period, error filters (missing required, from after to, unknown link, bad date string), refreshed, Tools menu, each dialog, export |
| Workspace and sidebar | per role: full page, each shortcut target, a refused target, breadcrumbs, mobile width |
| Global | permission denied, missing prerequisite record, RTL (user language `ar`), dark theme, long text |

Never skip "existing record with your field unset". It exposed real gaps (a party master with
no field, an address with free text where a list was expected).

`plan_states.py` generates the list from the discovery JSON. Same input, same plan.

## 3. Names and register

- File: `<lane>_<NN>_<state>.png`, `NN` zero padded, state in snake_case, for example
  `masters_12_category_E_reason_shown.png`.
- Folder: `screens/real/<lane>/<version>/`. Real and proposed shots are never mixed.
- Re-run rule: list the folder first, reuse files, fill gaps only.
- Register: append-only JSON lines, one per shot, never rewritten:
  `{"lane","path","title","state","version"}`. `state` is `real` or `proposed`.
- Per-lane inventory JSON next to the PNGs: `rendered.<ver>.<lane>.json` (what the DOM said:
  visible fields, columns, filters, buttons, messages, roles).
- A field in metadata but not rendered gets `visible_in_screenshot: false` with a reason
  (hidden, `depends_on`, other tab). A rendered field absent from metadata is a bug in the
  inventory.

## 4. Lanes

One lane per surface family: for example profile, report, sales invoice, purchase invoice,
masters, journal entry, workspace and roles, admin tools, print and export, custom field
catalogue, code lists, states and errors, version parity. A lane spec is the same boilerplate
(environment, folder, register, JSON schema, "one screenshot per distinct state") plus three
lines of scope. At most 3 capture lanes per bench at once (`capture.max_lanes_per_bench`).

Then: merge lane (JSON to a screen inventory and CSVs), review lane (read-only, different
model, checks completeness against the repo), fix lane (re-capture only the listed numbers).

## 5. Playwright recipe

```javascript
// pwlib.js pattern; run with: NODE_PATH=<node>/lib/node_modules <node>/bin/node capture.js ...
const ctx = await browser.newContext({viewport: {width: 1440, height: 900}});
await ctx.request.post(`${base}/api/method/login`, {form: {usr: user, pwd: process.env.FBUX_PASSWORD}});
const page = await ctx.newPage();
page.on('dialog', d => { log.dialog(d.message()); d.accept(); });
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => m.type() === 'error' && errors.push(m.text()));
await go(page, `${base}/app/sales-invoice/new`);   // 3 tries, networkidle, then settle 1500 ms
```

| Failure | Handling |
|---|---|
| Slow shared dev server | `go()`: 3 attempts, `waitUntil: networkidle` with `load` fallback, 1.5 s settle, 2 s backoff |
| Page or browser closed mid-run | `step(name, fn)` wrapper: 3 attempts, relaunch browser if `!browser.isConnected()`; a failed step is logged `{step, error}`, not fatal |
| Flaky login | retry the POST 3 times; fresh context per lane |
| 30 s click timeouts on stale locators | use `page.evaluate` against `cur_frm` or `frappe.query_report` (`set_value`, `set_filter_value`, `grid_rows[0].toggle_view(true)`); click only menus |
| Native dialogs | `page.on('dialog', ...)` accept and log the text as a message |
| Field off screen or collapsed | `reveal(fieldname)`: expand section, activate tab, `scroll_to_field`, blur, hide awesomplete, `scrollBy(-140)` |
| Partial run | write `rendered.<ver>.json` and the cleanup list even on a fatal error |
| Blank, login-page or cut-off shot | the review lane flags it; the fix lane re-captures only those numbers (`--only 6,9`) |
| Long reports | do not use `fullPage`; set viewport height to 1800 |

Wait about 1.5 s after `networkidle`, and up to 6 s for dashboards.

### Verify pages (gate for phase 2 and 10)

For each route collect: `pageerror`, console errors, dialogs, and a body regex
`Traceback|Invalid depends|depends_on|Not found|Page Missing`. Blank detection: PNG under 8 KB
or a single colour. A shot that fails is re-taken, never accepted.

## 6. Bench and host operations

| Topic | Fact and fix |
|---|---|
| Run as the bench owner | `su <bench-user> -c "cd <bench> && bench --site <site> ..."`. Running as root changes file owners. |
| Node version per bench | v16 needs Node 24; v15 needs Node 22. Put the right `node` first in `PATH` for each bench. |
| Playwright | resolve with `NODE_PATH`; no `npm install` in the skill. Chromium preinstalled in the image. |
| Hostnames | use `*.localhost` site names. Chromium resolves them with no hosts entry. Do not override the `Host` header in Playwright. For `curl` use `-H 'Host: <site>'`. In CI add `127.0.0.1 <site>` to `/etc/hosts`. |
| socket.io | the dev web ports do not proxy `/socket.io` (404 or HTML). The browser must reach the socketio port (9000 for v16, 9001 for a second bench) or live updates and toasts fail. Probe: `curl -H 'Host: <site>' 'localhost:9000/socket.io/?EIO=4&transport=polling'` returns 200. |
| Database | start MariaDB first (`mkdir -p /run/mysqld; chown mysql:mysql /run/mysqld; service mariadb start`), then each bench with `bench start --no-dev` under `nohup setsid`. Verify `curl -H 'Host: <site>' localhost:8000/login` is 200. |
| Python shadowing | never run `python` with the current directory inside `apps/frappe/frappe/`: its `types` package shadows the standard library. Run helper scripts with `python3 -I` from another directory. |
| CSRF for API writes | scrape `csrf_token = "..."` from the `/app` HTML and send `X-Frappe-CSRF-Token`. |
| Shared server load | parallel agents share one dev server: cap lanes per bench, use retries and fresh contexts. |

## 7. Throwaway data and users

- Prefix every created document `ZZ <prefix> Tmp`. Use only draft copies of seed documents.
- `cleanup.js` deletes only documents with the throwaway prefix **and** `owner` = the login
  user **and** `docstatus = 0`, in reverse order (child before parent). Never touch seed or
  submitted documents. Some names get a company suffix, so match the prefix.
- Permission matrix: create fictional users with `@example.com` through `bench execute`
  (`frappe.get_doc({"doctype": "User", ...}).add_roles(...)`), log in per user in its own
  context, record allowed or refused per role x surface x action (including API 403 bodies),
  then delete the users.
- Set the user language `ar` or the theme `dark` on a throwaway user, not on Administrator.

## 8. Version parity

- Field lists from `getdoctype` are usually identical between v15 and v16. The differences
  are layout: navbar vs app sidebar, "Add Row" vs "Add row".
- Compare pairs by dimensions, then pixel diff. Verdict: identical, cosmetic, functional.
  A functional difference is an LLM flag. `parity.js` does the first two.
- Keep selectors in config (`.filter-popover`, sidebar classes), not in code: they differ by
  version.

## 9. Privacy

Fictional data only. Real party names, ids, bank numbers and invoices never enter a fixture,
a golden file, a screenshot or an issue. Mark fictional party names "(fictional)". Scrub
recorded responses before committing.

## 10. Gate

- No blank, login or Traceback shot (`verify_pages.js` exit 0).
- Every plan step has a PNG or a logged error.
- Every metadata field not rendered has a reason.
- Before and after pairs for every changed surface (phase 10), light, dark and RTL on v16,
  light on v15.
