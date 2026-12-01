# The six categories applied to this app

A category answers "when does a person open this screen?", not "what is it about?". One primary
category per row. A second use goes in `also_used_in`.

## 1. The categories and their questions

| Category | Question it answers | Cadence | Main persona here |
|---|---|---|---|
| Onboarding | What must exist before the app can work? | once | founder, finance head |
| Day-to-day | What do I touch while I do normal work? | daily or per document | accountant |
| Period close and filing | What must I do before the deadline? | monthly or quarterly | finance head, accountant |
| Insight | How are we doing? Read-only | weekly | founder, finance head |
| Configuration | What do I change rarely? | on event | finance head, admin |
| Admin tools | What repairs, migrates or tests data? Risky | rare | admin |

Rename "period close" to your own cycle (config key `cycle_label`). Drop it if the app has no calendar.
Keep a category only if it has a different cadence or a different person.

## 2. Counts from the real map (93 rows)

| Category | built | partly | doc-only | mock-only | planned | Total |
|---|---|---|---|---|---|---|
| Onboarding | 5 | 1 | 4 | 3 | 8 | 21 |
| Day-to-day | 8 | 0 | 0 | 10 | 5 | 23 |
| Period close and filing | 8 | 1 | 3 | 3 | 3 | 18 |
| Insight | 1 | 1 | 0 | 2 | 1 | 5 |
| Configuration | 8 | 1 | 0 | 1 | 4 | 14 |
| Admin tools | 6 | 1 | 2 | 1 | 2 | 12 |
| Total | 36 | 5 | 9 | 20 | 23 | 93 |

Reading the table: only 36 of 93 rows were real, built screens. Insight had one built row, which is the
gap the whole run was about. Day-to-day had 10 mock-only rows: designs that existed as pictures only.

## 3. How individual screens were placed

| Screen (generic name) | Category | Rule | Reason |
|---|---|---|---|
| Single "profile" doctype with identity and period | Onboarding, also Configuration | single doctype, once per company | Created once, edited rarely |
| Custom fields on the Item, Supplier, Address forms | Onboarding | master data | Reviewer moved these from Configuration: you set them while you load master data |
| Tax tab on the Customer form | Onboarding | same reason | Applied beyond the review as a consistency fix |
| Custom fields on Sales and Purchase Invoice | Day-to-day | transaction doctype | Touched on every document |
| Return report and details report | Period close | report with a period filter | Used at each filing |
| Code lists (three) | Configuration | master doctype, rarely changed | |
| "Fix old invoices" tool and back-test tool | Admin tools | patch or CLI, risky | |
| Month-end checklist, filing guide, cutover decision | Period close, status doc-only | lives in a document, not the app | Reviewer: not a built screen |
| Workspace home | Day-to-day | landing page | Built, plus a mock-only row for the planned extras |

## 4. Status vocabulary

| Status | Meaning |
|---|---|
| built | in code and reachable in the running app |
| partly | in code but incomplete or not reachable |
| doc-only | exists only in a document or runbook |
| mock-only | exists only as a design picture |
| planned | decided, not started |

Without `doc-only` the first count was 43 built. The honest number was 36.

## 5. Gaps found by the triage (generic checklist)

| Gap | Seen here as |
|---|---|
| Workspace is not a hub | six shortcuts, no counts, no due date, no health |
| Onboarding without a checklist | only an error message "create a profile first" on other screens |
| No stored state for the main output | the return report had no saved, locked copy |
| No reminders or scheduled jobs | a calendar concept with an empty `scheduler_events` |
| Insight empty | one report, no cards, no charts |
| Surfaces reachable only by menu | two reports not on any workspace |
| Docs disagree with code | listed in the gaps file; code wins |

## 6. Persona journeys

For each persona the map lists the top 5 screens in order. The built path comes first; screens not yet
built are listed under "coming". The founder had 3 of 5 unbuilt before the fix, which is why the plan
put onboarding and Home first.
