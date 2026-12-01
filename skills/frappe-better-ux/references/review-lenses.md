# Review lenses

Three independent reviews run after the dependency map and before any code is written. A
different (stronger) model reads, edits nothing, and reports. A separate re-plan unit applies
the findings. Use the same lenses on the finished build in phase 10.

## 1. Rules for every review

- Read only. No edits, no commits.
- Output: `notes/review_<lens>.md`, max 900 words plus tables.
- Findings table: severity (blocker, high, medium, low), where, issue, concrete fix.
- End with "5 things that take it from good to exceptional".
- Give the reviewer the bench source, the repo, the screenshots and the plans. A reviewer that
  cannot read the source finds only style issues.
- A re-plan applies each finding or records a rejection with a reason under "Review notes".
  Every blocker and high finding is closed or rejected with a reason before the build starts.

## 2. Lens A: product and UX

| Question | Check |
|---|---|
| Is it 10x better than the reference app (or than the stock desk)? | compare screenshots pairwise |
| Coherent and beautiful? | one voice, one set of components, no style drift between swarms |
| Sidebar, icons, hierarchy right for each persona? | walk each persona's top five tasks |
| Onboarding and Home intuitive? | can a new user say what to do next in 5 seconds? |
| Notifications helpful, not noisy? | count banners and alerts on a bad day |
| Anything missing or over-designed? | list cut candidates |
| Which mock-ups look weak? | open the PNGs, do not rely on descriptions |

## 3. Lens B: Frappe feasibility

| Question | Check |
|---|---|
| Does every mechanism claim hold on the bench? | open the file and line; run it |
| What will not work? | e.g. a form-level Custom HTML Block, a Number Card with value colours |
| Page-load cost | any T2 on a load path is a blocker |
| Upgrade and uninstall safety | `standard: 1` overwrites; leftover custom data |
| Permissions | each API and report has the shared check; test as Guest |
| Fallback realism | does the v15 variant really work with that JSON? |
| Estimates | are effort days plausible? |
| Wave conflicts | does any file belong to two tasks in one wave? |

## 4. Lens C: accessibility, RTL, copy, risk

| Area | Check |
|---|---|
| Contrast and focus | tones pass contrast in light and dark; focus ring visible |
| Screen reader and keyboard | roles, `aria-*`, tab order, radiogroup arrows reversed in RTL |
| RTL | logical properties; `<bdi>`; icons that flip meaning; text length |
| Dark | no hard-coded hex; tokens only |
| Mobile | workspace blocks wrap at phone width |
| Microcopy | what / why / what to do; no ids; no blame |
| Legal and evidence safety | no unsourced rule in UI text (when the domain is regulated) |
| Privacy | logs, snapshots and screenshots hold no real personal or taxpayer data |
| Notification fatigue | throttle, fold, snooze; no modal nags |
| Sandbox safety | Preview mode cannot write or file |

## 5. Re-plan output

- Updated plans with each finding applied or rejected.
- Rebuilt mock-ups for anything flagged weak.
- `FIRST_RELEASE_SLICE.md`: the smallest set of tasks that gives a visible 10x: tasks, file
  owners, acceptance tests. Impactful areas first (Home, sidebar, one hub, health banner).

## 6. After the build (phase 10)

Run the same three lenses on the live bench with the after screenshots: product (before and
after pairs), feasibility (migrate clean, no console errors, tests pass on both versions),
a11y and copy (RTL and dark shots). Findings become the open-questions list in the handoff.

## 7. Prompt skeleton for a review unit

Use the same skeleton for each lens. Replace the lens block.

```text
You are the <lens> reviewer. Read only. Do not edit any file in the app or the bench.
Inputs: {{root}}/docs/00_FOUNDATION.md, {{root}}/plans/MASTER_PLAN.md,
{{root}}/plans/BUILD_WAVES.json, the contracts folder, the screenshots under
{{root}}/screens, the app repo, and the bench source at <bench>/apps/frappe.
Judge only these questions: <lens table rows>.
Output {{root}}/notes/review_<lens>.md, at most 900 words plus tables:
1. Findings table: severity | where (file:line or screenshot path) | issue | concrete fix.
2. Five things that take it from good to exceptional.
Be concrete: name every block, card, chart, icon, label and message you criticise.
```

## 8. Severity guide

| Severity | Meaning | Example |
|---|---|---|
| blocker | the design cannot work, or damages data or trust | a mechanism that does not exist on the target; a T2 query on page load; a report that overwrites a core record |
| high | works but a user will fail or be misled | a dead link; a banner with no fix action; a card with wrong sign |
| medium | quality gap | inconsistent label; weak empty state |
| low | polish | spacing, icon choice |

## 9. How the re-plan treats findings

| Outcome | Rule |
|---|---|
| Applied | name the file changed, in "Review notes" |
| Rejected | one-line reason; the reviewer may re-open it once |
| Deferred | moves to the open-questions list with an owner |
| Duplicate | point at the first finding |

No blocker or high finding stays open when the build starts.

## 10. Lessons from the case study

- The challenger corrected the status count (documents had been counted as built), moved
  master data to Onboarding, changed the category of a journal flow from "where the result is
  read" to "where the work is done", and replaced the primary user of a report.
- Reviews that read the repo found rows that the first pass missed (a stock report that
  coexists with ours, change tracking on code lists, a missing scheduler).
- A cheap deterministic diff (`coverage.py map`) would have caught the missing rows before the
  review. Run it first.
