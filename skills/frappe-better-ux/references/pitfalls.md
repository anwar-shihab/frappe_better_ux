# Pitfalls list

Mistakes made or nearly made while redesigning a Frappe app. Each has a cause, a fix and a
status: V (reproduced or read in source), H (reported, not reproduced). Check this list at the
end of every wave ("pitfall sweep"). Paths are relative to `frappe/frappe/` on 16.61.0.

## 1. Navigation and workspaces

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| N1 | Designed on the retired sidebar model | A guide and a regional app describe Workspace Sidebar and Desktop Icon. The bench says "inert archive" (`desk/doctype/workspace_sidebar/workspace_sidebar.py:4`). | Run the probe. Ship `Sidebar` and `Dock`. | V |
| N2 | Sidebar title refused | The title becomes the URL slug and must not equal a doctype, module or sidebar slug (`desk/doctype/sidebar/sidebar.py:124,274`) | Title distinct from every doctype name; no `/ ? # % \` | V |
| N3 | Dock file in the wrong folder | App-rooted path is `<package>/dock/<app>/<app>.json`, not `<package>/dock/<app>.json` | Copy the ERPNext layout; run `migrate`; check `frappe.get_all("Dock")` | V |
| N4 | Generic computed sidebar stays | A module with no shipped Sidebar gets one built from doctypes (`sidebar.py:1283`) | Ship your own | V |
| N5 | Workspace JSON does not load | It loads on `bench migrate` only. A hand-written "ensure workspace" function is redundant. | Rely on module sync | V |
| N6 | Block shows nothing | The name in `content` does not equal the `label` of a row in the child table (`custom_blocks`, `number_cards`, ...; `blocks/block.js:8-12`) | Assert both in a test | V |
| N7 | Public workspace refused | A public workspace needs a module (`desk/doctype/workspace/workspace.py:175`) | Set `module` | V |
| N8 | Dead links | Rows for features that do not exist yet | Hide them until shipped | V |
| N9 | 25 icons | Every row has an icon | Icons on sections only | V |

## 2. Cards, charts, blocks

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| C1 | Custom block CSS does nothing | Open Shadow DOM: page CSS does not reach inside (`public/js/frappe/dom.js:402`) | Paste CSS into the block `style` field from one source; test the copies match | V |
| C2 | `<style>` or `<script>` vanishes from the block | `remove_script_and_style` on the `html` field | CSS in `style`, JS in `script` | V |
| C3 | `document.querySelector` finds nothing in a block | the code runs inside a shadow root | use `root_element` | V |
| C4 | Block is private for other users | `private` forced to 1 unless the author is an admin role (`custom_html_block.py:30`) | create fixtures as an admin | V |
| C5 | Block not shipped | Custom HTML Block is not file-synced | `fixtures` with a name filter, or a patch | V |
| C6 | Number Card cannot show red | one static colour (`number_card_widget.js`) | Custom HTML tile for status colours | V |
| C7 | A card loads slowly | the method runs a heavy query; there is no card cache | T0 or T3 only; cache a snapshot | V |
| C8 | Chart creation blocked | Dashboard Chart Source needs developer mode (`dashboard_chart_source.py:40`) | ship source files in the app; migrate imports them | V |
| C9 | Group By chart shows wrong totals | ignores sign rules for credit documents | Custom chart source | V (reported) |
| C10 | Assumed `segmented_button` is a toggle | it is a split button (`ui/components/segmented_button.js:5`) | build a radiogroup | V |
| C11 | A v16 component missing on v15 | `frappe.ui.*` library absent on v15 | own layer with fallbacks | V |
| C12 | `es-stat-card` unstyled | its CSS is in a separate file (`public/css/espresso/components/stat_card.css`) | check on a workspace, else own tile | H |

## 3. Forms and data

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| F1 | Our report replaced a core report | report names are primary keys; ours had the core report's name and took over the record | never reuse a core report name; a patch restores the core record; a test forbids the core name | V |
| F2 | Report blocks custom roles | `ref_doctype` was a core doctype the role cannot read | use your own doctype as `ref_doctype`; test with a role-only user | V |
| F3 | Report or API ignores permissions | no shared check | one `check_access` in every entry point; test as Guest | V |
| F4 | `msgprint` noise on import | a message per validate | `alert=True`; silent during import, patch, migrate | V |
| F5 | Uninstall leaves data | custom fields, property setters and workspaces stay | `before_uninstall` cleanup; keep roles | V code, H run |
| F6 | Form breaks with `Invalid depends_on` | helper used in `depends_on` does not exist on the client | `eval:` over `doc.*` only; flags via boot or onload | partly V |
| F7 | Old custom field properties linger | `create_custom_fields(update=True)` merges (`custom/doctype/custom_field/custom_field.py:325`) | patch that resets the field; test properties equal the spec | H |
| F8 | Headline erased | `clear_headline` called unconditionally | clear only a headline you set | V |
| F9 | Banner vanishes after 10 s | `add_comment` auto-clears unless `permanent` | pass `permanent` for setup warnings | V |
| F10 | Doctype JS loaded twice | both `doctype_js` and a file next to the doctype | one place | V |
| F11 | Two regional apps fight | the last installed app wins on `regional_overrides` | prefix your names; do not register the same path | V |
| F12 | Site-wide field hiding conflicts with per-company flags | a custom-field utility hides fields for everyone | `depends_on` on boot flags; test with two companies | H |

## 4. Capture and benches

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| B1 | Blank, login or cut-off screenshots | slow shared server; session expired | retries, fresh context, verify gate, re-capture by number | V |
| B2 | Clicks time out at 30 s | stale locators | use `page.evaluate` on `cur_frm` | V |
| B3 | Realtime and toasts missing in shots | dev ports do not proxy `/socket.io` | open the socketio port; probe it | V |
| B4 | `curl` returns 404 | no `Host` header | `-H 'Host: <site>'`; use `*.localhost` names in the browser | V |
| B5 | Wrong node version | v16 needs 24, v15 needs 22 | per bench `PATH` | V |
| B6 | Root-owned files in the bench | ran `bench` as root | `su <bench-user> -c` | V |
| B7 | `python` fails with a circular import | current directory is `apps/frappe/frappe/`, its `types` package shadows the standard library | `python3 -I`, other directory | V |
| B8 | Leftover test data | cleanup deleted too much or too little | prefix AND owner AND docstatus 0, reverse order | V |
| B9 | Screenshot of a mock mistaken for real | no label | register `state: proposed`; gallery label "Proposed design, not built" | V |
| B10 | Branch mix-up | two versions in one working tree | one worktree per version | V |

## 5. Process

| # | Pitfall | Cause | Fix |
|---|---|---|---|
| P1 | Agents queued, run serial | per-workflow cap | many small workflows |
| P2 | Phase barrier stalls all | phases | markers, not phases |
| P3 | Dependent agent starts early | no gate | STEP 0 with bounded wait |
| P4 | Inflated "built" count | docs counted as product | `doc-only` status; reviewer greps the repo |
| P5 | CSV and Markdown disagree | hand-typed counts | CSV is the source; render and recount |
| P6 | Cost numbers invented | no measurement | mark OPINION; measure on seeded data |
| P7 | Lanes duplicated work | health and metrics both built a log | one snapshot and one activity doctype; synthesis resolves |
| P8 | New rules arrive mid-run | no broadcast | NOTICE block plus "check against X" heading |
| P9 | Notes too long | no cap | word cap per role |
| P10 | Mocks look real | no label | register state, review rejects unregistered images |
| P11 | Review finds only style issues | reviewer has no source access | give the reviewer the bench source and the repo, read-only |
| P12 | Ids leak into UI text | claim or rule ids in strings | grep test on user-visible strings |

## 6. Sweep checklist

Run at the end of every wave:

- Probe says Sidebar and Dock exist (v16) or the v15 tree is used.
- Every workspace block name exists in the matching child table.
- Block copies equal the single CSS and JS source.
- No `Invalid depends`, `Traceback`, console error on any route.
- Tests as Guest, role-less user and each persona role.
- No report or doctype name equals a core name.
- Light, dark and RTL screenshots exist and are not blank.
- No id pattern in a user string.
- `bench migrate` on a clean site is silent; uninstall leaves no custom data.

## 7. Diagnostics: where to look first

| Symptom | First command |
|---|---|
| Page shows "Not found" or a blank desk | open the browser console; then `bench --site <site> console` and `frappe.get_doc("Workspace", "<name>")` |
| Sidebar row missing | `frappe.get_all("Sidebar", fields=["name","module","app","standard"])` and check `hidden` on the item |
| Dock icon missing | `frappe.get_all("Dock")`; check the icon name against the sprite |
| Card shows "N/A" | call the method by hand: `frappe.call("<app>.api.cards.<fn>")`; it must return a number or an object with `value` |
| Chart empty | `frappe.cache.delete_key("chart-data:<name>")`, reload; check `empty_state_message` |
| Custom block blank | browser console; `frappe.get_doc("Custom HTML Block", "<name>").script` runs without error |
| Fixture not imported | `bench --site <site> migrate`; check `fixtures` filter matches the block name |
| Form broken | grep the rendered body for `Invalid depends`; read the `depends_on` expression |
| Banner not shown | check the boot key (`frappe.boot.<key>`) and the role gate |
| Strange Python import error in the bench | you are inside `apps/frappe/frappe/`; change directory, use `python3 -I` |

## 8. Rules that prevent pitfalls

- A name you invent (report, doctype, workspace, card) carries your prefix. Core names are
  primary keys; reuse takes over the record.
- A test lists every shipped record and asserts none has a core name.
- A migrate on a **clean** site, and a migrate on a site that already has the old version,
  both run in CI or by hand before a wave is accepted.
- Every claim in a note carries `file:line` or "H".

## 9. Controls and mock coherence

Found in the UI audit of 48 mock screenshots from seven parallel swarms. Defect ids (B1,
R1, P1 ...) and root causes (RC1 ...) are explained in `controls-spec.md`.

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| U1 | Every secondary button is a grey fill, so it looks disabled | The shared button helper output `btn btn-default`, and `btn-default` is `--surface-gray-2` | Helper outputs the controls-system classes; secondary is an outline | V |
| U2 | Buttons of 28, 36, 38 and 40px, radius 6, 8 and 10 in one product | Each swarm wrote its own button CSS | One stylesheet and one box model; delete the others; lint rules R1, R4, R21 | V |
| U3 | A style fix never reaches some mocks | Seven copies of one stylesheet | Mocks load one file by path; never copy it | V |
| U4 | All helper text fails 4.5:1 | The muted token pointed at `--ink-gray-5` (about 4.17:1) | Muted is `--ink-gray-6`; lint rule R9 | V |
| U5 | Buttons come out 6, 8 or 10px | In v16 `--radius-md` is 10px and `--radius-lg` 12px; the mock expected 6px | `var(--radius, 8px)` or one fixed value | V |
| U6 | Done rows look disabled | Done rows were set to the muted colour | Keep normal contrast; change only the icon | V |
| U7 | Row heights differ and actions drift | No fixed row height, no action lane | Grid with reserved lanes and fixed heights | V |
| U8 | No visible focus | Frappe's default ring is about 1.6:1 and was reused | A 2px accent ring, checked by the lint (R14) | V |
| U9 | Steppers disappear in dark mode | The current mark set its fill and its text from two dark-in-dark tokens, so both went dark | Mark uses ink fill and `--surface-base` text so both flip together | V |
| U10 | Day units read "d 12" in RTL | Hard-coded string without bidi isolation | `Intl.NumberFormat` unit style inside `<bdi>` | V |
| U11 | Seven mocks, seven stories: the same setup is 3/5, 4/5 and 3/5; days to file are 6, 12, 13 or 59; the sidebar shows the wrong quarter | Every swarm invented its own numbers | One shared fixture file that every mock renders from, plus one cross-screen pass | V |
| U12 | Four names for one control; a "Live" pill next to a "Turn on" button | No glossary | One concept, two named states, one verb for the action; a glossary row per concept in the foundation | V |
| U13 | Seven shells for one product | Each swarm drew its own header and sidebar | One shell partial used by every mock | V |
| U14 | A sidebar that looks like an inbox | A count on every row | Counts live on pages; keep a few badges with one rule each | OPINION |
| U15 | Two hubs for one workspace, and a first-run Home that repeats the setup workspace | Two swarms owned one surface | The lead assigns one owner per surface; setup becomes the first-run state of Home | OPINION |

## 10. Feasibility traps found by the strong review

Each was a blocker or high finding against a plan that looked complete. They were read
against Frappe 16.61.0 and 15.107.0 source. Re-check on your bench: line numbers drift.

| # | Pitfall | Cause | Fix | Status |
|---|---|---|---|---|
| F1 | A sidebar section cannot open a workspace in v16 | `get_route` of a sidebar item returns no path unless the item `type` is `Link` (`desk/doctype/sidebar_item/`) | Section break plus a first child Link ("Overview") to the hub workspace; redo the navigation mocks | V |
| F2 | Sidebar and Dock files never import | Sync reads only `<doctype>/<name>/<name>.json` (`model/sync.py`); a flat `tree.json` is ignored | Use the folder-per-record layout; run `bench migrate` on a clean site to prove it | V |
| F3 | Dark and RTL styling is dead inside a Custom HTML Block | The block renders in a shadow root; `[data-theme=dark] .x` and `[dir=rtl] .x` never match there (`public/js/frappe/dom.js`, `create_shadow_element`) | Define aliases such as `--<prefix>-*` at document level (custom properties inherit into shadow roots); use only tokens and `:dir(rtl)` inside the block | V |
| F4 | A per-block copy of the stylesheet costs about 26 KB times the number of blocks | Copy-and-paste build step | Frappe already links `desk.bundle.css` into each shadow root; append a `<link>` to your own css in the block script and drop the copy build and its equality test | V |
| F5 | A Dashboard Chart shows the first viewer's company to everyone | The chart cache is keyed by chart name only (`utils/dashboard.py`, `cache_source`) | Render with `frappe.Chart` in a block from your own API and key the cache by company and permission scope | V |
| F6 | A custom-method Number Card leaks or hides data | Without a readable `document_type` the card is hidden from non-System users, and the method itself is publicly callable | Set `document_type`; check permission and company inside the method | V |
| F7 | Two workspaces ship a card with the same name; one overwrites the other | Same folder, same primary key | Prefix card names per workspace, or one shared card with one owner | V |
| F8 | Hand-written save hooks for a period lock | ERPNext already refuses posting per company, date range and doctype through Accounting Period and Closed Document | Reuse core; the "lock" is closing an Accounting Period | V |
| F9 | A hook to a missing function breaks every save, job or asset load | "Pre-seed every hook line" before the code exists | Commit importable no-ops and empty assets; test that every hook path imports | V |
| F10 | `fixtures` filtered by a name pattern overwrites admin edits and survives uninstall | Records have no `module`; uninstall deletes module rows only | Use an exact name list; delete the records in `after_uninstall` | V |
| F11 | Unowned hot files cause merge rework: block fixture JSON, sidebar JSON, translation files, the Home workspace | Not listed in the file-ownership table | Upsert blocks in `after_migrate`; one unhide task per wave; per-swarm translation files; one owner for Home | OPINION |
| F12 | Home loads in 8 or 9 requests; uncached card methods | One call per card | One cached payload per surface, keyed by revision, company and permission scope | OPINION |
| F13 | Counts ignore User Permission on Company | The cache key does not include the allowed companies | Key on allowed companies; read with `frappe.get_list` | V |
| F14 | Pills injected into the sidebar vanish | The sidebar re-renders on shell switch; labels are customisable | Re-apply on route change and match by route, not by label | OPINION |
| F15 | Hard-coded `/app/` routes | v16 routes are `/desk/<slug>` | Use `frappe.set_route` | V |
| F16 | Estimates too low for a big swarm | Merge rework with 20 or more agents in one wave is not counted | Add about 20% per wave | OPINION |

Pitfall sweep for mocks: run `scripts/ui_lint.js` (zero errors) and the squint checklist in
`controls-spec.md` section 11, then compare the shared fixture numbers across every mock.
