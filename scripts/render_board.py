#!/usr/bin/env python3
"""Render INDEX.yaml into out/board.html (the Charter Board page). Run after build_index.py."""
import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
index = yaml.safe_load((ROOT / "INDEX.yaml").read_text())
data = json.dumps(index, ensure_ascii=False).replace("<", "\\u003c")  # safe inside <script>
html = (ROOT / "scripts/board_template.html").read_text().replace("/*DATA*/null", data, 1)
(ROOT / "out").mkdir(exist_ok=True)
(ROOT / "out/board.html").write_text(html)
print(f"ok: out/board.html ({len(html) // 1024} KB)")
