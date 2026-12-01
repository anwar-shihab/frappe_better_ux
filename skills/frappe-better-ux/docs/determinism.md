# Determinism contract

The skill separates what must be identical every run from what needs
judgement.

## What a script guarantees

- Same input gives the same bytes. JSON has sorted keys. Lists are sorted by a
  stable key. Content files have no timestamps. Logs may have them, and `--now`
  overrides the clock.
- One JSON summary line on stdout. Exit 0 ok, 1 gate failed, 2 usage or
  config error.
- `--dry-run` on every script that writes.
- Standard library only (plus PyYAML on the orchestrator side). Node scripts
  find Playwright through `NODE_PATH`.
- Scripts read the bench but never change a site. The one exception is the
  capture step, which creates draft documents with the throwaway prefix, logs
  them and deletes them afterwards.

## What is deterministic (D) and what is judged (LLM)

| Task | Who | Why |
|---|---|---|
| List doctypes, fields, reports, workspaces | script | complete, repeatable |
| Detect framework mechanisms | script (grep with file:line) | an agent's memory is not evidence |
| Propose a category (R01 to R14) | script | repeatable first pass |
| Refine a low-confidence category, write `purpose` and `why` | LLM | needs reading |
| Plan screenshot states | script | derived from metadata |
| Pick seed records and error-trigger values | LLM | the only judgement in capture |
| Detect blank, login or Traceback shots | script | thresholds, regex |
| Judge whether a shot shows the right state | LLM review lane | needs eyes |
| Render the map, recount | script | CSV is the source |
| Design, copy, mock-ups | LLM | creative, then reviewed |
| Merge build tasks into waves | script | topological sort |
| Write the rationale for waves | LLM | explains the result |
| Spec generation | script | byte-identical |

## Rules that keep the LLM honest

1. A judged row has a `why`.
2. A mechanism claim has file:line, or the mark "H".
3. Numbers are recomputed by script. An agent never types a count.
4. Estimates are labelled "Estimate" or OPINION until measured.
5. A reviewer uses a stronger model and cannot edit.
6. A disagreement goes to "open questions", not into a silent change.

## Self-test

Run twice and compare:

```bash
python3 scripts/swarmkit.py gen --dry-run > /tmp/a.txt
python3 scripts/swarmkit.py gen --dry-run > /tmp/b.txt
cmp /tmp/a.txt /tmp/b.txt && echo identical
```

If the two differ, a script is not deterministic. File a bug.
