# Microcopy guide for {{app}}

Binding for every string a user sees. Language of source strings: English. Draft translations are marked "for review". Tone: calm, plain, active.

## Voice rules

| Rule | Do | Do not |
|---|---|---|
| Second person | "Your return is ready." | "The user's return is ready." |
| Sentence case | "Add a lease" | "Add A Lease" |
| Verb first on buttons | "Review 7 invoices" | "Invoices review" |
| One idea per sentence, 20 words at most | | |
| No exclamation marks, no emoji, no jokes | | |
| No internal ids (claim, ticket, rule or task ids) in user strings | "Tax code is missing." | "RULE-14 failed." |
| Say the consequence of a warning | "Without a category the invoice is left out of the return." | "Category missing." |

## Error: what / why / what to do

- What (6 words or fewer, as the title): "Lease has no start date"
- Why (one sentence): "Rent cannot be scheduled without it."
- What to do (the button): "Set start date"

## Empty state

Say what the area shows, then give one action.

- Example: "Leases you add appear here. Add your first lease to see rent due."
- Button: "Add lease"

## Numbers and zero

| Case | Text |
|---|---|
| Zero items that need action | "All clear" with a check icon |
| No data yet (null) | "No data yet" |
| An estimate | "Estimate" plus a footnote of what is left out |

## Banners and notifications

- A banner shows only for blockers, or for warnings near a deadline. Never a modal at startup.
- One banner at a time. "Hide until tomorrow" is allowed for warnings; blockers cannot be hidden.
- A notification says what changed and links to the fix. At most one per check per day.

## Fixed formats

Decide once and write them here. Example for a fictional currency and locale:

| Item | Format |
|---|---|
| Money | `USD 18,420.50` (code, space, thousands comma, two decimals) |
| Date | `28 Jan 2027` |
| Period | `Jan to Mar 2027` |
| Duration | `12 days` (wrap numbers in `<bdi>` for right-to-left) |

## Length and RTL

- Labels at most 24 characters; buttons at most 3 words.
- Allow 30 percent more room for translated strings.
- Wrap embedded Latin tokens (ids, codes, numbers with units) in `<bdi>`.

## Review checklist

- [ ] No internal ids, no jargon, no blame.
- [ ] Every error has what, why and a next step.
- [ ] Every empty state has one action.
- [ ] Draft translations are marked for review.
