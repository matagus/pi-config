#!/usr/bin/env python3
"""Regenerate index.html from an existing results.json without crawling."""
import json
import sys
from pathlib import Path
from qa import render_report

if len(sys.argv) != 2:
    raise SystemExit("usage: report.py /path/to/run")
run = Path(sys.argv[1]).resolve()
data = json.loads((run / "results.json").read_text())
render_report(data, run)
print(run / "index.html")