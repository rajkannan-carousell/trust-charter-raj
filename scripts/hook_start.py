#!/usr/bin/env python3
"""SessionStart hook: print this repo's charter workstreams and who else is active on it (a few lines, no LLM)."""
import json
import pathlib
import sys


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    import yaml
    from charter import ROOT, activity, areas, me, repo_name  # noqa: E402
except ImportError as e:  # wrong python (no PyYAML): say so, never fail the session
    print(f"trust-charter start hook skipped: {e}; hook must run python3.12", file=sys.stderr)
    sys.exit(0)


def main():
    try:
        cwd = json.load(sys.stdin).get("cwd") or "."
    except Exception:
        cwd = "."
    repo, mine = repo_name(cwd).lower(), me()
    idx = {a["id"]: a for a in yaml.safe_load((ROOT / "INDEX.yaml").read_text())["areas"]}
    hits = []
    for aid, a in areas().items():
        for w in a["workstreams"]:
            if repo not in [r.lower() for r in w.get("repos", [])]:
                continue
            s = next(x for x in idx[aid]["workstreams"] if x["id"] == w["id"])
            owner = w.get("owner") or a["owner"]
            bits = [s["status"]] + ([f"owner {owner}"] if owner != mine else [])
            if s.get("blocker"):
                bits.append("blocker: " + s["blocker"])
            elif s.get("waiting_on"):
                bits.append("waiting on " + s["waiting_on"])
            if s.get("depends_on"):
                bits.append("depends on " + ", ".join(s["depends_on"]))
            open_dec = sum(1 for d in w.get("decisions", []) if d["status"] == "open")
            if open_dec:
                bits.append(f"{open_dec} open decision(s)")
            hits.append(f"- {a['name']} › {w['name']}: " + "; ".join(bits) + f"  [next: {w['next']}]")
    others = {}
    for e in activity(days=7):
        if e["who"] != mine and e.get("repo", "").lower() == repo:
            others[e["who"]] = e  # latest wins (files are in time order)
    import datetime as dt
    try:
        ls = yaml.safe_load((ROOT / "INDEX.yaml").read_text()).get("last_synced", "")
        hrs = (dt.datetime.now() - dt.datetime.fromisoformat(ls)).total_seconds() / 3600
        if hrs > 48:
            print(f"! trust-charter PR facts last synced {ls} ({int(hrs // 24)} days ago): auto-sync may be down.")
    except Exception:
        pass
    if hits:
        print(f"trust-charter: workstreams using repo '{repo}' (detail: {ROOT}/areas/<area>.yaml)")
        print("\n".join(hits[:5]))
    for who, e in others.items():
        prs = ", ".join(e.get("prs_opened", []) + e.get("prs_touched", []))
        print(f"! {who} also worked in {repo} on {e['at'][:10]} (branch {e.get('branch') or '?'}"
              + (f"; PRs {prs}" if prs else "") + "). Check before starting overlapping work.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a hook must never block a session
        print(f"trust-charter start hook skipped: {e}", file=sys.stderr)
