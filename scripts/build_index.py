#!/usr/bin/env python3
"""Validate bets/, areas/ and people.yaml, then regenerate INDEX.yaml (never edit INDEX by hand).

INDEX adds what no single file shows: a health signal per workstream, area and bet, the dependency
graph, and who has been active in which repo (from activity/).
"""
import datetime as dt
import json
import pathlib
import re
import sys

import jsonschema
import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from charter import ROOT, activity  # noqa: E402

STALE_DAYS, LONG_BLOCK_DAYS, DECISION_DAYS = 14, 14, 7
TODAY = dt.date.today()
ORDER = {"blocked": 0, "pending-decision": 1, "moving": 2, "idle": 3, "done": 4, "dropped": 5}


def load(folder, schema_file, pattern="*.yaml"):
    v = jsonschema.Draft202012Validator(json.loads((ROOT / "schemas" / schema_file).read_text()))
    out, errs = {}, []
    for path in sorted((ROOT / folder).glob(pattern)):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            # an unquoted " #" silently truncates the value as a YAML comment
            if re.match(r'^\s*(- )?[a-z_]+: [^"{>|\s].* #', line):
                errs.append(f"{folder}/{path.name}:{n}: quote this value, ' #' starts a YAML comment")
        data = yaml.load(path.read_text(), Loader=yaml.BaseLoader)  # dates stay strings, matching the schema
        errs += [f"{folder}/{path.name}: {'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in v.iter_errors(data)]
        if data.get("id") != path.stem:
            errs.append(f"{folder}/{path.name}: id '{data.get('id')}' must equal the file name")
        out[path.stem] = data
    return out, errs


def days_since(d):
    try:
        return (TODAY - dt.date.fromisoformat(d[:10])).days
    except (TypeError, ValueError):
        return None


def ws_health(w):
    """green = moving; amber = waits on someone or stale; red = blocked too long; grey = idle; done."""
    st, age = w["status"], days_since(w["updated"])
    if st in ("done", "dropped"):
        return "done"
    if st == "blocked":
        return "red" if (days_since(w.get("since")) or 0) > LONG_BLOCK_DAYS else "amber"
    late_decision = any((days_since(d["since"]) or 0) > DECISION_DAYS
                        for d in w.get("decisions", []) if d["status"] == "open")
    if st == "pending-decision" or (age or 0) > STALE_DAYS or late_decision:
        return "amber"
    return "grey" if st == "idle" else "green"


def rollup(wss):
    live = [w for w in wss if w["health"] != "done"]
    signal = "done" if not live else "off-track" if any(w["health"] == "red" for w in live) else \
        "at-risk" if any(w["health"] == "amber" for w in live) else "on-track"
    decs = [d for w in wss for d in w.get("_open", [])]
    blocks = [days_since(w.get("since")) for w in wss if w["status"] == "blocked"]
    return {k: v for k, v in {
        "signal": signal,
        "moving": sum(w["status"] == "moving" for w in wss),
        "blocked": sum(w["status"] == "blocked" for w in wss),
        "stale": sum((days_since(w["updated"]) or 0) > STALE_DAYS and w["health"] != "done" for w in wss),
        "open_decisions": len(decs),
        "oldest_decision_days": max((days_since(d["since"]) or 0 for d in decs), default=0),
        "longest_block_days": max((b or 0 for b in blocks), default=0),
    }.items() if v not in (0, "")}


def main():
    people = {p["login"] for p in yaml.safe_load((ROOT / "people.yaml").read_text())}
    bets, e1 = load("bets", "bet.schema.json")
    areas, e2 = load("areas", "area.schema.json")
    errors = e1 + e2
    ws_ids = {f"{a}/{w['id']}" for a, d in areas.items() for w in d["workstreams"]}
    for b in bets.values():
        if b["owner"] not in people:
            errors.append(f"bets/{b['id']}: owner '{b['owner']}' is not in people.yaml")
    for aid, a in areas.items():
        for who in [a["owner"], *a.get("contributors", [])] + [w["owner"] for w in a["workstreams"] if "owner" in w]:
            if who not in people:
                errors.append(f"areas/{aid}: '{who}' is not in people.yaml")
        if a.get("bet") and a["bet"] not in bets:
            errors.append(f"areas/{aid}: bet '{a['bet']}' has no bets/{a['bet']}.yaml")
        for w in a["workstreams"]:
            for dep in w.get("depends_on", []):
                if dep not in ws_ids:
                    errors.append(f"areas/{aid}/{w['id']}: depends_on '{dep}' is not a workstream")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)

    dependents = {}
    for aid, a in areas.items():
        for w in a["workstreams"]:
            for dep in w.get("depends_on", []):
                dependents.setdefault(dep, []).append(f"{aid}/{w['id']}")

    health = {f"{aid}/{w['id']}": ws_health(w) for aid, a in areas.items() for w in a["workstreams"]}
    for key in health:  # waiting on a blocked or late dependency puts you at risk too
        aid, wid = key.split("/")
        w = next(x for x in areas[aid]["workstreams"] if x["id"] == wid)
        if health[key] in ("green", "grey") and any(health[d] in ("red", "amber") for d in w.get("depends_on", [])):
            health[key] = "amber"

    area_rows = []
    for aid, a in areas.items():
        wss = [dict(w, health=health[f"{aid}/{w['id']}"],
                    _open=[d for d in w.get("decisions", []) if d["status"] == "open"]) for w in a["workstreams"]]
        rows = [{k: v for k, v in {
            "id": w["id"],
            "name": w["name"],
            "owner": w.get("owner") or a["owner"],
            "status": w["status"],
            "health": w["health"],
            "blocker": w.get("blocker", ""),
            "waiting_on": w.get("waiting_on", ""),
            "depends_on": w.get("depends_on", []),
            "blocks": dependents.get(f"{aid}/{w['id']}", []),
            "open_decisions": len(w["_open"]),
            "open_prs": sum(1 for p in w.get("prs", []) if p["review"] not in ("merged", "closed")),
            "updated": w["updated"],
        }.items() if v not in ("", 0, [])} for w in sorted(wss, key=lambda w: (ORDER[w["status"]], w["id"]))]
        area_rows.append({"id": aid, "name": a["name"], "owner": a["owner"], "bet": a.get("bet", ""),
                          "status": a["status"], "health": rollup(wss), "next_move": a.get("next_move", ""),
                          "workstreams": rows, "_wss": wss})

    sig = {"off-track": 0, "at-risk": 1, "on-track": 2, "done": 3}
    bet_rows = []
    for bid, b in sorted(bets.items()):
        mine = [r for r in area_rows if r["bet"] == bid]
        bet_rows.append({"id": bid, "name": b["name"], "owner": b["owner"], "horizon": b["horizon"],
                         "status": b["status"], "kpis": b.get("kpis", []),
                         "health": rollup([w for r in mine for w in r["_wss"]]), "areas": [r["id"] for r in mine]})
    unbet = [r["id"] for r in area_rows if not r["bet"]]

    active = {}
    for e in activity(days=14):
        a = active.setdefault(e["repo"], {})
        a[e["who"]] = max(a.get(e["who"], ""), e["at"][:10])

    prev = yaml.safe_load((ROOT / "INDEX.yaml").read_text()) if (ROOT / "INDEX.yaml").exists() else {}
    synced = dt.datetime.now().isoformat(timespec="minutes") if "--stamp" in sys.argv else (prev or {}).get("last_synced", "")
    index = {
        "generated_by": "scripts/build_index.py; do not edit by hand",
        "generated_on": TODAY.isoformat(),
        "last_synced": synced,  # set only by auto_sync.py: when PR facts were last refreshed from GitHub
        "read_next": "areas/<area id>.yaml for full detail; bets/<id>.yaml for KPIs; SCOPE.md for what lives where",
        "signals": "on-track = all moving; at-risk = blocked <=14d, waits on a decision (>7d) or a blocked dependency, "
                   "or no update >14d; off-track = blocked >14d",
        "bets": bet_rows,
        "areas_without_bet": unbet,
        "areas": [{k: v for k, v in r.items() if k != "_wss" and v not in ("", [])}
                  for r in sorted(area_rows, key=lambda r: (sig[r["health"]["signal"]], r["id"]))],
        "active_last_14d": {repo: dict(sorted(who.items())) for repo, who in sorted(active.items())},
    }
    (ROOT / "INDEX.yaml").write_text(yaml.safe_dump(index, sort_keys=False, allow_unicode=True, width=110))
    print(f"ok: {len(bets)} bets, {len(areas)} areas, {len(ws_ids)} workstreams, "
          f"{sum(len(v) for v in dependents.values())} dependencies -> INDEX.yaml")


if __name__ == "__main__":
    main()
