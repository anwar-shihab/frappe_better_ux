# CONTEXT: acme_rent UX run

Single index for every agent. Read this first, then `AGENTS.md` (they win over everything below).

<!-- NOTICE blocks are prepended here by `swarmkit.py notice`. Newest first. Re-read this file at every milestone. -->

## Product

- App: `acme_rent`. Product: Rent roll and invoicing for small landlords.
- Goal: a product-like UX on Frappe 16; 15 degrades gracefully (note the fallback in every design).
- Reference app for the benchmark: none.
- Personas: Owner (owner), Operator (operator), Admin (admin).
- Prefix: `acme`.

## Paths (all under `<example>/fbux-work`)

| What | Path |
|---|---|
| Resolved config | `fbux.resolved.json` |
| Discovery facts | `discovery/discovery.<version>.json`, `discovery/capabilities.json` |
| Screenshot plan | `inventory/plan.json` |
| Real screenshots | `screens/real/<lane>/<version>/` |
| Proposed (mock) screenshots | `screens/proposed/<category>/` |
| Screenshot register | `status/screenshots.jsonl` (append-only; states `real`, `proposed`) |
| Screen map (source) | `map/screen_map.csv` |
| Screen map (rendered) | `map/SCREEN_MAP.md`, `map/GAPS.md` |
| Notes | `notes/<swarm>/<role>.md` |
| Binding foundation | `docs/00_FOUNDATION.md`, `contracts/foundation.json` |
| Contracts | `contracts/<swarm>.json` |
| Plans | `plans/<category>/PLAN.md`, `plans/MASTER_PLAN.md`, `plans/BUILD_WAVES.json` |
| Unit specs | `specs/<id>.md` |
| Done markers | `status/done/<id>.done` (one line: ISO time + `ok`) |

## Benches

| v15 | /srv/bench15 | a15.localhost | <http://a15.localhost:8001> | frappe | node |
| v16 | /srv/bench16 | a16.localhost | <http://a16.localhost:8000> | frappe | node |

Run bench commands as the bench user. Use `*.localhost` site names so the browser resolves them without a hosts entry. Dev web ports do not proxy `/socket.io`: realtime features need the socket port.

## Rules for every agent

1. Write only your own output files. Never overwrite another lane's files.
2. Do not edit app source (builders excepted). Do not commit or push.
3. Use fictional data only. Never real taxpayer, customer, bank or personal data.
4. Mark every capability fact V (verified in source or on the bench, with `file:line`) or H (hypothesis).
5. Register every screenshot in `status/screenshots.jsonl` with its state. A mock is never `real`.
6. Precedence: project rules > this skill > official Frappe skills (`ui-design`, `review-ui-states`, `frappe-app-dev`, `technical-writing`).
7. Each note ends with a `## Skills check` heading.
8. Dependencies are marker files. Wait for them as your spec says; then continue with what exists and say so.
9. Word caps are hard limits. Tables are encouraged.

## Status board

Updated by `swarmkit.py status`; do not edit by hand.
