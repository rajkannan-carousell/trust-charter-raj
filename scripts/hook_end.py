#!/usr/bin/env python3
"""SessionEnd hook: append one line (repo, branch, PRs opened/touched) to activity/<me>/YYYY-MM.yaml. No LLM.

One file per person and month, so teammates never edit the same file.
"""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    from charter import ROOT, me, repo_name  # noqa: E402
except ImportError as e:  # wrong python (no PyYAML): never fail the session
    print(f"trust-charter end hook skipped: {e}", file=sys.stderr)
    sys.exit(0)

PR_URL = re.compile(r"https://github\.com/[\w.-]+/([\w.-]+)/pull/(\d+)")
PR_ARG = re.compile(r"gh pr (?:review|diff|view|checkout)\s+(\d+|https://\S+)(?:.*?(?:-R|--repo)\s+[\w.-]+/([\w.-]+))?")


def git(cwd, *args):
    try:
        return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def scan_transcript(transcript, repo):
    """PRs this session opened (`gh pr create` output) and touched (`gh pr review|diff|view|checkout`: reviews and status checks)."""
    create_ids, opened, reviewed = set(), [], []
    try:
        lines = pathlib.Path(transcript).read_text(errors="ignore").splitlines()
    except Exception:
        return [], []
    for line in lines:
        try:
            msg = json.loads(line).get("message") or {}
        except ValueError:
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for c in content:
            if c.get("type") == "tool_use":
                cmd = json.dumps(c.get("input", {}))
                if "gh pr create" in cmd:
                    create_ids.add(c.get("id"))
                for arg, rrepo in PR_ARG.findall(cmd):
                    m = PR_URL.search(arg)
                    ref = f"{m[1]}#{m[2]}" if m else f"{rrepo or repo}#{arg}"
                    if ref not in reviewed:
                        reviewed.append(ref)
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in create_ids:
                for r, num in PR_URL.findall(json.dumps(c.get("content", ""))):
                    if f"{r}#{num}" not in opened:
                        opened.append(f"{r}#{num}")
    return opened, [r for r in reviewed if r not in opened]


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd") or "."
    if "kubera" in cwd.lower():  # personal projects stay out of the charter
        return
    repo = repo_name(cwd)
    opened, reviewed = scan_transcript(data.get("transcript_path", ""), repo)
    entry = {
        "at": dt.datetime.now().isoformat(timespec="minutes"),
        "session": data.get("session_id", ""),
        "repo": repo,
        "branch": git(cwd, "branch", "--show-current"),
        "prs_opened": opened,
        "prs_touched": reviewed,
        "reason": data.get("reason", ""),
    }
    folder = ROOT / "activity" / me()
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{dt.date.today():%Y-%m}.yaml").open("a") as f:
        f.write("- " + json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a hook must never block a session
        print(f"trust-charter end hook skipped: {e}", file=sys.stderr)
