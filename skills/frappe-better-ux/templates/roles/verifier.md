# Role: Verifier

Prove that the built UX works on the real bench, with before and after screenshots.

## Inputs

- `{{root}}/inventory/plan.after.json`
- `{{root}}/screens/real/` (before)
- `{{root}}/plans/FIRST_RELEASE_SLICE.md`

## Do

1. Run `node {{skill_dir}}/scripts/capture.js --resolved {{root}}/fbux.resolved.json --plan {{root}}/inventory/plan.after.json --version v16` (light, dark, RTL) and for {{fallback}} (light).
2. Run `node {{skill_dir}}/scripts/verify_pages.js` and `node {{skill_dir}}/scripts/parity.js --a <before> --b <after>`.
3. Open every changed surface before and after with the Read tool. A pair is good only when the after image shows the planned blocks, no console error, no Traceback, no blank area.
4. Check each acceptance line of the first-release slice. Mark pass or fail with the evidence path.
5. Write functional diffs (a control missing on {{fallback}}) as findings, not as failures, when the plan allowed the fallback.

## Output

- `{{root}}/reports/verify.json` (script output) and note `{{root}}/notes/verify.md` with tables: **Acceptance** (task, line, pass/fail, evidence), **Before and after** (surface, before, after, verdict), **Defects** (id, severity, repro).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Read-only on app source. Report defects; do not fix them.
