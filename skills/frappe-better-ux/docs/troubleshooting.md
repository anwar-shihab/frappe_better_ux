# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `fbux_config.py check` exits 2 | missing required key, or password variable not set | Read the message. It names the key. Export the variable named in `login.password_env`. |
| Agents sit in a queue | too many units in one workflow | Use bins of `per_workflow` units. See `docs/orchestration.md`. |
| A waiting agent never starts | marker name typo, or the producer never ran | `swarmkit.py status` lists stuck waiters. Fix the id or run the producer. After the wait cap the agent continues with what exists. |
| Pipeline stalls between phases | you used workflow phases | Use markers. Only one phase. |
| Screenshot is the login page | session lost | The harness logs in through the API in the browser context and retries three times. Check the user and password. |
| Screenshot is blank or partly drawn | page not settled | Raise `capture.settle_ms`. Wait for network idle. Re-run with `--only <numbers>`. |
| Navigation times out | shared dev server overloaded | Lower `max_lanes_per_bench`. The helper already retries three times with a fresh context. |
| Click times out on a form | stale locator | Use `cur_frm` or `frappe.query_report` through `page.evaluate` for values and filters. Click only for menus. |
| Live updates missing in shots | the dev web port does not proxy `/socket.io` | Make the socket.io port (often web port + 1000) reachable from the browser. Probe it with `curl`. |
| Browser cannot resolve the site | site name is not a `*.localhost` name | Use `*.localhost` site names. Chromium resolves them. For `curl` send `-H 'Host: <site>'`. |
| `bench --site` errors with permissions | wrong OS user | Run as the bench owner, for example `su <user> -c "cd <bench> && bench --site S ..."`. |
| `bench: command not found` in `discover.py live` | `bench` is not in the bench user's `~/.local/bin` | Set `benches.<ver>.bench_bin` (folder that holds `bench`), or pass `--bench-bin DIR`. For docker or ssh pass `--bench-cmd "<command that reads a console script on stdin>"`. `--node-dir DIR` puts a Node folder first on PATH. |
| Wrong Node version | per-bench Node | Set `benches.<ver>.node`. |
| Sidebar title is refused | title equals a doctype slug | Use a title that differs from every doctype name. |
| Workspace JSON does not appear | not migrated | Run `bench migrate`. Sync happens on migrate. |
| Number card is a flat colour | the native card has one static colour | Put the status in the label, or use a Custom HTML tile. |
| Custom HTML Block ignores your CSS | it renders in a shadow root | Put the CSS and JS in the block. Generate each copy from one source with the build script. |
| Custom HTML Block is missing after install | blocks are not file-synced | Ship as fixtures filtered by prefix, or a patch. |
| Report replaced a core report | report names are primary keys | Rename yours. Add a patch that restores the core record. Add a test that forbids the core name. |
| Role-only user cannot open your report | the report's `ref_doctype` is a core doctype | Use your own doctype as `ref_doctype`. Test with a role-only user. |
| Old custom-field properties linger | updating a custom field merges, it does not reset | Patch the field or its property setter. Assert properties in a test. |
| Form breaks with "Invalid depends" | `depends_on` calls a helper that does not exist | Use `eval:` expressions over `doc.*` only. The verify script greps for this text. |
| `msgprint` noise on import | alert on every validate | Use `alert=True`. Stay silent during import, patch and migrate. |
| Uninstall leaves fields behind | no cleanup hook | Add `before_uninstall` cleanup. Keep roles. |
| Counts in docs disagree with the CSV | numbers typed by hand | Recompute with `render_map.py`. The CSV is the source. |
| Mock-ups mistaken for the real app | mixed folders | Real in `screens/real/`, proposed in `screens/proposed/`. The gallery labels proposed ones. |
| A capability claim turned out false | design from memory | Run `discover.py probe`. Require file:line. Let a reviewer check each claim. |
| Final rule arrives mid-run | agents cannot be messaged | `swarmkit.py notice "..."`. Agents re-read the top of `CONTEXT.md`. |

When the probe and a document disagree about what a version supports, the
bench source wins. Frappe retires doctypes between majors, so rerun the probe
after every upgrade.
