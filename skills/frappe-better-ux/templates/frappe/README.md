# Frappe starter files

Copy a file into the app you redesign, fill the placeholders (see `../placeholders.json`, group `frappe`), then run `bench --site <site> migrate`. Verify every name on your bench: run `discover.py probe` first, because Frappe moves and retires doctypes between versions. These files match what Frappe 16.x ships in its own apps (compare with a core sidebar or workspace JSON on your bench).

Terms: `<app>` is the app package, `<module>` the module folder, `<scrub>` the module name in lower case with underscores.

| Template | Copy to | Syncs on migrate? | Frappe 15 |
|---|---|---|---|
| `sidebar.json` | `<app>/<scrub>/sidebar/<scrub>/<scrub>.json` | yes | not supported: use `workspace_v15_tree.json` |
| `dock.json` | `<app>/dock/<app>/<app>.json` | yes | not supported |
| `workspace_home.json` | `<app>/<scrub>/workspace/<name>/<name>.json` | yes | works (set `icon` to a name the old desk knows) |
| `workspace_hub.json` | same pattern, one per category | yes | works; add `parent_page` |
| `workspace_v15_tree.json` | the Frappe 15 branch only | yes | the fallback itself |
| `number_card_custom.json`, `number_card_custom_overdue.json` | `<app>/<scrub>/number_card/<name>/<name>.json` | yes (`is_standard`) | works |
| `cards.py` | `<app>/api/cards.py` | n/a | works |
| `custom_html_block.json` + `blocks/` | fixtures (see `hooks_snippet.py`) | no: fixtures or a patch | works; check shadow rendering |
| `module_onboarding.json`, `onboarding_step_*.json` | `<app>/<scrub>/module_onboarding/...` and `onboarding_step/...` | yes | works |
| `ux_tokens.css`, `components.css` | `<app>/public/css/` | n/a | works through the fallback variables |
| `controls.css` | `<app>/public/css/` (one copy; fill `{{prefix}}` first) | n/a | works through the fallback variables |
| `sidebar_badges.js` | `<app>/public/js/` | n/a | not needed |
| `form_banner.js` | `<app>/public/js/` | n/a | works (`set_intro` only) |
| `health_check.py` and `test_health_check.py` | `<app>/health/engine.py` and `test_engine.py` | n/a | works |
| `hooks_snippet.py` | merge into `<app>/hooks.py` | n/a | works |

## Rules the templates follow

- Never rename or take over a core record. Report names, workspace names and doctype names are primary keys: prefix your own. A sidebar title must not equal a doctype slug.
- A Number Card has one static colour and no server cache. Keep each card a T0 query; put heavy work in a nightly snapshot.
- A Custom HTML Block renders in a shadow root. Page CSS does not reach it; CSS variables do. Keep one source in `blocks/src/`, run `python3 blocks/build_blocks.py` to paste it into each block file, and run `python3 blocks/build_blocks.py --check` in a test.
- Counts on sidebar rows come from one cached call (`sidebar_badges.js`). Zero shows no pill. Failure shows nothing.
- The health engine advises. It never blocks a save.
- Hide rows for features that do not exist. Never link to a dead page.
- Hubs: header block first, at most 12 blocks, "Back to Home" last.

## Check your result

```bash
python3 templates/frappe/blocks/build_blocks.py --check
python3 -I templates/frappe/test_health_check.py
bench --site <site> migrate
bench --site <site> run-tests --app <app>
```
