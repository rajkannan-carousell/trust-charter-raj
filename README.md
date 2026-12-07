# trust-charter-raj

Raj's structured map of Trust work: areas → workstreams → status, blocker, PRs. Built for Claude agents to
read in a few hundred tokens instead of long docs.

```
INDEX.yaml          generated summary: start here
areas/<id>.yaml     one file per area (schema: schemas/area.schema.json)
ledger/             session log lines (session id, repo, PRs)
evidence/           measured outcomes per bet
scripts/build_index.py   validate areas + regenerate INDEX.yaml
scripts/sync.py          PR states from GitHub, pending decisions, Work Compass rows (charter-sync skill)
scripts/scan.py          hourly launchd scan of GitHub, cs-project-docs, ledger -> out/queue.yaml
scripts/hook_start.py    SessionStart: prints this repo's workstreams
scripts/hook_end.py      SessionEnd: appends a ledger line (session, repo, PRs opened)
config/sources.yaml      what capture reads (Slack channels, Gemini notes, artifacts via MCP)
```

Project documents (PRDs, RFCs, decisions, research) stay in `cs-project-docs`; area files link to them.
Live view: Work Compass (each area and workstream carries its `work_compass_id`). Agent rules: `AGENTS.md`.
