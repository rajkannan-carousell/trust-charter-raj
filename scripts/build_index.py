#!/usr/bin/env python3
"""Validate areas/*.yaml against the schema and regenerate INDEX.yaml (never edit INDEX by hand)."""
import json
import pathlib
import re
import sys

import jsonschema
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
schema = json.loads((ROOT / "schemas/area.schema.json").read_text())
validator = jsonschema.Draft202012Validator(schema)

errors, areas = [], []
for path in sorted((ROOT / "areas").glob("*.yaml")):
    for n, line in enumerate(path.read_text().splitlines(), 1):
        # an unquoted " #" silently truncates the value as a YAML comment
        if re.match(r'^\s*(- )?[a-z_]+: [^"{>|\s].* #', line):
            errors.append(f"{path.name}:{n}: quote this value, ' #' starts a YAML comment")
    # BaseLoader keeps dates as strings, matching the schema's string types
    data = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    for e in validator.iter_errors(data):
        errors.append(f"{path.name}: {'/'.join(map(str, e.path)) or '<root>'}: {e.message}")
    if data.get("id") != path.stem:
        errors.append(f"{path.name}: id '{data.get('id')}' must equal the file name")
    areas.append(data)

if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)

ORDER = {"blocked": 0, "pending-decision": 1, "moving": 2, "idle": 3, "done": 4, "dropped": 5}
index = {
    "generated_by": "scripts/build_index.py — do not edit by hand",
    "read_next": "areas/<area id>.yaml for full detail (PRs, threads, docs)",
    "areas": [],
}
for a in sorted(areas, key=lambda a: (ORDER[a["status"]], a["id"])):
    index["areas"].append({
        "id": a["id"],
        "name": a["name"],
        "status": a["status"],
        "next_move": a.get("next_move", ""),
        "workstreams": [
            {k: v for k, v in {
                "id": w["id"],
                "name": w["name"],
                "status": w["status"],
                "blocker": w.get("blocker", ""),
                "waiting_on": w.get("waiting_on", ""),
                "open_prs": sum(1 for p in w.get("prs", []) if p["review"] != "merged"),
            }.items() if v not in ("", 0)}
            for w in sorted(a["workstreams"], key=lambda w: (ORDER[w["status"]], w["id"]))
        ],
    })

(ROOT / "INDEX.yaml").write_text(yaml.safe_dump(index, sort_keys=False, allow_unicode=True, width=110))
print(f"ok: {len(areas)} areas, {sum(len(a['workstreams']) for a in areas)} workstreams -> INDEX.yaml")
