# Foundation: {{app}} (binding)

Every later agent reads and follows this document. A deviation goes to "Open questions", never into silent divergence. Source notes: `notes/foundation/*.md`. Contract data: `contracts/foundation.json`.

Target: Frappe {{target}}. Fallback: {{fallback}}. Prefix: `{{prefix}}`.

## Resolved conflicts

| Topic | Lane A said | Lane B said | Decision | Why (one line) |
|---|---|---|---|---|

## Contract 1: Navigation tree

Limits: at most 7 top-level sections; labels at most 24 characters; icons on sections only; Home first, Settings last; no row for an unbuilt feature.

| Node | Label | Icon | Opens | Badge (how computed) | Roles | Default state |
|---|---|---|---|---|---|---|

Dock entries (one per app):

{{fallback}} variant (workspace tree with `parent_page`):

## Contract 2: Tokens and components

| Role | v16 variable | {{fallback}} fallback | Alias `--{{prefix}}-*` |
|---|---|---|---|

Components (13): hero, stat tile, deadline card, pill, check row, steps, callout, empty state, key-value list, mini chart, timeline, segmented control, skeleton. Each has tones ok, warn, bad, info.

| Component | Class | Props | Used by |
|---|---|---|---|

## Contract 3: Health

Catalogue: `contracts/health_catalogue.json`. Engine advises, never blocks.

| Rule | Value |
|---|---|
| Severities | blocker, warn, info |
| Throttle | one notification per check per day (info weekly) |
| Snooze | at most 30 days; ends early if the fingerprint worsens; blockers cannot be dismissed |
| Surfaces | desk banner, workspace panel, form banner, Notification Log, opt-in digest |

API signatures:

## Contract 4: Metrics

Catalogue: `contracts/metrics_catalogue.json`. Cost tiers: T0 one indexed query, T1 pure Python, T2 heavy, T3 snapshot read. A page load never runs T2.

| Metric id | Widget | Tier | Owner hub |
|---|---|---|---|

Cache key: `{{prefix}}:m:{scope}:{from}:{to}:{rev}`. Snapshot doctype:

## Contract 5: Delivery on {{target}} and {{fallback}}

| Element | {{target}} | {{fallback}} | Evidence |
|---|---|---|---|

## Contract 6: Naming

| Thing | Rule |
|---|---|
| Files and folders | |
| Doctypes | prefix with the app, never a core name |
| Report names | unique; never equal to a core report |
| CSS | `.{{prefix}}-*`, logical properties only |
| JS | namespace `{{prefix}}.ux` |
| Throwaway test documents | `ZZ {{prefix}} Tmp ...` |
| Sidebar titles | never equal to a doctype slug |

## Contract 7: Build tasks

| Id | Title | Files | depends_on | Effort (days) | Risk | v15 fallback | Acceptance |
|---|---|---|---|---|---|---|---|
| F-01 | | | | | | | |

## Open questions

1. (add a question)
