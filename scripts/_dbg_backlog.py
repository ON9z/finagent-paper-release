# -*- coding: utf-8 -*-
import importlib.util
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("bs", "scripts/backlog_status.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

lines = m.BACKLOG.read_text(encoding="utf-8", errors="replace").splitlines()
PAT = re.compile(r"^#?[A-Z]?\d+$")
for j in range(922, 936):
    s = lines[j].rstrip()
    cells = m._cells(s)
    c0 = cells[0] if cells else None
    mk = bool(c0 and PAT.match(c0))
    print(f"  {j+1:>4} c0={c0!r:<16} ncell={len(cells)} match={mk}")
