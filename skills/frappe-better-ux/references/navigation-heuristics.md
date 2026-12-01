# Navigation heuristics: designing the tree, Home and hubs

Decision rules for the sidebar, dock, Home and hub pages. The mechanics (JSON, paths) are
in `frappe-v16-navigation.md` and `workspaces-and-blocks.md`. Numbers here (7 sections, 24
characters, 14 days) are OPINION from one case study. Keep them as config, not law.

## 1. Choose a variant by score

Draw three variants as real HTML on the live desk CSS, then score them.

| Variant | Shape |
|---|---|
| A flat | One workspace, many shortcuts |
| B home + hubs | One Home workspace plus one hub per usage category |
| C persona | One tree per persona |

Criteria (1 to 5 each): maps 1:1 to usage categories; clicks to a "fix list"; one person
wearing several hats; build cost; works on v15.

Result in the case study: B won. Personas are served by **default landing and Home content**,
not by separate trees, because one person usually wears several hats. Choose C only when
roles never overlap. Write the scores down with the reason.

## 2. The tree

| Rule | Value |
|---|---|
| Top-level nodes map 1:1 to usage categories (see `categorisation-rubric.md`) | not to personas |
| Order = reading order of the work cycle | get ready, do daily, close, look back, tune |
| Home first, Settings or Admin tools last | |
| Max top-level sections | 7 |
| Label length | 24 characters or fewer |
| Label style | sentence case, plain verbs ("Fix invoices", not "Invoice Exception Management") |
| Rarely used sections | `keep_closed: 1` |
| A setup section | collapses itself at 100% |
| Icons | on sections only; leaf rows get none (6 icons to learn, not 25) |
| Core doctypes | only as filtered rows ("Invoices to fix"); never renamed; never a global menu entry |
| Unbuilt features | hidden, never a dead link |
| Role | landing page by role, not a tree per persona |

Write the tree as a node table before any JSON:

| Node | Icon | Opens | Count (how computed) | Roles | Default state |
|---|---|---|---|---|---|

## 3. Home

Order of blocks, top to bottom:

1. **Hero** when setup is incomplete (what is missing, one primary button). Gone when done.
2. **Deadline or status card** coloured by days left (more than 14 ok, 7 to 14 warn, under 7
   bad, finished grey), if the app has a calendar.
3. **Three or four number cards**, each answering "what do I do next?"
4. **One chart** that shows a trend the user cares about.
5. **Activity list** (last 7 / 10 / 30 days) or the health panel.

Number card rules:

- Say what to do: "7 invoices need a category". Click opens the filtered list.
- Zero is a result: "All clear" with a tick. Null is "No data yet".
- A native card or chart only when the data is stored and one colour is enough. Use a Custom
  HTML tile when red, amber, green or a deadline is needed.

## 4. Hubs

- One hub per category that has at least three real surfaces. Otherwise fold into Home.
- Each hub owns distinct numbers. Do not repeat a card across hubs.
- Start with a header block. End with "Back to Home".
- Max 12 blocks per workspace.
- Name a hub by the user's goal ("Month-end"), not by the doctype ("Return").

## 5. Counts on sidebar rows

See `frappe-v16-navigation.md` section 6. Colour code: amber needs action, blue progress, red
dot blocking. Zero shows nothing. A failed call shows nothing.

## 6. Journeys decide the layout

For each persona and category, write the journey first:

| Part | Content |
|---|---|
| Moments of truth | the 3 points where the user decides if the product is good |
| Anxieties | "am I ready?", "did it save?", "who sees this?" |
| Questions per step | what next, am I done, what did this change |
| Failure and recovery | what goes wrong and how the user gets back |
| Frequency | how often, how long |
| Success measures | time to first value, errors prevented |

Then the layout: for every page, list each block, each field placement, and whether the
element is a workspace block, a Custom HTML Block, a form section or an HTML field.

Persona journey rule: top five screens in order, built path first, unbuilt under "Coming".

## 7. Guided experience

No wizard display type exists (see `forms-and-guided-flows.md`). Pattern: Module Onboarding
block plus one stepper page that does not replace the form.

## 8. Anti-patterns

| Anti-pattern | Instead |
|---|---|
| 25 icons in one sidebar | 6 section icons |
| A tree per persona | landing by role |
| A card repeated on every hub | each hub owns its numbers |
| A modal on every load | a banner strip, closable until tomorrow |
| Dead link to a planned feature | hide it |
| Renaming a core doctype | filtered row with your label |
| Counts that run a T2 query | read the snapshot |
| Deep `parent_page` tree on v16 | Sidebar sections |
| A setup form of 40 fields | checklist plus stepper plus Advanced section |

## 9. Worked example (fictional "Acme Rent")

| Node | Icon | Opens | Count | Roles | Default |
|---|---|---|---|---|---|
| Home | house | Workspace "Acme Rent" | none | all | open |
| Day to day | list-checks | hub "Day to day" | leases needing action (T0) | Operator, Manager | open |
| Month-end | calendar-check | hub "Month-end" | days to close (T1) | Manager | open |
| Insight | chart-column | hub "Insight" | none | Manager | open |
| Setup | settings | hub "Setup" | setup steps left (T0) | Admin | closed after 100% |
| Tools | wrench | hub "Tools" | none | Admin | closed |

Rows under "Day to day": Home, Leases to renew (filtered list), Overdue rent (filtered list),
Rent roll (report). Six section icons are enough. Leaf rows have none.

## 10. Questions to ask before you finalise the tree

1. Can a new user find "what do I do first?" without reading a help page?
2. Does every section name match a verb or a goal in the user's own words?
3. Is any section empty or nearly empty? Fold it into Home.
4. Does any label need more than 24 characters? Shorten the label, not the meaning.
5. Is any core doctype visible with its own name? Replace it with a filtered row.
6. Are all rows real on both versions? List the v15 differences.
7. Does each persona land somewhere useful? Set the default workspace by role.
