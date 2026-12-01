# Foundation decisions (the binding document, sanitised)

The synthesis agent read six lane notes and wrote one document with 7 numbered contracts. Every later
agent was told "read it and follow it; deviations go to open questions". This file keeps the decisions
that apply to any app. Thresholds marked OPINION were not yet validated by a domain expert.

## 1. Conflicts the synthesis agent resolved

| # | Conflict | Decision | Rule to reuse |
|---|---|---|---|
| C1 | Navigation lane used a doctype that the capability lane showed to be inert in Frappe 16.x | Verified source wins; ship `Sidebar` plus `Dock` | A design never beats a source-verified capability |
| C2 | Two lanes used different red/amber/green day thresholds | One rule: more than 14 days ok, 7 to 14 warn, under 7 or overdue bad, filed grey (OPINION) | One threshold table, owned by the design system |
| C3 | Metrics lane and health lane both built alerts | The health engine owns alerts; metrics keeps snapshots and activity | One owner per concept |
| C4 | Navigation counts and the health banner were two server calls | One boot-time call returns both | One round trip per page load |
| C5 | A mock used old colour variables | Superseded; all mocks and blocks use the design-system tokens | Tokens are the only colour source |
| C6 | Activity retention: 180 days against longer legal retention for key rows | 180 days by default through Log Settings; selected row types kept longer | Retention differs per row type |
| C7 | Five hub workspaces against v15 having only `parent_page` | Keep five workspaces; v16 groups through the Sidebar, v15 through `parent_page` | Design for v16, map to v15 |
| C8 | App icon: a stock icon suggested, then rejected (read as the wrong sector) | Own sprite symbol, with a stock icon as fallback | Check the icon against the product |

## 2. Navigation: Variant B, one home plus five hubs

Three variants were built as real HTML and screenshots: A flat, B home plus hubs, C one tree per persona.
B won on these criteria: fewest clicks to the most common task, works on v15, one place for health,
no duplicate trees to maintain.

| Row | Hub | Icon | Opens | Pill |
|---|---|---|---|---|
| 1 | Home | house | home workspace | red dot when any warning |
| 2 | Setup | rocket | setup workspace | `3/5` blue until complete, then hidden |
| 3 | Daily work | receipt-text | daily workspace | amber count of items needing attention |
| 4 | Period close | calendar-check | cycle workspace | days to deadline, coloured by the C2 rule |
| 5 | Insight | chart-column | insight workspace | none |
| 6 | Settings and tools | sliders-horizontal | settings workspace | none |

Rules that apply to any app:

- Icons on section rows only. Leaf rows have none.
- A sidebar title must not equal a doctype slug (Frappe refuses it).
- A row for a feature that is not built yet is `hidden: 1`. No dead links.
- Each workspace has at most 12 blocks, starts with a header and ends with a "Back to Home" shortcut.
- Home has a fixed shape: hero block, health panel, four number cards, one chart, an activity timeline.
- Persona is served by default landing and Home content, not by separate trees.
- v15 fallback: same workspaces with `parent_page` set; counts become number cards on Home; the Sidebar and Dock files live in a v16-only folder.

## 3. Design system

| Decision | Why |
|---|---|
| One root class and one component prefix (`.uaetax-*`), own variables aliased once from Frappe tokens (`--u-*`) | One place to change; v15 fallback names live in the alias list |
| Only tokens verified in the compiled desk CSS | Mock-ups look like the real desk |
| 13 components: hero, stat tile, deadline, pill, check row, step tracker, callout, empty state, key-value, mini chart, timeline, segmented control, skeleton | Enough for every screen in the plan |
| Tones are `ok`, `warn`, `bad`, `info`; colour is never the only signal | Accessibility |
| Text only through `textContent`; logical CSS properties only | Safety; right-to-left support |
| Zero is a result ("All clear"); null is "No data yet" | Honest empty states |
| Custom HTML Block is workspace-only and uses a shadow root, so CSS and JS are pasted into each block by one build script | Verified in source; a test asserts every copy is identical |
| Voice: sentence case, second person, verb-first buttons, error text says what, why and what next | Consistent copy |

## 4. Health and notification engine

- A catalogue of checks, each with id, severity, scope, area, detection, cost tier, fix link, dismiss mode, audience.
- A pure `evaluate(check, ctx)` on plain dicts, so it is unit-testable without a bench.
- It reads and advises. It never blocks a document; blocking stays in the document event handlers.
- Surfaces: a banner at the top of the workspace, a banner on the form, a row in the health panel.
- Modes (live, preview, sandbox) always appear with a pill.
- Activity views for 7, 10 and 30 days read a log doctype.

## 5. Metrics

- A JSON catalogue: definition, source doctype, cost tier T0 to T3, cache time, refresh, card or chart type, permissions, v15 equivalent, empty-state text.
- Rule: no T2 or T3 query on page load; those are served from a daily snapshot.
- Costs were flagged as estimates to measure, not facts.

## 6. Naming contract

Files, doctypes, CSS prefix, JS namespace and workspace names are fixed in the foundation document so
parallel builders never invent names. The throwaway test data prefix is also fixed there.

## 7. Build tasks

The foundation produced tasks `F-01` and up, each with files, dependencies, effort in days, risk and
a v15 fallback. Category leads later added `{category}-nn` tasks that depend on them.
