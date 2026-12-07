#!/usr/bin/env python3
"""Refresh PR states from GitHub into areas/*.yaml, list what needs Raj's call, and emit Work Compass rows.

Usage: python3 scripts/sync.py [--dry-run]
Writes: areas/*.yaml (PR review/closed_on only), INDEX.yaml (via build_index), out/report.md, out/work_compass.json
Never changes workstream status, decisions or text: those are proposals in the report for Raj to approve.
"""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
TODAY = dt.date.today()
STALE_DAYS, AGING_DAYS, PRUNE_DAYS = 14, 14, 30
DRY = "--dry-run" in sys.argv


def load_areas():
    return {p: yaml.load(p.read_text(), Loader=yaml.BaseLoader) for p in sorted((ROOT / "areas").glob("*.yaml"))}


def days_since(s):
    try:
        return (TODAY - dt.date.fromisoformat(str(s)[:10])).days
    except ValueError:
        return None


def fetch_prs(refs):
    """refs: {"Repo#12", ...} -> {ref: {state, isDraft, reviewDecision, mergedAt, closedAt}} (carousell org)."""
    out, refs = {}, sorted(refs)
    for i in range(0, len(refs), 40):
        chunk = refs[i:i + 40]
        parts = []
        for j, ref in enumerate(chunk):
            repo, num = ref.split("#")
            parts.append(f'p{j}: repository(owner:"carousell", name:"{repo}")'
                         f'{{pullRequest(number:{int(num)}){{state isDraft reviewDecision mergedAt closedAt}}}}')
        res = subprocess.run(["gh", "api", "graphql", "-f", "query={" + " ".join(parts) + "}"],
                             capture_output=True, text=True)
        data = json.loads(res.stdout or "{}").get("data") or {}
        for j, ref in enumerate(chunk):
            pr = (data.get(f"p{j}") or {}).get("pullRequest")
            if pr:
                out[ref] = pr
            else:
                print(f"warn: could not read {ref}", file=sys.stderr)
    return out


def review_of(pr):
    if pr["state"] == "MERGED":
        return "merged"
    if pr["state"] == "CLOSED":
        return "closed"
    if pr["isDraft"]:
        return "draft"
    return {"APPROVED": "approved", "CHANGES_REQUESTED": "changes"}.get(pr["reviewDecision"], "waiting")


def rewrite_pr_lines(path, states):
    """Edit only the review/closed_on of PR flow-mapping lines, keeping the rest of the file as written."""
    changed, lines = [], path.read_text().splitlines()
    for i, line in enumerate(lines):
        m = re.search(r'ref: "([^"]+)"', line)
        if not m or m.group(1) not in states or "review:" not in line:
            continue
        ref, pr = m.group(1), states[m.group(1)]
        new = review_of(pr)
        old = re.search(r'review: "?(\w+)"?', line).group(1)
        line2 = re.sub(r'review: "?\w+"?', f"review: {new}", line)
        closed = (pr.get("mergedAt") or pr.get("closedAt") or "")[:10]
        if new in ("merged", "closed") and closed and "closed_on:" not in line2:
            line2 = line2.replace(", url:", f", closed_on: {closed}, url:")
        if line2 != line:
            lines[i] = line2
            if old != new:
                changed.append(f"{ref}: {old} → {new}")
            elif "closed_on" in line2 and "closed_on" not in line:
                changed.append(f"{ref}: closed on {closed}")
    if changed and not DRY:
        path.write_text("\n".join(lines) + "\n")
    return changed


WC_STATUS = {"blocked": "stuck", "pending-decision": "moving", "moving": "moving", "idle": "idle",
             "done": "done", "dropped": "done"}


