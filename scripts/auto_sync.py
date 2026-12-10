#!/usr/bin/env python3
"""Hourly facts-only sync: refresh PR states from GitHub, then commit and push ONLY those facts.

Touches: PR review/closed_on in areas/*.yaml, INDEX.yaml (incl. last_synced), this person's activity/<me>/.
Never touches status, blockers, decisions or text; those stay with the morning brief and your approval.
Commits when facts changed, or once a day as a heartbeat so readers can tell the repo is alive.
"""
import datetime as dt
import pathlib
import subprocess
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from charter import ROOT, me  # noqa: E402

ALLOWED = ("areas/", "INDEX.yaml", f"activity/{me()}/")


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {(r.stderr or r.stdout).strip()[:200]}")
    return r.stdout


def changed():
    return [l[3:].strip('"') for l in run("git", "status", "--porcelain").splitlines()]


def main():
    if run("git", "branch", "--show-current").strip() != "main":
        return print("skip: not on main")
    stray = [p for p in changed() if not p.startswith(ALLOWED)]
    if stray:  # someone is mid-edit; never mix their work into an automatic commit
        return print(f"skip: uncommitted changes outside facts: {stray[:3]}")
    run("git", "pull", "--rebase", "--autostash", "-q")
    run(sys.executable, "-I", "scripts/sync.py")           # PR facts only (writes review/closed_on)
    prev = yaml.safe_load((ROOT / "INDEX.yaml").read_text()).get("last_synced", "")
    stale = not prev or (dt.datetime.now() - dt.datetime.fromisoformat(prev)) > dt.timedelta(hours=24)
    dirty = [p for p in changed() if p.startswith(ALLOWED)]
    if not dirty and not stale:
        return print("no fact changes")
    run(sys.executable, "-I", "scripts/build_index.py", "--stamp")
    bad = [p for p in changed() if not p.startswith(ALLOWED)]
    if bad:
        raise RuntimeError(f"unexpected files changed: {bad[:3]}")
    run("git", "add", "areas", "INDEX.yaml", f"activity/{me()}")
    n = len([p for p in dirty if p.startswith("areas/")])
    run("git", "commit", "-q", "-m", f"sync: PR states ({n} area file(s) changed)" if n else "sync: heartbeat")
    run("git", "push", "-q", "origin", "HEAD")
    print(f"pushed: {n} area file(s)" if n else "pushed: heartbeat")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # launchd job: log, never crash loop
        print(f"auto_sync error: {e}")
        sys.exit(0)
