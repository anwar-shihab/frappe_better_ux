# First release slice: {{app}}

Written by the replan role after the reviews. This is what ships first.

## Goal

One sentence a user would repeat.

## Tasks

| Task id | Title | File owner | Acceptance test (command or screenshot) |
|---|---|---|---|

## Left out on purpose

| Item | Why | When |
|---|---|---|

## Acceptance checklist

- [ ] `bench --site <site> migrate` is clean on {{target}} and {{fallback}}.
- [ ] App tests pass on both benches.
- [ ] `verify_pages.js` reports zero console errors and zero Tracebacks.
- [ ] Before and after screenshots exist for every changed surface (light and dark, plus RTL on {{target}}).
- [ ] No core doctype, report or workspace was renamed or replaced.
- [ ] No real data in any fixture or screenshot.

## Review notes

Findings from the three reviews that were rejected, with reasons.
