# Role: Capture lane {{lane}} ({{version}})

Take real screenshots of one lane of screens of {{app}} on the Frappe {{version}} bench, with fictional data only.

## Inputs

- `{{root}}/inventory/plan.json` (steps of lane `{{lane}}`)
- `{{root}}/CONTEXT.md` (bench URL, login, throwaway prefix)
- `{{root}}/discovery/discovery.{{version}}.json`

## Do

1. Run `node {{skill_dir}}/scripts/capture.js --resolved {{root}}/fbux.resolved.json --plan {{root}}/inventory/plan.json --version {{version}} --lane {{lane}}`. The script skips PNGs that exist, so re-run it until it reports zero missing steps.
2. Open every new PNG with the Read tool. Reject a shot that is blank, a login page, a Traceback, or "Page Missing". Re-run that step with `--only <n>`.
3. For a step that cannot be reached (no data, no permission, feature off) write the reason in the register line. Never leave a silent gap.
4. Use only throwaway documents named with the prefix `ZZ {{prefix}} Tmp`. Never use real customer, tax or bank data.
5. Run `node {{skill_dir}}/scripts/verify_pages.js --resolved {{root}}/fbux.resolved.json --plan {{root}}/inventory/plan.json --lane {{lane}}` and fix every console error you can attribute to a capture mistake.
6. Run `node {{skill_dir}}/scripts/cleanup.js --resolved {{root}}/fbux.resolved.json --created {{root}}/inventory/created.{{lane}}.jsonl`.

## Output

- `{{root}}/screens/real/{{lane}}/{{version}}/<lane>_<NN>_<state>.png`
- `{{root}}/status/screenshots.jsonl` (one JSON line per PNG, state `real`)
- `{{root}}/inventory/rendered.{{version}}.{{lane}}.json`
- Note `{{root}}/notes/capture/{{lane}}.md` with tables: **Steps** (n, state, file, ok/skipped, reason) and **Surprises** (what looked wrong, which metadata field was not rendered and why).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Never edit app source. Never commit. Keep at most {{max_lanes_per_bench}} lanes on one bench.
