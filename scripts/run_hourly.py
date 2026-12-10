#!/usr/bin/env python3
"""launchd entry: scan (queue new items), then auto_sync (facts-only commit + push)."""
import os
import pathlib
import subprocess
import sys

here = pathlib.Path(__file__).resolve().parent
os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")  # launchd has a bare PATH
for s in ("scan.py", "auto_sync.py"):
    subprocess.run([sys.executable, "-I", str(here / s)], timeout=300)
