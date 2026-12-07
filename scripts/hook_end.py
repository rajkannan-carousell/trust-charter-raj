#!/usr/bin/env python3
"""SessionEnd hook: append one ledger line (session, repo, branch, PRs opened) to ledger/YYYY-MM.yaml. No LLM."""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PR_URL = re.compile(r"https://github\.com/[\w.-]+/([\w.-]+)/pull/(\d+)")


def git(cwd, *args):
    try:
        return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def prs_opened(transcript):
    """PR URLs printed by tool calls whose command ran `gh pr create`."""
    create_ids, found = set(), []
    try:
        lines = pathlib.Path(transcript).read_text(errors="ignore").splitlines()
    except Exception:
        return []
    for line in lines:
        try:
            msg = json.loads(line).get("message") or {}
        except ValueError:
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for c in content:
            if c.get("type") == "tool_use" and "gh pr create" in json.dumps(c.get("input", {})):
                create_ids.add(c.get("id"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in create_ids:
                for repo, num in PR_URL.findall(json.dumps(c.get("content", ""))):
                    ref = f"{repo}#{num}"
                    if ref not in found:
                        found.append(ref)
    return found


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd") or "."
    if "kubera" in cwd.lower():  # personal projects stay out of the charter
        return
    url = git(cwd, "remote", "get-url", "origin")
    repo = url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1].rsplit(":", 1)[-1] or pathlib.Path(cwd).name
    entry = {
        "at": dt.datetime.now().isoformat(timespec="minutes"),
        "session": data.get("session_id", ""),
        "repo": repo,
        "cwd": cwd,
        "branch": git(cwd, "branch", "--show-current"),
        "prs_opened": prs_opened(data.get("transcript_path", "")),
        "reason": data.get("reason", ""),
    }
    ledger = ROOT / "ledger" / f"{dt.date.today():%Y-%m}.yaml"
    with ledger.open("a") as f:
        f.write("- " + json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a hook must never block a session
        print(f"trust-charter-raj end hook skipped: {e}", file=sys.stderr)
