# Case study: a regional VAT app becomes a product-like desk UX

This folder is the sanitised story of the run that produced the `frappe-better-ux` skill. The app is
`uae_tax`: a Frappe and ERPNext app for value-added tax (VAT) in one country. It had a profile
doctype, a VAT return report, custom fields on stock forms, and one workspace with six shortcuts.
The goal was a desk UX that feels like a product, and that is clearly better than the best regional
compliance app we could benchmark.

Everything here is fictional or generic. There is no company name, person, tax registration number,
claim id or machine path. Numbers are from the real run and are approximate where marked.

## Read in this order

| File | What you get | Read it when |
|---|---|---|
| `case-study.md` | Starting state, 11 stages with timings, effort numbers, lessons | You want the story and the numbers |
| `foundation-decisions.md` | The binding decisions (home plus five hubs, tokens, health engine, v15 fallback) | You design navigation for your own app |
| `categories-applied.md` | The six categories applied to this app, with counts | You triage your own screens |
| `review-findings.md` | What the independent reviewers caught, and the fix pattern | You plan review lanes |
| `artefacts.md` | Every artefact: filename, what it contained, which stage made it | You want to know what to expect on disk |
| `fbux.yaml` | A complete config for this app, in the schema of `docs/config.md` | You write your own `fbux.yaml` |
| `units.yaml` | The unit DAG (66 units) in the `swarmkit.py` schema | You edit a plan before launch |

## How to use the worked config

1. Copy `fbux.yaml` to your work folder and replace `app`, `modules`, `prefix`, `product`, the bench
   `path`, `site`, `url` values, `personas` and `role_persona`.
2. Run `python3 scripts/fbux_config.py check --config fbux.yaml`. Fix every error it prints.
3. Run `python3 scripts/swarmkit.py plan --config fbux.yaml` to get your own `units.yaml`. Compare it with
   the one here. The shape must match; the unit list changes with your categories and lanes.

The placeholders you must change are the bench paths, site names, ports, the reference app path and the
role names. The category ids, capture settings and model rules are safe defaults.

## Generic or app-specific?

| Part | Generic (reuse) | App-specific (do not copy) |
|---|---|---|
| Stages, gates, marker files | yes | |
| Six categories and their questions | yes (rename "period close" to your cycle) | the VAT calendar |
| Status vocabulary (built, partly, doc-only, mock-only, planned) | yes | |
| Navigation shape: one home plus hubs | yes | the five hub names |
| Tokens, health engine, metrics tiers | yes | the thresholds for filing deadlines |
| Pitfalls list | yes | the report names and tax rules |
