# Screen map: {{app}}

This file is generated from `screen_map.csv` by `render_map.py`. Do not edit the tables by hand: edit the CSV and render again. Counts are recomputed by the script.

Rows: {{total_rows}}. Categories: {{category_count}}.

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

{{when_you_need}}

## Categories

Primary category = where the user does the work. `also_used_in` names a second place.

{{category_sections}}

## Counts

{{counts_table}}

## Review notes

Corrections from the review that were rejected or adapted, with a one-line reason.

{{review_notes}}
