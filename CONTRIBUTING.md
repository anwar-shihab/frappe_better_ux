# Contributing

Thank you for helping. This repository holds one skill, `frappe-better-ux`,
plus its tests.

## Ground rules

- Fictional data only. No real company, person, tax number, bank number or
  e-mail address in any file. Use `@example.com` and names like "Acme Rent".
- No text copied from other skills or from Frappe. Cite Frappe source as
  `path:line` and keep code excerpts to a few lines.
- Plain English, short sentences, concrete commands you can paste.
- Scripts: Python 3.10+ standard library (PyYAML only on the orchestrator side)
  and Node with Playwright from `NODE_PATH`. Every script has `--help`, prints
  one JSON summary line, and exits 0 (ok), 1 (gate failed) or 2 (usage error).
  Output is deterministic: sorted keys, stable order, no timestamps in content.

## Layout and lanes

| Area | Files |
|---|---|
| Docs and root files | `README.md`, `CONTRIBUTING.md`, `skills/frappe-better-ux/{SKILL.md,README.md,docs/}` |
| Discovery and triage | `scripts/{discover,triage,render_map,coverage}.py` |
| Capture | `scripts/{plan_states.py,capture.js,pwlib.js,verify_pages.js,parity.js,cleanup.js,index_shots.py}` |
| Orchestration | `scripts/{fbux_config.py,swarmkit.py,run_units.js}`, `templates/orchestration/` |
| Templates | `templates/{config,roles,docs,contracts,frappe}/` |
| References | `references/` |
| Examples | `examples/` |
| Tests and CI | `tests/`, `.github/`, `pyproject.toml`, `package.json`, `.markdownlint.yaml` |

Change files in your own area. If you need a change elsewhere, say so in the
pull request.

## Run the checks

```bash
python3 -m pytest tests/py
node --test tests/js
npx markdownlint-cli2 "**/*.md"
ruff check .
```

The smoke test (`tests/smoke/run_smoke.sh`) needs a local bench. Set
`FBUX_BENCH`, `FBUX_SITE` and `FBUX_URL` and run it by hand.

## Pull requests

- One topic per pull request. Say what changed and why.
- Add or update a test for each script change. Same input must give the same
  bytes.
- Run the privacy test. It searches for e-mail addresses, long digit strings
  and bank-number patterns.
- Never force-push to a shared branch.

## Adding to the method

A new rule is one line in the matching table in `docs/rubrics.md`, with its
reason. A rule that needs more than a few lines becomes its own page under
`docs/`. Retire a rule only when the reason it exists is gone.
