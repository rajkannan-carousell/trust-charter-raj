# Using the charter (for any Trust engineer)

Today this repo is private to Raj while he tests it. The steps below are how a teammate joins once it is shared.

## Join (10 minutes, once)
1. Clone it next to cs-project-docs. Add yourself to `people.yaml` (GitHub login, name, team) in your first PR.
2. `printf 'me: <your-github-login>\n' > config/local.yaml` (gitignored).
3. Add the hooks to your Claude Code `settings.json` (SessionStart → `scripts/hook_start.py`,
   SessionEnd → `scripts/hook_end.py`, both `python3 -I <path>`). Optional: the hourly scan launchd job (README).
4. Install the `capture` and `charter-sync` skills, and point `config/sources.yaml` at your own channels.

## Day to day
- **Starting work**: your session start prints the workstreams for that repo and anyone else active in it in the
  last 7 days. If someone is, talk to them before overlapping.
- **Ending a session**: the hook appends one line to `activity/<you>/<month>.yaml` (repo, branch, PRs opened,
  PRs touched). Commit it with your next charter PR, or let charter-sync commit it.
- **Morning**: "morning brief" runs capture → charter-sync. You approve every proposed edit.
- **Own an area**: set `owner` to your login. Workstreams inherit it unless they set their own.

## Changing area files
- One PR per batch, title `charter: <area> <what changed>`. The area owner reviews; facts need a link.
- `python3 -I scripts/build_index.py` must pass (schema, owners in people.yaml, bets exist, dependencies exist).
- Never edit `INDEX.yaml` by hand; never edit another person's `activity/` files.

## For EMs
`INDEX.yaml` and the Charter Board show each bet and area as on-track / at-risk / off-track with the reason
(blocked days, decision age, stale updates, blocked dependencies) and who is active where. Signals are
computed, not self-reported, so they are comparable across people.
