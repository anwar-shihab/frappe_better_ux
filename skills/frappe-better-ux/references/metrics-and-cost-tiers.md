# Metrics, cost tiers, snapshots and trends

How to decide which numbers a Home page shows, what each costs, and how to keep the desk
fast. Facts about Frappe are V (16.61.0) unless marked H. All cost figures are design
estimates (OPINION). Measure on a seeded dataset before you promise a speed.

## 1. The four tiers

| Tier | Source | Typical cost | Allowed where |
|---|---|---|---|
| T0 | one indexed count or sum | milliseconds | page load, cards, banners |
| T1 | pure python on a settings record | microseconds | page load |
| T2 | a heavy engine call over many documents (O(lines)) | seconds | **nightly job or cache fill only** |
| T3 | a read of stored snapshot rows | milliseconds | page load, trends, deltas, anomalies |

**Rule: a dashboard never runs T2 per viewer.** The number of viewers must not change the
load on the database.

## 2. Cache and revision counter

```text
cache key  = <app>:m:{company}:{from}:{to}:{rev}      TTL 15 min
rev        = Redis INCR, bumped by doc_events (no compute) on the documents that feed the metric
nightly    = cron job computes T2 once per scope and writes the snapshot
refresh    = whitelisted method, 1 call per 60 s per scope
```

- A `doc_events` handler only increments the counter. It never computes.
- `hooks.py` needs a `scheduler_events` entry for the nightly job. Check that it exists.
- One engine call per scope and period feeds every T2 metric on the page.

## 3. Metric catalogue (the contract)

One JSON file, one row per metric. Validate it against
`templates/contracts/metrics_catalogue.schema.json`.

| Field | Meaning |
|---|---|
| `id` | `M01`, `M02`, ... stable |
| `name`, `definition` | one sentence a user understands |
| `source` | doctype or engine function |
| `tier` | T0 to T3 |
| `widget` | `number_card`, `chart`, `html_tile`, `table`, `banner` |
| `cache`, `refresh` | TTL and refresh rule |
| `permissions` | roles |
| `empty_state` | the exact text for zero and for null |
| `v15` | equivalent or "none" |
| `estimate` | true when the value is not final; label it "Estimate" |

Every metric must trace to a source doctype and a tier. A metric with no source is a wish,
not a metric.

## 4. Choosing the widget

| Situation | Widget |
|---|---|
| A count of documents with a filter | Number Card, Document Type |
| A count that must open a filtered list with a specific route | Number Card, Custom (returns `route`, `route_options`) |
| Status that needs red, amber, green | Custom HTML Block tile (a Number Card has one colour) |
| A time series on stored rows | Dashboard Chart (Count or Sum) on the snapshot doctype |
| Mix by category with signed amounts | Dashboard Chart Source (Custom). Group By ignores sign rules. |
| A window the user picks (7, 10, 30 days) | Custom HTML Block with a segmented radiogroup |
| A ranked list with bars | Custom HTML Block table |

Number Card limits (V): one static colour, no server cache, one call per load
(`public/js/frappe/widgets/number_card_widget.js:205`). Dashboard Chart results are cached
in Redis under `chart-data:<name>` (`desk/doctype/dashboard_chart/dashboard_chart.py:380`).

## 5. Snapshot pattern

A snapshot doctype holds the results of T2 work, so every trend is a T3 read.

| Part | Fields |
|---|---|
| Key | scope (company), grain (Day, Month, Period), kind (Scheduled, Manual, Period Close, Test), period_start, as_of |
| Money | totals you want to chart |
| Counts | documents, drafts, missing data |
| JSON | mixes, top items (ids and amounts only, no names), anomalies, delta, findings |
| Markers | review state, reviewed by/on, closed on, due date |
| Housekeeping | computed_at, is_frozen, source_rev, engine_version |

Rules:

- No user can create a snapshot. The system and the nightly job write.
- Closed periods freeze after 45 days. The current and previous two periods recompute
  nightly. Day rows are pruned after 400 days. (All numbers are OPINION.)
- Names of parties in a snapshot may leak. Store ids, show a name only if the viewer may
  read the party.
- If the app has no stored state for its main output (a return, a report, a run), that is a
  GAP: the metric needs a stored record first. Do not fake it from filters.

## 6. Trends, deltas, anomalies

- Period over period: `(this - previous) / previous`, shown with a sign and a word.
- Anomaly: simple and explainable. For example "more than 2 standard deviations from the
  trailing 6-period mean" or "ratio changed by more than 20 points". Show the sentence:
  "Credit notes are 12 percent of sales, up from 4 percent." No black boxes.
- Narrative sentence per chart: one line that says what to look at.
- Trends read snapshots only (T3). They never recompute.

## 7. Activity log

An append-only doctype: timestamp, scope, user, event_type, severity, reference, summary (plain
words, no ids that mean nothing, no party data), detail (masked old and new values JSON),
`alert_key` (dedupe). Frappe's `Version` doctype already tracks edits: store a link, not a
copy. Retention through Log Settings; events with a legal retention need their own pruning.

## 8. Estimates and honesty

- A value that is not final carries the word "Estimate" and a footnote of what is excluded.
- A card that cannot compute shows "No data yet" and a reason, never `0`.
- Never invent a benchmark, rate or date. If the number comes from a rule, cite the rule id
  in the catalogue row (docs only).

## 9. Measuring

```bash
# seed 10 000 documents on a throwaway site, then:
bench --site <site> execute <app>.api.cards.<fn>          # time it
bench --site <site> console <<'PY'
import time, frappe
t = time.perf_counter()
frappe.call("<app>.api.cards.<fn>")
print(round(time.perf_counter() - t, 3), "s")
PY
```

Write the measured numbers next to the estimates in the catalogue. Replace the OPINION tag
with the date and dataset size.

## 10. Checks for the lead

- Every metric has a tier, a source, an empty-state text and a v15 note.
- No T2 metric appears on a page-load path.
- Each hub owns its numbers (no card repeated across hubs).
- The snapshot has retention and a freeze rule.
