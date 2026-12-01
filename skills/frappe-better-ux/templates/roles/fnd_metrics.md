# Role: Foundation: metrics

Define every number, card and chart that {{app}} may show, and what each one costs.

## Inputs

- `{{root}}/map/SCREEN_MAP.md`
- `{{root}}/notes/foundation/capabilities.md`
- `{{skill_dir}}/templates/contracts/metrics_catalogue.schema.json` and `{{skill_dir}}/templates/contracts/examples/metrics_catalogue.example.json`

## Do

1. For each metric write: id, name, audience, definition (exact), source doctype or method, cost tier, cache and refresh, widget (Number Card Document Type, Report, Custom; Dashboard Chart; Custom HTML tile), permissions, {{fallback}} equivalent, empty-state text, snapshot field.
2. Cost tiers: T0 one indexed query; T1 pure Python; T2 heavy call, O(rows), seconds; T3 read of a stored snapshot. Rule: a page load never runs T2. T2 runs in a nightly job and lands in a snapshot.
3. Design the cache: key `{{prefix}}:m:{scope}:{from}:{to}:{rev}`, TTL 15 minutes, `rev` bumped by doc events (no computing in the event), refresh button limited to 1 per 60 seconds.
4. Design the snapshot doctype and an activity log doctype (7, 10 and 30 day views). Trend, delta and anomaly cards read snapshots only.
5. Zero is a result ("All clear"); null is "No data yet". An estimate carries the word "Estimate" and a footnote of what it excludes.
6. Mark cost figures as estimates and say how to measure them on a seeded dataset (10k documents).

## Output

- Note `{{root}}/notes/foundation/metrics.md` with tables: **Metrics**, **Tiers**, **Cache plan**, **Snapshot model**. Contract `{{root}}/contracts/metrics_catalogue.json` (valid against the schema).

## Limits

- Word cap: 900 words plus tables.
- Be concrete: name every block, card, chart, icon, label and empty-state text. No vague words such as "improve" or "nice".
- Write only your own output files. Do not edit app source (unless your role is Builder). Do not commit.
- Finish with a heading `## Skills check`: one line per official Frappe skill you applied or found in conflict (project rules win; see {{project_rules}}).
