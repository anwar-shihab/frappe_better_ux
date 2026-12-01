# Smoke test on a stock app

This is the transcript of `tests/smoke/run_smoke.sh` run against a stock
ERPNext app (module Selling) on a Frappe v16 bench. Nothing in it comes from a
product app. Paths, host and site names are replaced by placeholders. Long JSON
lines are cut.

What it shows, in order:

1. config check and resolve (`--write`), then `swarmkit.py init`
2. `discover.py probe` (writes `<root>/capabilities.json`) and `discover.py live`
   (reads metadata through `bench console`, needs `--bench-bin` here because
   `bench` is not on the bench user's PATH)
3. `coverage.py discover`: no gap. Custom fields of other modules are reported as
   info (`custom_fields_out_of_module_scope`), not as a gap
4. `triage.py`, `render_map.py`, `coverage.py map`: 180 rows. Form buttons are
   grouped per doctype, so they no longer fill the map
5. `plan_states.py` (8 lanes, 152 steps) and a 3-step capture of one lane
6. `verify_pages.js`: informational. It lists real problems of the target app
   (two stock reports raise "Filter missing" without a filter)

Run it yourself:

```bash
export FBUX_BENCH=/srv/bench16 FBUX_SITE=a16.localhost FBUX_URL=http://a16.localhost:8000
export FBUX_PASSWORD=...  FBUX_APP=erpnext FBUX_MODULES=Selling FBUX_USER=frappe
export FBUX_BENCH_BIN=<folder with bench> FBUX_NODE_DIR=<folder with node> NODE_PATH=<playwright folder>
bash tests/smoke/run_smoke.sh
```

## Transcript

```text
temp root: <tmp>
-- python3 <repo>/skills/frappe-better-ux/scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json
warning: benches.v15 missing: parity and v15 capture will be skipped
{"app":"erpnext","apps":["erpnext"],"benches":{"v16":{"path":"/srv/bench16","site":"a16.localhost","url":"http://a16.localhost:8000","user":"frappe"}},"capture":{"max_lanes_per_bench":3,"retries":3,"rtl_lang":"ar","settle_ms":1500,"states":"auto","themes":["light","dark"],"viewport":[1440,900]},"categories":["onboarding","day_to_day","cycle_close","insight","configuration","admin_tools"],"category_labels":{"admin_too ...(line truncated)
-- python3 <repo>/skills/frappe-better-ux/scripts/swarmkit.py init --config fbux.yaml
{"command":"init","ok":true,"root":"<tmp>/work","wrote":["CONTEXT.md","fbux.resolved.json","status/screenshots.jsonl"]}
-- python3 <repo>/skills/frappe-better-ux/scripts/discover.py probe --resolved fbux.resolved.json
{"absent": 0, "cmd": "probe", "frappe_version": "16.61.0", "ok": true, "out": "<tmp>/work/capabilities.json", "present": 37}
-- python3 <repo>/skills/frappe-better-ux/scripts/discover.py live --resolved fbux.resolved.json --version v16 --node-dir <node-dir> --bench-bin <bench-bin>
{"cmd": "live", "counts": {"apps": 1, "banner_calls": 33, "client_scripts": 0, "commands": 0, "custom_fields": 0, "custom_html_blocks": 0, "dashboard_charts": 4, "dashboards": 1, "desktop_icons": 0, "docks": 1, "doctypes": 20, "form_buttons": 415, "form_scripts": 401, "form_tours": 1, "module_onboardings": 1, "modules": 1, "navigation_targets": 318, "notifications": 0, "number_cards": 7, "pages": 2, "patches": 566, " ...(line truncated)
-- python3 <repo>/skills/frappe-better-ux/scripts/coverage.py discover --resolved fbux.resolved.json
{"checked": {"custom_fields": 12, "dashboard_charts": 4, "dashboards": 1, "doctypes": 20, "form_tours": 1, "module_onboardings": 1, "number_cards": 7, "pages": 2, "reports": 23, "web_forms": 0, "workspaces": 1}, "cmd": "coverage discover", "custom_fields_out_of_module_scope": 12, "db_only_counts": {"dashboard_charts": 0, "dashboards": 0, "doctypes": 0, "form_tours": 0, "module_onboardings": 0, "number_cards": 0, "pag ...(line truncated)
-- python3 <repo>/skills/frappe-better-ux/scripts/triage.py --resolved fbux.resolved.json
{"by_category": {"admin_tools": 56, "configuration": 6, "cycle_close": 12, "day_to_day": 75, "insight": 24, "onboarding": 7}, "by_confidence": {"high": 76, "low": 49, "med": 55}, "cmd": "triage", "gaps": 1, "needs_llm": 104, "needs_llm_by_lane": {"admin_tools-forms": 1, "admin_tools-tools": 9, "configuration-forms": 1, "cycle_close-reports": 12, "day_to_day-forms": 33, "day_to_day-pages": 2, "day_to_day-tools": 28, " ...(line truncated)
-- python3 <repo>/skills/frappe-better-ux/scripts/render_map.py --resolved fbux.resolved.json
{"cmd": "render_map", "gaps": 1, "ok": true, "out_dir": "<tmp>/work/map", "rows": 180, "unfilled_placeholders": 0, "warnings": 0}
-- python3 <repo>/skills/frappe-better-ux/scripts/coverage.py map --resolved fbux.resolved.json
{"checked": {"dashboard_charts": 4, "dashboards": 1, "doctypes": 20, "form_tours": 1, "module_onboardings": 1, "number_cards": 7, "pages": 2, "print_formats": 12, "reports": 23, "touched_doctypes": 25, "web_forms": 0, "workspaces": 1}, "cmd": "coverage map", "missing": {}, "missing_total": 0, "ok": true, "rows": 180}
-- python3 <repo>/skills/frappe-better-ux/scripts/plan_states.py --resolved fbux.resolved.json
{"dry_run": false, "lanes": 8, "out": "<tmp>/work/inventory/plan.json", "steps": 152, "surfaces": 38}
-- node <repo>/skills/frappe-better-ux/scripts/capture.js --resolved fbux.resolved.json --plan work/inventory/plan.json --version v16 --lane insight_workspaces --only 1,2,3
{"captured":3,"errors":[],"failed":0,"lane":"insight_workspaces","planned":3,"skipped":0,"version":"v16"}
-- verify_pages (informational)
{"blank_shots":0,"pages_checked":62,"pages_with_problems":2,"report":"<tmp>/work/reports/verify.json","shots_checked":0}
note: verify_pages found problems in the target app
{"tool":"smoke","ok":true,"png":3}
```
