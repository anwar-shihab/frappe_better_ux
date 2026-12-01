# Acme Rent example

A fictional rent app ("Acme Rent", a made-up product). Every file in this folder
was produced offline by the skill's own scripts from the fixture app in
`tests/fixtures/discover/acme_rent`. No bench and no network were used. The
paths `<example>` stand for this folder.

| File | Made by |
|---|---|
| `fbux.yaml` | copied from `tests/fixtures/fbux_acme.yaml` |
| `fbux.resolved.json` | `fbux_config.py check --write` (machine sizing pinned to 4 CPUs, 16 GB) |
| `fbux-work/CONTEXT.md`, `status/` | `swarmkit.py init` |
| `fbux-work/discovery/discovery.v16.json` | `discover.py offline` |
| `fbux-work/map/screen_map.csv`, `gaps.json` | `triage.py` |
| `fbux-work/map/SCREEN_MAP.md`, `GAPS.md` | `render_map.py` |
| `fbux-work/units.yaml` | `swarmkit.py plan` |
| `fbux-work/contracts/*.json` | the schema examples from `templates/contracts/examples/` (stand-ins for what the lead agents write) |
| `fbux-work/plans/BUILD_WAVES.json` | `swarmkit.py waves` |

Regenerate and compare: `bash tests/make_example.sh /tmp/acme && diff -r /tmp/acme skills/frappe-better-ux/examples/acme-rent`.
A test does the same on every run, so the example cannot drift from the scripts.
