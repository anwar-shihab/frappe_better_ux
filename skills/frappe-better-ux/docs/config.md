# Configuration: `fbux.yaml`

One file drives every script and every generated spec. Start from
`templates/config/fbux.example.yaml`. Validate with:

```bash
python3 scripts/fbux_config.py check --config fbux.yaml --write fbux.resolved.json
python3 scripts/fbux_config.py show --config fbux.yaml
```

`check` exits 2 on error and otherwise prints the resolved config as sorted
JSON (`auto` values filled in).

## Keys

| Key | Required | Meaning |
|---|---|---|
| `app` | yes | App name. Use `apps: [a, b]` for several apps. |
| `modules` | no | Module names. Default is all modules of the app. |
| `prefix` | yes | Short slug. Used for CSS classes (`.acme-*`), the JS namespace and the throwaway data prefix (`ZZ acme Tmp`). |
| `product` | yes | One sentence: what the product is for and who uses it. Every agent reads it. |
| `reference_app` | no | Path to a benchmark app. `null` drops the benchmark unit. |
| `root` | yes | Work folder. Never inside the app package. |
| `project_rules` | no | Files agents read first and obey (for example `AGENTS.md`). They win over this skill. |
| `target` | yes | `{version: 16, fallback: 15}`. Use `fallback: null` for one version. |
| `benches` | yes | Per version: `path`, `site`, `url`, `user` (the OS user that owns the bench), optional `node` (path to the node binary) and `bench_bin` (folder that holds the `bench` executable when it is not on PATH or in `~/.local/bin`). |
| `login` | yes | `{user, password_env}`. The value is read from the environment variable. Never write a password in the file. |
| `personas` | yes | List of `{id, label}`. Names are yours; do not assume "accountant". |
| `role_persona` | no | Map from Frappe role to persona id. |
| `categories` | no | Ordered list. Drop any. See `docs/rubrics.md`. |
| `cycle_label` | no | Display name for `cycle_close`, for example "Month-end". |
| `capture` | no | Viewport, settle time, retries, states, themes, RTL language, lanes per bench. |
| `concurrency` | no | `per_workflow`, `max_workflows`, `max_waiters_ratio`, `wait_cap_min`. |
| `models` | no | Default model name and which unit kinds use the stronger model. |
| `surfaces_extra` | no | Surfaces discovery cannot see: `{id, kind, route}`. |

## `auto` rules

- `per_workflow = min(16, cpus - 2)`, at least 1. This is the framework limit
  of agents that one workflow runs at once.
- `max_workflows = floor(RAM_GB / 2 / per_workflow)`. Each browser agent uses
  about 0.5 to 1 GB.
- `wait_cap_min` defaults to 150.

## Multi-app and single-version setups

- Several apps: `apps: [a, b]`. Every surface carries its `app`. One sidebar
  per module, one dock entry per app.
- Only one version: set `target: {version: 15, fallback: null}` or give only
  one bench. Phase 2 skips the parity check.

## Placeholders

Templates use `{{name}}`. Known names: `app`, `product`, `prefix`,
`personas`, `category`, `category_label`, `root`, `target`, `fallback`,
`reference_app`, `project_rules`, `module`, `module_scrub`. Files that leave a
placeholder unfilled fail the template test.
