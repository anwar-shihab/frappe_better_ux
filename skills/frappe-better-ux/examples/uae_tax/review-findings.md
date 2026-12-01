# Review findings and fix patterns

Two kinds of review happened: an Opus review of the triage map, and a code review of the app itself
that produced the pitfalls list. Ids and product names are removed.

## 1. Opus review of the screen map

| Finding | Severity | Fix | Became a rule |
|---|---|---|---|
| Runbook steps counted as built screens (43 built, true 36) | high | Added status `doc-only`; four more rows set to it | Status enum is checked by the reviewer |
| Master-data fields filed under Configuration | medium | Moved to Onboarding | Category is where the work happens |
| Some rows fitted two categories | medium | One primary, the other in `also_used_in` | One primary category per row |
| The synthesiser did not re-read some files; a built surface was missing | medium | Reviewer grepped the repo | A script checks that every built surface is mapped |
| Markdown totals and CSV disagreed (96 against 93) | medium | CSV is the source; Markdown is rendered | Counts are recomputed, never typed |
| "Assign roles" and a list-view row overlapped | low | Merged under Configuration, also Onboarding | |

Result: no correction was rejected; two were adapted.

## 2. Findings of the app code review (generic form)

| Pitfall | Fix | Status |
|---|---|---|
| A new report had the same name as a stock report; report names are primary keys, so our JSON replaced the stock record | Rename ours; a patch restores the stock record; a test forbids the stock name | verified |
| A report with a stock `ref_doctype` blocked custom roles | Use the app's own doctype as `ref_doctype`; test with a role-only user | verified |
| Reports and API methods ignored permissions | One access check called by every entry point; test as Guest | verified |
| A message on every validate was noisy during import and patches | Use an alert; stay silent during import, patch and migrate | verified |
| A separate "ensure workspace" function was redundant | Rely on module sync during `bench migrate` | verified |
| Uninstall left custom fields, property setters and the workspace | Clean up in `before_uninstall`; keep roles | code verified, run not verified |
| A sidebar title equal to a doctype slug was refused | Use a distinct title | verified |
| Computed default sidebar looked generic | Ship `Sidebar` plus `Dock` | verified |
| A `depends_on` that calls a missing helper breaks the form | Use `eval:` expressions over `doc.*` only; sweep pages for "Invalid depends" | partly verified |
| Custom field updates merge, so removed keys linger | A patch that resets the field; a test that properties equal the spec | reported, not reproduced |
| Hiding fields site-wide conflicted with per-company flags | Use `depends_on` on boot flags; test with two companies | not verified |
| Another regional app overlapped the same core names | Prefix every own name; never register the same path | verified |

## 3. Environment and orchestration findings

| Finding | Fix |
|---|---|
| Dev web ports do not proxy `/socket.io`; realtime failed | The browser must reach the socket port directly; probe it with `curl` |
| `*.localhost` site names resolve in Chromium without hosts entries | Use them for bench sites |
| Bench commands must run as the bench user, with the node version of that bench | Wrap commands in `su <user> -c` |
| CI failed because checks needed files not in the repo | A repo-only check mode; pin and bump actions; gate code scanners on a public repo |
| One working tree for two branches | One git worktree per supported version |

## 4. Reviewer lenses planned for the design stage

| Lens | Asks |
|---|---|
| Product and UX | Does each hub answer one question? Is the first minute clear? What is the first value? |
| Framework feasibility | Is every mechanism real in the target version? Is the v15 fallback honest? Are build tasks sized? |
| Accessibility, direction, copy, risk | Contrast, keyboard, right-to-left, text length, wrong-number risk, destructive actions |

Every blocker or high finding is closed, or rejected with a written reason, before any build starts.
