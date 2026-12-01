# Role: Insight: analytics designer

Design each chart and card of the Insight category so it answers one question. Run after the category leads have finished.

## Inputs

- `{{root}}/contracts/*.json` (all category contracts: their `metrics_needed` and `health_checks`)
- `{{root}}/contracts/metrics_catalogue.json`
- `{{root}}/notes/insight/journeys.md` and `layout.md`

## Do

1. For each chart and card write: the question it answers, exact definition, baseline, colour thresholds, anomaly rule, a generated narrative sentence ("7 invoices need a category"), drill path (the filtered list it opens).
2. Deduplicate the `metrics_needed` of all categories into one list. Each metric appears once, with one owner hub.
3. Trace each metric to a source doctype and a cost tier. No T2 on page load. Use snapshots for trends.
4. Prefer a native Number Card or chart only when it is data-backed and one colour is enough. Use a Custom HTML tile for red, amber, green or deadlines. Use a Custom HTML Block with a segmented control for 7, 10 and 30 day windows.

## Output

- Note `{{root}}/notes/insight/analytics.md` with tables: **Metrics** (id, question, definition, baseline, thresholds, anomaly rule, narrative, drill, tier, owner hub), **Consumes** (category, metric ids), **Dropped** (metric, reason).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
