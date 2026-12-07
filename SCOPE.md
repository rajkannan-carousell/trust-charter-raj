# What lives where

The charter tracks **how bets are moving**. cs-project-docs holds **what a project is and why**.
Neither copies the other; they link.

| Question | Lives in | Example |
|---|---|---|
| Which bets are we making, with which KPI and target? | charter `bets/<id>.yaml` | Trusted web sessions, 45% web share |
| Is this area/workstream moving, blocked, waiting on whom? | charter `areas/<id>.yaml` | TPE CEL blocked on reviews since Nov 25 |
| What depends on what? | charter `depends_on` | PEC CEL depends on TPE compile-at-publish |
| Who owns it, who else is working on it now? | charter `owner`, `activity/<login>/` | Tung active in TrustPolicyEngine yesterday |
| Which PRs and Jira tickets belong to it, in what state? | charter `prs`, `jira` | TPE#280 waiting review |
| Which decisions are open, who decided, when? | charter `decisions` (one line each) | fpjs-v5: open, lean POC first |
| Why we decided it: options, trade-offs, evidence | cs-project-docs `<project>/decisions/dNN-*.md` (charter `record:` links it) | d07-fpjs-v5-upgrade.md |
| PRD, RFC, design, research, meeting notes, data | cs-project-docs `<project>/` | astra-mcp/research/... |
| Sprint tasks | Jira (charter holds the key only) | TRUST-6830 |

## Rules that keep the two repos conflict-free
- The charter never stores long-form text. Fields are short (enforced by the schema) and link out.
- cs-project-docs never stores status. If you are typing "blocked", "waiting" or "done" there, it belongs here.
- Capture writes into cs-project-docs only **new** files (`decisions/dNN-*.md`, `research/<date>-*.md`) on a
  branch + PR, never edits someone else's file, so parallel writers cannot conflict.
- Each person writes only their own `activity/<login>/` files; area files are edited through PRs reviewed by
  the area owner (see CONTRIBUTING.md).
- Nothing from DMs, personal projects, secrets or user data goes into either repo.
