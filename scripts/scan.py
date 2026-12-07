#!/usr/bin/env python3
"""Hourly scan of local sources (no LLM): GitHub PRs, cs-project-docs Trust commits, session activity (all people).

Appends new items to out/queue.yaml for /capture at the morning brief; dedupes by key via out/scan_state.json.
Slack, Gemini notes and artifacts need MCP connectors, so the brief reads those in-session (config/sources.yaml).
"""
import datetime as dt
import json
import os
import pathlib
import subprocess

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
STATE = OUT / "scan_state.json"
QUEUE = OUT / "queue.yaml"
CFG = yaml.safe_load((ROOT / "config/sources.yaml").read_text())["local"]
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")  # launchd has a bare PATH


def run(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr.strip()[:200]}")
    return r.stdout


def charter_refs():
    refs = set()
    for p in (ROOT / "areas").glob("*.yaml"):
        a = yaml.load(p.read_text(), Loader=yaml.BaseLoader)
        refs |= {pr["ref"] for w in a["workstreams"] for pr in w.get("prs", [])}
    return refs


def scan_github(since, known):
    rows = json.loads(run("gh", "search", "prs", "--author", CFG["github_prs"]["author"], "--owner",
                          CFG["github_prs"]["org"], "--updated", f">={since[:10]}", "--limit", "100",
                          "--json", "repository,number,title,state,url,updatedAt,isDraft"))
    items = []
    for r in rows:
        ref = f"{r['repository']['name']}#{r['number']}"
        items.append({"key": f"pr:{ref}:{r['state']}:{r['updatedAt'][:10]}", "source": "github", "ref": ref,
                      "title": r["title"], "state": r["state"].lower(), "url": r["url"],
                      "in_charter": ref in known, "seen": r["updatedAt"]})
    return items


def scan_docs(since):
    path = pathlib.Path(os.path.expanduser(CFG["cs_project_docs"]["path"]))
    log = run("git", "-C", str(path), "log", "--all", f"--since={since}", "--name-only",
              "--pretty=format:@@%h|%ad|%s", "--date=short", "--", CFG["cs_project_docs"]["scope"])
    items, cur = [], None
    for line in log.splitlines():
        if line.startswith("@@"):
            sha, date, subj = line[2:].split("|", 2)
            cur = {"key": f"doc:{sha}", "source": "cs-project-docs", "commit": sha, "date": date, "subject": subj,
                   "projects": []}
            items.append(cur)
        elif line.strip() and cur:
            parts = line.split("/")
            proj = "/".join(parts[1:3]) if len(parts) > 2 else line
            if proj not in cur["projects"]:
                cur["projects"].append(proj)
    return items


def scan_ledger(since):
    items = []
    for p in sorted((ROOT / "activity").glob("*/*.yaml")):
        for e in yaml.safe_load(p.read_text()) or []:
            if e.get("at", "") >= since[:16]:
                items.append({"key": f"session:{e['session']}", "source": "session", "who": p.parent.name, **e})
    return items


def main():
    OUT.mkdir(exist_ok=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    since = state.get("last_run") or (dt.datetime.now() - dt.timedelta(days=3)).isoformat(timespec="minutes")
    seen = set(state.get("keys", []))
    found, errors = [], []
    for name, fn in (("github", lambda: scan_github(since, charter_refs())), ("docs", lambda: scan_docs(since)),
                     ("ledger", lambda: scan_ledger(since))):
        try:
            found += fn()
        except Exception as e:  # one broken source must not stop the others
            errors.append(f"{name}: {e}")
    new = [i for i in found if i["key"] not in seen]
    if new:
        with QUEUE.open("a") as f:
            yaml.safe_dump(new, f, sort_keys=False, allow_unicode=True, width=120)
    now = dt.datetime.now().isoformat(timespec="minutes")
    STATE.write_text(json.dumps({"last_run": now, "keys": sorted(seen | {i["key"] for i in new})[-5000:],
                                 "last_errors": errors}, indent=1))
    print(f"{now} scan: {len(new)} new item(s) queued" + (f"; errors: {errors}" if errors else ""))


if __name__ == "__main__":
    main()
