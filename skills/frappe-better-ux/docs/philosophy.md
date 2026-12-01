# Philosophy: why this method works

This page explains the thinking. The other pages say what to do.

## The starting point

Most Frappe apps begin as a set of doctypes, reports and custom fields. The
desk shows them as a workspace with a header and a few shortcuts. Nothing on
that page answers "what should I do now?". The app works, but it does not feel
like a product.

The goal is not decoration. The goal is that a user opens the app and sees
what needs attention, what to do next, and whether they are ready. We call
that "product-like". Everything in this skill serves that one goal.

## Seven principles

1. **Facts from scripts, judgement from the LLM.** A script can list every
   doctype, field, report and workspace. It gives the same answer every time.
   The LLM is slow, costly and inconsistent at listing, but good at judging
   ("is this screen used daily or yearly?"). Give each job to the right tool.
   Where the LLM judges, a rubric constrains it and a `why` column records
   the reason.

2. **See the real thing first.** Design starts from real screenshots and a
   field-level inventory of the running app. Mock-ups made without them
   promise things the app does not have.

3. **Verify the framework, do not remember it.** Frappe changes between major
   versions. One doctype may be live in one version and an "inert archive" in
   the next. Before any design, the skill greps the bench source and records
   file:line evidence. A design that needs a mechanism that does not exist is
   the most expensive kind of error.

4. **Four roles, never mixed.** Many cheap workers enumerate in parallel with a
   strict schema. One synthesiser decides. One stronger, read-only reviewer
   challenges. One fixer edits. A reviewer who also edits will defend the
   draft. A worker who also decides will disagree with its neighbour.

5. **Category is where the work is done.** Group screens by how people use
   them (set up once, do daily, close a cycle, look, tune, repair), not by
   which module owns the code. Navigation then matches the user's day.

6. **Markers, not phases.** Parallel agents wait for files, not for a whole
   phase. A unit starts the moment its inputs exist. Waiting costs no tokens.
   This removed the biggest bottleneck in the original run (see
   `docs/orchestration.md`).

7. **Say what is real and what is proposed.** Real screenshots and mock-ups
   live in separate folders and carry a `state` in the register. A gallery
   labels proposed designs. A reviewer rejects any unregistered image.

## What "10x better" means here

It is not a number. It is a checklist a reviewer can test:

| Test | Pass when |
|---|---|
| First minute | A new user sees a next step, not a list of doctypes. |
| Daily glance | The Home page shows what needs action, with counts that link to a filtered list. |
| Trust | Zero is shown as "All clear". Unknown is shown as "No data yet". Nothing says "0" and means "not computed". |
| Navigation | At most 7 top sections. Order follows the work cycle. No dead links. |
| Guidance | Setup steps tick themselves from real data. Problems are explained with one fix button. |
| Calm | No startup modals. Notifications are throttled and can be snoozed. |
| Honest data | Estimates say "Estimate". Cost-heavy numbers come from snapshots, never from a live page query. |
| Reach | Works in dark theme and right-to-left. Does not rely on colour alone. |
| Safety | The design never renames core doctypes and never blocks a document the framework would allow. |

## What the method deliberately does not do

- It does not decide your product. It reads your app and your `product` line.
- It does not copy another app. A benchmark app is read for lessons, not for
  layout.
- It does not build before the design is reviewed. Phases 9 to 11 need a go.
- It does not trust any single agent's claim about what Frappe can do.

## Where the method came from

It was extracted from a real run on a regional compliance app for ERPNext. The
app began with one workspace, six shortcuts and no cards. The run produced a
screen map, a foundation document, six category plans, mock-ups, three Opus-level
reviews and a build plan. The sanitised story is in
`examples/uae-case-study.md`. Everything specific to that app (tax rules,
names, ids) was removed. What stayed is the process.
