#!/usr/bin/env python3
"""SessionStart hook: print the trust-charter-raj workstreams for this session's repo (a few lines, no LLM)."""
import json
import pathlib
import subprocess
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def repo_name(cwd):
    # use the origin URL, so worktrees (e.g. lodestar-copilot-v2-clean) map to their real repo
    try:
        url = subprocess.run(["git", "-C", cwd, "remote", "get-url", "origin"], capture_output=True, text=True,
                             timeout=3).stdout.strip()
    except Exception:
        url = ""
    return url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1].rsplit(":", 1)[-1] or pathlib.Path(cwd).name


def main():
    try:
        cwd = json.load(sys.stdin).get("cwd") or "."
    except Exception:
        cwd = "."
    repo = repo_name(cwd).lower()
    idx = yaml.safe_load((ROOT / "INDEX.yaml").read_text())
    full = {p.stem: yaml.load(p.read_text(), Loader=yaml.BaseLoader) for p in (ROOT / "areas").glob("*.yaml")}
    hits = []
    for a in idx["areas"]:
        for w in full[a["id"]]["workstreams"]:
            if repo in [r.lower() for r in w.get("repos", [])]:
                s = next(x for x in a["workstreams"] if x["id"] == w["id"])
                open_dec = sum(1 for d in w.get("decisions", []) if d["status"] == "open")
                bits = [s["status"]]
                if s.get("blocker"):
                    bits.append("blocker: " + s["blocker"])
                elif s.get("waiting_on"):
                    bits.append("waiting on " + s["waiting_on"])
                if open_dec:
                    bits.append(f"{open_dec} open decision(s)")
                hits.append(f"- {a['name']} › {w['name']}: " + "; ".join(bits) + f"  [next: {w['next']}]")
    if hits:
        print(f"trust-charter-raj: workstreams using repo '{repo}' (full detail: {ROOT}/areas/<area>.yaml)")
        print("\n".join(hits[:5]))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a hook must never block a session
        print(f"trust-charter-raj start hook skipped: {e}", file=sys.stderr)