def main():
    areas = load_areas()
    refs = {p["ref"] for a in areas.values() for w in a["workstreams"] for p in w.get("prs", [])}
    # optional: PR refs already on the Work Compass page (one "Repo#123" per line), so closed ones get marked there too
    extra_file = ROOT / "out/wc_prs.txt"
    extra = {r.strip() for r in extra_file.read_text().split()} - refs if extra_file.exists() else set()
    extra = {r for r in extra if re.fullmatch(r"[A-Za-z0-9_.-]+#[0-9]+", r)}
    states = fetch_prs(refs | extra)
    pr_changes = {p.name: c for p in areas if (c := rewrite_pr_lines(p, states))}
    if not DRY:
        subprocess.run([sys.executable, "-I", str(ROOT / "scripts/build_index.py")], check=True)
        areas = load_areas()

    proposals, pending, wc = [], [], {"streams": {}, "prs": {}, "decisions": {}}
    for path, a in areas.items():
        wc["streams"][a.get("work_compass_id") or a["id"]] = {
            "name": a["name"], "what": a["what"], "area": a["name"].split(" · ")[0],
            "status": WC_STATUS[a["status"]], "move": a.get("next_move", ""), "updated": a["updated"]}
        for w in a["workstreams"]:
            prs = w.get("prs", [])
            open_prs = [p for p in prs if p["review"] not in ("merged", "closed")]
            ws_id = w.get("work_compass_id") or w["id"]
            if prs and not open_prs and not w.get("blocked_by") and not w.get("depends_on") and w["status"] not in ("done", "dropped"):
                proposals.append(f"**{w['name']}**: all {len(prs)} PRs merged/closed → mark `done`?")
            if w["status"] == "blocked" and "review" in w.get("blocker", "").lower() and prs and \
                    all(p["review"] in ("approved", "merged", "closed") for p in open_prs or prs):
                proposals.append(f"**{w['name']}**: blocker says review, but no PR is waiting review now → unblock?")
            if (d := days_since(w["updated"])) is not None and d > STALE_DAYS and w["status"] not in ("done", "dropped"):
                proposals.append(f"**{w['name']}**: not updated for {d} days → still `{w['status']}`?")
            for p in prs:
                if (d := days_since(p.get("closed_on", ""))) is not None and d > PRUNE_DAYS:
                    proposals.append(f"{p['ref']} {p['review']} {d} days ago → drop from {path.name}?")
            for dec in w.get("decisions", []):
                if dec["status"] != "open":
                    continue
                age = days_since(dec["since"])
                if w["status"] in ("done", "dropped"):
                    proposals.append(f"Decision **{dec['q']}**: its workstream is {w['status']} → mark `expired`?")
                pending.append((age or 0, a["name"], w["name"], dec))
            wc["streams"][ws_id] = {
                "name": w["name"], "what": w["what"], "parent": a.get("work_compass_id") or a["id"],
                "status": WC_STATUS[w["status"]], "now": w.get("now", ""), "next": w["next"],
                "needs": w.get("blocker", "") or (w.get("waiting_on", "") if w["status"] == "pending-decision" else ""),
                "waitingOn": "me" if "Raj" in w.get("waiting_on", "") or w.get("blocked_by") == ["Raj"] else
                             ("others" if w.get("waiting_on") else ""),
                "waitingWho": w.get("waiting_on", ""), "since": w.get("since", ""),
                "blocker": w.get("blocker", ""), "updated": w["updated"],
                "threads": w.get("threads", []), "docs": w.get("docs", [])}
            for p in prs:
                repo, num = p["ref"].split("#")
                wc["prs"][f"{repo}-{num}"] = {
                    "repo": repo, "num": int(num), "title": p["title"], "url": p["url"], "stream": ws_id,
                    "review": p["review"], "testing": p.get("testing"), "blocker": p.get("blocker", ""),
                    "updated": p.get("closed_on") or w["updated"]}
            for dec in w.get("decisions", []):
                wc["decisions"][dec["id"]] = {
                    "q": dec["q"], "context": dec["why"], "options": dec.get("options", []), "lean": dec.get("lean", ""),
                    "status": {"open": "open", "decided": "decided", "expired": "decided"}[dec["status"]],
                    "outcome": dec.get("outcome", "Expired" if dec["status"] == "expired" else ""),
                    "stream": ws_id, "updated": dec["since"]}
                if dec.get("source"):
                    wc["decisions"][dec["id"]]["url"] = dec["source"]
                if dec["status"] == "open" and (age := days_since(dec["since"])) and age > AGING_DAYS:
                    proposals.append(f"Decision **{dec['q']}** open {age} days → decide, or mark `expired`?")

    untracked = []
    for ref in sorted(extra):
        if ref not in states:
            continue
        repo, num = ref.split("#")
        rv = review_of(states[ref])
        wc["prs"][f"{repo}-{num}"] = {"review": rv}  # partial update: page-only PR, state only
        if rv not in ("merged", "closed"):
            untracked.append(ref)

    lines = [f"# Charter sync {TODAY}" + (" (dry run)" if DRY else ""), "",
             f"Charter PRs checked: {len(refs & states.keys())}/{len(refs)}"]
    for f, c in pr_changes.items():
        lines += [f"- {f}: " + "; ".join(c)]
    if not pr_changes:
        lines += ["- No PR state changes."]
    lines += ["", "## Waiting on your decision (oldest first)", "",
              "| Area · workstream | Decision | Why it waits | Lean | Days |", "|---|---|---|---|---|"]
    for age, an, wn, dec in sorted(pending, key=lambda x: -x[0]):
        lines.append(f"| {an.split(' · ')[0]} · {wn} | {dec['q']} | {dec['why']} | {dec.get('lean', '')} | {age} |")
    if untracked:
        lines += ["", f"## Open PRs on the page but in no workstream ({len(untracked)}): assign, close or ignore", "",
                  ", ".join(untracked)]
    lines += ["", "## Proposals (need your OK; nothing applied)", ""] + [f"- {p}" for p in proposals or ["None."]]
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    (out / "report.md").write_text("\n".join(lines) + "\n")
    (out / "work_compass.json").write_text(json.dumps(wc, indent=1, ensure_ascii=False))
    print("\n".join(lines))
    closed_extra = sum(1 for r in extra if r in states and review_of(states[r]) in ("merged", "closed"))
    print(f"page-only PRs checked: {len([r for r in extra if r in states])}, now merged/closed: {closed_extra}")
    print(f"\nwork_compass.json: {len(wc['streams'])} streams, {len(wc['prs'])} prs, {len(wc['decisions'])} decisions")


if __name__ == "__main__":
    main()
