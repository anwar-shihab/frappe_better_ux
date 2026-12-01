# Gaps: acme_rent

Ranked by risk first, then by cost to fix. Code wins when a document disagrees with it. Risk and cost are left for the reviewer.

## Ranked gaps

| Rank | Gap (taxonomy name) | Evidence | Risk | Cost | Suggested category owner |
|---|---|---|---|---|---|
| 1 | no-reminders-or-jobs: Deadline-like date fields exist but the app declares no scheduler_events: nothing reminds users. | Lease.end_date, Rent Schedule.due_date |  |  | Month-end |
| 2 | onboarding-without-checklist: Onboarding screens exist but no Module Onboarding or Form Tour guides the user through them. | Customer form additions, Landlord Profile |  |  | Onboarding |
| 3 | unreachable-surfaces: These screens are not linked from any workspace, sidebar or dock. | Audit Note, Landlord Profile |  |  | Day-to-day |
| 4 | workspace-not-a-hub: Workspaces hold shortcuts only, no number cards, charts or custom blocks (no counts, due dates or health). | Acme Rent |  |  | Insight |

## Other gaps and surprises

- Surfaces not reachable from any workspace, sidebar or dock: Audit Note, Landlord Profile
- Rows that fit two categories: Audit Note, Customer form additions, Landlord Profile
- Rows where the rule was unsure (confidence low): 5

## Journeys per persona

Top 5 screens in order. Built path first; unbuilt steps go under "Coming".

### admin

| Step | Screen id | Name | Status |
|---|---|---|---|
| 1 | DT-audit-note | Audit Note | built |

Coming:

- none

### operator

| Step | Screen id | Name | Status |
|---|---|---|---|
| 1 | RP-rent-roll | Rent Roll | built |

Coming:

- none

### owner

| Step | Screen id | Name | Status |
|---|---|---|---|
| 1 | DT-lease | Lease | built |
| 2 | RP-month-end-rent-run | Month-end Rent Run | built |
| 3 | DT-landlord-settings | Landlord Settings | built |
| 4 | DT-lease-template | Lease Template | built |
| 5 | DT-landlord-profile | Landlord Profile | built |

Coming:

- none

## Review notes

None yet.
