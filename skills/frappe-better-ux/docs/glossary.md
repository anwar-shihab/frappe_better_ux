# Glossary

| Term | Meaning |
|---|---|
| Blocker, warn, info | Health severities. Blocker: output is wrong until fixed. Warn: likely error. Info: improvement. |
| Bin | A group of units started as one workflow. |
| Bench | A Frappe installation directory with apps and sites. |
| Category | A way users work: onboarding, day_to_day, cycle_close, insight, configuration, admin_tools. Where the work is done. |
| Check | One entry of the health catalogue. A pure function `evaluate(check, ctx)`. |
| Contract | A JSON file that is the only machine-readable hand-off between swarms. |
| Cost tier | T0 one indexed query, T1 pure Python, T2 per-line work (nightly only), T3 read of a stored snapshot. |
| Custom HTML Block | A workspace block that holds HTML, CSS and JS. Renders in a shadow root. Workspace only. |
| Discovery | Script-read facts about the app and the framework. |
| Dock | The v16 icon rail that lists apps or sidebars. Not in v15. |
| D / LLM | Deterministic (script) or judged (language model). |
| Fallback | The older Frappe version the design must degrade to. |
| FINISH | The last section of a spec: write outputs and the marker. |
| Foundation | The six first lanes and the binding document they produce. |
| Gate | The check that must pass before a phase counts as done. |
| Hub | A workspace for one category. Starts with a header and ends with "Back to Home". |
| Home | The top workspace: hero, deadline or status, number cards, a chart, an activity list. |
| Lane | A disjoint set of files that one unit writes. |
| Lead | The only role that reconciles the five specialists of a swarm. |
| Marker | `status/done/<id>.done`. One line: ISO time and `ok`. |
| Mock-up | A static HTML screen built on real desk CSS. Always `proposed`. |
| Number Card | A native Frappe card that shows one number and links somewhere. |
| NOTICE | A dated block at the top of `CONTEXT.md` used to broadcast. |
| OPINION | A threshold or estimate not measured on real data. |
| Prefix | The short slug for CSS, JS and throwaway data. |
| Probe | The script that checks which mechanisms exist in a bench, with file:line. |
| Register | `status/screenshots.jsonl`. Append-only list of screenshots. |
| Resolved config | `fbux.resolved.json`: the config with `auto` filled in. |
| Screen map | The CSV (and rendered Markdown) of every surface, with category and status. |
| Shadow root | An isolated DOM scope. Page CSS does not enter it. |
| Sidebar | In v16, the module-first navigation tree. |
| Snapshot | A stored result, so a page reads instead of computing. |
| STEP 0 | The first section of a spec: wait for marker files. |
| Surface | Anything a user can open: form, list, report, page, workspace, dialog. |
| Swarm | A set of units for one category. |
| Throwaway data | Draft documents with the throwaway prefix, deleted after capture. |
| Unit | One deliverable, one spec, one marker. |
| Wave | A set of build tasks that can run in parallel because no two touch one file. |
| Workspace | A Frappe desk page made of blocks. |
| Worker | An agent that enumerates or builds. Never commits. |
