# Master plan: {{app}}

Source: `plans/BUILD_WAVES.json` (script output) and all `contracts/*.json`. Written by the depmap role.

## Summary

- Tasks: {{task_count}}. Waves: {{wave_count}}.
- Critical path: {{critical_path}}

## Waves

| Wave | Tasks | What the user sees after this wave | Why this order |
|---|---|---|---|
| 0 | F-01.. | Foundation: tokens, nav, health and metrics engines | Everything else depends on it |

## Shared files and owners

| File or doctype | Touched by | Owner (first task) |
|---|---|---|

## Risk register

| Risk | Cause | Control | Owner |
|---|---|---|---|
| A core record is taken over | Same name as a core report or workspace | Prefix names; test that forbids core names | |
| Page load is slow | A T2 metric on load | Snapshot, nightly job | |
| {{fallback}} breaks | v16-only mechanism | Fallback file, tested on the {{fallback}} bench | |

## First-release slice candidates

Rank: impact first, effort second.

| Rank | Task ids | Visible change | Effort (days) |
|---|---|---|---|
