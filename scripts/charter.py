"""Shared helpers for charter scripts (no LLM, stdlib + PyYAML)."""
import datetime as dt
import pathlib
import subprocess

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def me():
    """GitHub login of whoever runs this clone, from the gitignored config/local.yaml."""
    p = ROOT / "config/local.yaml"
    return (yaml.safe_load(p.read_text()) or {}).get("me", "unknown") if p.exists() else "unknown"


def repo_name(cwd):
    # origin URL, so worktrees (e.g. lodestar-copilot-v2-clean) map to their real repo
    try:
        url = subprocess.run(["git", "-C", cwd, "remote", "get-url", "origin"], capture_output=True, text=True,
                             timeout=3).stdout.strip()
    except Exception:
        url = ""
    return url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1].rsplit(":", 1)[-1] or pathlib.Path(cwd).name


def areas():
    # BaseLoader keeps dates as strings
    return {p.stem: yaml.load(p.read_text(), Loader=yaml.BaseLoader) for p in sorted((ROOT / "areas").glob("*.yaml"))}


def activity(days=14):
    """Session lines from every person's activity/<login>/YYYY-MM.yaml within the last `days` days."""
    since = (dt.datetime.now() - dt.timedelta(days=days)).isoformat(timespec="minutes")
    out = []
    for p in sorted((ROOT / "activity").glob("*/*.yaml")):
        for e in yaml.safe_load(p.read_text()) or []:
            if e.get("at", "") >= since:
                out.append({"who": p.parent.name, **e})
    return out
