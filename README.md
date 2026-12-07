# trust-charter-raj

Structured map of Trust work: bets → areas → workstreams → status, owner, dependencies, PRs, decisions.
Built for Claude agents and EMs to read in a few hundred tokens. Private to Raj while it is tested; built to be
shared with the team (CONTRIBUTING.md). What lives here vs cs-project-docs: SCOPE.md.

```
INDEX.yaml          generated: health per bet/area/workstream, dependencies, who is active where
bets/<id>.yaml      bets with KPIs and targets (schema: schemas/bet.schema.json; copy _template.yaml.example)
areas/<id>.yaml     one file per area (schema: schemas/area.schema.json)
people.yaml         GitHub logins allowed as owner/contributor
activity/<login>/   session lines per person and month (repo, branch, PRs opened/touched)
scripts/build_index.py   validate everything + regenerate INDEX.yaml
scripts/render_board.py  INDEX.yaml -> out/board.html (the Charter Board page)
scripts/sync.py          PR states from GitHub, pending decisions, Work Compass rows (charter-sync skill)
scripts/scan.py          hourly launchd scan of GitHub, cs-project-docs, activity -> out/queue.yaml
scripts/hook_start.py    SessionStart: this repo's workstreams + who else is active in it
scripts/hook_end.py      SessionEnd: appends an activity line
config/sources.yaml      what capture reads (Slack channels, Gemini notes, artifacts via MCP)
```

Project documents (PRDs, RFCs, decisions, research) stay in `cs-project-docs`; area files link to them.
Live view: Work Compass (each area and workstream carries its `work_compass_id`). Agent rules: `AGENTS.md`.
