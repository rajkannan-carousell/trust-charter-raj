# Agent rules for trust-charter-raj

Private, structured memory of Raj's Trust work. Read it instead of guessing status from prose.

## Read order (cheapest first)
1. `INDEX.yaml` (generated): every area and workstream with status, blocker, who it waits on.
2. `areas/<id>.yaml`: full detail for one area (what it is, PRs, Slack threads, docs).
3. Project docs (PRDs, decisions, research): `cs-project-docs/<path in cs_project_docs>`.

## Status words (only these)
| status | meaning |
|---|---|
| moving | work is progressing |
| blocked | cannot progress; `blocker` and `since` are required |
| pending-decision | waits on a call; `waiting_on` names who |
| idle | not started or parked |
| done / dropped | finished / stopped on purpose |

## Write rules
- Change only what you verified (PR state from GitHub, decisions from a linked thread or note). Never invent names.
- `name` says what it is in plain words; `what` explains it in one or two lines.
- Keep fields short (schema limits). Current truth only; history goes to `ledger/`.
- Propose edits to Raj before writing. After editing run `python3 scripts/build_index.py`; commit only if it passes.
- Personal repo: no secrets, tokens or user personal data.
