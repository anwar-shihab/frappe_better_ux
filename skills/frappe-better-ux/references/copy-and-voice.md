# Copy and voice

Every string a user reads: labels, buttons, banners, empty states, errors. Write them once,
in one voice, and check them by script where you can. The Frappe `technical-writing` skill
covers prose in docs. This file covers product text.

## 1. Voice

| Rule | Example |
|---|---|
| Calm, plain, second person | "Your changes will be lost." |
| Active verbs, no jargon, no blame | "Add a category", not "Category is required" |
| Sentence case everywhere | "Invoices to fix" |
| Buttons start with a verb | "Turn on checks", "Fix them" |
| No exclamation marks, no emoji | |
| Warnings name the consequence | "Invoices are not getting a category until you turn this on." |
| No internal ids in user text | no claim ids, rule ids, check ids, doctype slugs |

Ids belong in comments, docs, PRs and tests. A string that shows an id to a user is a bug.
Grep for the id pattern of your project as a test.

## 2. Error anatomy

| Part | Limit | Example |
|---|---|---|
| What happened (title) | 6 words | "Could not load categories" |
| Why (one sentence) | plain | "The server did not answer, so no data was changed." |
| What to do | a button or next step | [Reload] |

Never show a raw trace. Say what is safe: "No data was changed."

## 3. Empty states, zero and null

| State | Text |
|---|---|
| Empty area | what the area shows, then one action: "Returns you prepare appear here. Prepare a return." |
| Zero | "All clear" with a tick. Zero is a result. |
| Null or not computed | "No data yet" and why |
| Loading | skeleton, no spinner text |
| Failed | the error anatomy above |

## 4. Fixed formats (decide before you write any card)

| Item | Format |
|---|---|
| Money | currency code first, two decimals, thousands separator: `AED 18,420.50` (use `fmt_money`) |
| Numbers | `12,345` |
| Dates | `28 Jan 2027` (never `01/02/27`) |
| Periods | `Q4 2026`, `Jan 2027` |
| Durations | "12 days left", "3 days overdue" |
| Ids shown to users | grouped as the authority prints them, fictional in mocks |
| Mode words | Live, Sandbox, Preview, always paired with a pill |

Use Frappe formatters in code (`formatdate`, `fmt_money`, `frappe.format`). Do not format by
hand in JS or Python.

## 5. Labels

- Sidebar and tab labels: 24 characters or fewer.
- Card labels: say what to do or what the number is. "Invoices to fix", not "Count".
- Pill words: Active, Draft, Blocked, Estimate, Preview. Pair colour with the word.
- Link rows: noun phrases for places ("Returns"), verbs for tasks ("Fix invoices").

## 6. Translation and Arabic or other RTL languages

- Wrap every user string in `__()` (JS) or `_()` (Python).
- Use `{0}` slots, never string concatenation: word order differs by language.
- Plural: do not build "1 invoices". Write "Invoices: 1" or use a message with a slot.
- Store `check_id` and `facts`, render the sentence at read time (see
  `health-and-notifications.md`).
- Wrap embedded Latin tokens in `<bdi>` so digits and ids keep their order in RTL.
- Short labels survive longer languages. Test with strings 30 percent longer.
- Ship drafts in another language marked "for review" until a native speaker approves.
- Decide whether amounts and ids keep Latin digits in the RTL UI. Ask the domain owner and
  mark the choice OPINION.

## 7. Banner text patterns

| Case | Text |
|---|---|
| Blocker | "{n} invoices have no category. They are left out of your return." [Fix them] |
| Warning near a date | "Your return is due in {n} days. {m} checks still fail." [Review] |
| Info | "You can turn on automatic categories." [Learn how] |
| All clear | "All checks pass." (no button) |

## 8. Test the copy

- A test that fails when a user-visible string contains an id pattern.
- A test that every `title` in the catalogue is under 60 characters and ends without a full
  stop (titles) or with one (sentences).
- A screenshot pass in RTL to find truncation.
- A read-aloud pass: would a new user know what to click?

## 9. String register

Keep one file with every user string by surface. It is the review input for lens C.

| Surface | Key | Text (en) | Notes |
|---|---|---|---|
| Home hero | `hero.title` | "Finish setup to start" | shown until all required steps are done |
| Home hero | `hero.cta` | "Continue setup" | one primary button |
| Card | `card.to_fix.label` | "Invoices to fix" | click opens the filtered list |
| Card | `card.to_fix.zero` | "All clear" | tick icon |
| Card | `card.to_fix.null` | "No data yet" | with reason line |
| Sidebar | `nav.home` | "Home" | first row |
| Banner | `banner.blocker` | "{0} invoices have no category. They are left out of your return." | button: "Fix them" |
| Empty | `empty.returns` | "Returns you prepare appear here." | button: "Prepare a return" |
| Error | `err.load.title` | "Could not load categories" | why and button follow |
| Pill | `pill.preview` | "Preview" | with flask icon |

Fields: surface, key, text, plural rule, RTL note, owner, status (draft, reviewed).

## 10. Word list

| Use | Avoid |
|---|---|
| Fix | Remediate |
| Set up | Configure (as a verb for first use) |
| Turn on | Enable the feature flag |
| Needs attention | Exception |
| Estimate | Approximate value |
| Left out | Excluded from computation |
| Return, invoice, supplier | internal doctype names |

Use the words your users use. Ask for the three terms they say aloud when they describe
their work, and use those.
