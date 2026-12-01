# Handoff: {{app}} UX

Written at the end of the run from script output plus a short summary.

## What shipped

| Task id | Surface | Screenshot (after) | Test |
|---|---|---|---|

## What did not ship

| Item | Reason | Next step |
|---|---|---|

## How to run it again

```bash
python3 {{skill_dir}}/scripts/fbux_config.py check --config fbux.yaml
python3 {{skill_dir}}/scripts/swarmkit.py status --resolved {{root}}/fbux.resolved.json
python3 {{skill_dir}}/scripts/index_shots.py --register {{root}}/status/screenshots.jsonl --out {{root}}/screens/index.html --compare before after
```

## Verification

- Benches used: {{benches_used}}
- Parity: {{parity_summary}}
- Console errors and Tracebacks: {{verify_summary}}

## Open questions

1. (add a question)

## Things to watch

- Re-run `discover.py probe` after every Frappe upgrade; the navigation model may change.
- Re-check the Custom HTML Block copies match their source (`build_blocks.py --check`).
