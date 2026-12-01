# Screen map: acme_rent

This file is generated from `screen_map.csv` by `render_map.py`. Do not edit the tables by hand: edit the CSV and render again. Counts are recomputed by the script.

Rows: 19. Categories: 6.

## Legend

| Status | Meaning |
|---|---|
| built | Exists and works in the repository. |
| partly | One row with a built half and an unbuilt half; the notes say which. |
| doc-only | A runbook or step outside the product. Never counts as built. |
| mock-only | A mock-up or prototype exists. |
| planned | Only in a plan. |

Ids: `S-nn` for rows from discovery, `M-nn` for rows added by hand. Ids are stable; never renumber.

## When you need to, go to

| When you need to | Go to | Category | Where |
|---|---|---|---|
| Work with Customer form additions | Customer form additions (FS-customer-form-additions) | Onboarding | /app/customer; core form Customer |
| Work with Lease | Lease (DT-lease) | Day-to-day | /app/lease; DocType Lease |
| Work with Month-end Rent Run | Month-end Rent Run (RP-month-end-rent-run) | Month-end | /app/query-report/Month-end%20Rent%20Run; Report Month-end Rent Run |
| Work with Rent Due This Month | Rent Due This Month (NC-rent-due-this-month) | Insight | Number Card Rent Due This Month |
| Work with Landlord Settings | Landlord Settings (DT-landlord-settings) | Configuration | /app/landlord-settings; DocType Landlord Settings |
| Work with acme_rent.api.fix_orphan_schedules | acme_rent.api.fix_orphan_schedules (WM-acme-rent-api-fix-orphan-schedules) | Admin tools | api.py:10 |
| Work with Landlord Profile | Landlord Profile (DT-landlord-profile) | Onboarding | /app/landlord-profile; DocType Landlord Profile |
| Work with Sales Invoice: on_submit checks | Sales Invoice: on_submit checks (UF-sales-invoice-on-submit-checks) | Day-to-day | hooks.py doc_events Sales Invoice.on_submit |
| Work with Rent Roll | Rent Roll (RP-rent-roll) | Insight | /app/query-report/Rent%20Roll; Report Rent Roll |
| Work with Lease Template | Lease Template (DT-lease-template) | Configuration | /app/lease-template; DocType Lease Template |

## Categories

Primary category = where the user does the work. `also_used_in` names a second place.

### Onboarding (2)

Done once per company or record to make the app usable, or master data set at creation.

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| FS-customer-form-additions | Customer form additions | form section | built |  | on-event | /app/customer; core form Customer |  | configuration |
| DT-landlord-profile | Landlord Profile | doctype | built | owner | once | /app/landlord-profile; DocType Landlord Profile |  | configuration |

### Day-to-day (7)

Touched while creating or correcting a transaction, or clearing an exception queue.

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| DT-lease | Lease | doctype | built | owner | daily | /app/lease; DocType Lease |  |  |
| CT-rent-schedule | Rent Schedule | child table | built |  | per-document | /app/rent-schedule; DocType Rent Schedule |  |  |
| FS-sales-invoice-form-additions | Sales Invoice form additions | form section | built |  | per-document | /app/sales-invoice; core form Sales Invoice |  |  |
| BT-buttons-on-sales-invoice | Buttons on Sales Invoice | button | built |  | per-document | /app/sales-invoice; buttons in public/js/sales_invoice.js:3 |  |  |
| UF-sales-invoice-on-submit-checks | Sales Invoice: on_submit checks | user flow | built |  | never (automatic) | hooks.py doc_events Sales Invoice.on_submit |  |  |
| UF-sales-invoice-validate-checks | Sales Invoice: validate checks | user flow | built |  | never (automatic) | hooks.py doc_events Sales Invoice.validate |  |  |
| WS-acme-rent | Acme Rent | workspace | built |  | daily | /app/acme-rent; Workspace Acme Rent |  |  |

### Month-end (1)

Runs on an external calendar (month, quarter, year, regulator) with prepare, review and finish steps.

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| RP-month-end-rent-run | Month-end Rent Run | report | built | owner | monthly/quarterly | /app/query-report/Month-end%20Rent%20Run; Report Month-end Rent Run |  |  |

### Insight (2)

Read-only, for a decision or a health check, not for doing a task.

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| NC-rent-due-this-month | Rent Due This Month | number card | built |  | daily | Number Card Rent Due This Month |  |  |
| RP-rent-roll | Rent Roll | report | built | operator | daily | /app/query-report/Rent%20Roll; Report Rent Roll |  |  |

### Configuration (2)

Changes behaviour later and rarely (yearly, law or company change, something wrong).

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| DT-landlord-settings | Landlord Settings | doctype | built | owner | yearly | /app/landlord-settings; DocType Landlord Settings |  |  |
| DT-lease-template | Lease Template | doctype | built | owner | yearly | /app/lease-template; DocType Lease Template |  |  |

### Admin tools (5)

Rare, risky, for few people (install, repair, validate, audit, develop).

| Id | Name | Kind | Status | Who | How often | Where | Purpose | Also in |
|---|---|---|---|---|---|---|---|---|
| DT-audit-note | Audit Note | doctype | built | admin | on-event | /app/audit-note; DocType Audit Note |  | configuration |
| WM-acme-rent-api-fix-orphan-schedules | acme_rent.api.fix_orphan_schedules | whitelisted method | built |  | on-event | api.py:10 |  |  |
| IM-acme-rent-after-install | acme_rent: after_install | install/migrate step | built |  | on-event | hooks.py after_install |  |  |
| IM-patches-1 | Patches (1) | install/migrate step | built |  | on-event | patches.txt |  |  |
| BT-rebuild-rent-lines-on-sales-invoice | Rebuild rent lines (on Sales Invoice) | button | built |  | on-event | /app/sales-invoice; button in public/js/sales_invoice.js:4 |  |  |

## Counts

| Category | built | Total |
|---|---|---|
| Onboarding | 2 | 2 |
| Day-to-day | 7 | 7 |
| Month-end | 1 | 1 |
| Insight | 2 | 2 |
| Configuration | 2 | 2 |
| Admin tools | 5 | 5 |
| Total | 19 | 19 |

| Kind | Rows |
|---|---|
| button | 2 |
| child table | 1 |
| doctype | 5 |
| form section | 2 |
| install/migrate step | 2 |
| number card | 1 |
| report | 2 |
| user flow | 2 |
| whitelisted method | 1 |
| workspace | 1 |

| Confidence | Rows | Meaning |
|---|---|---|
| high | 9 | rule is decisive |
| med | 5 | LLM confirms |
| low | 5 | LLM decides |

## Review notes

Corrections from the review that were rejected or adapted, with a one-line reason.

None yet.
