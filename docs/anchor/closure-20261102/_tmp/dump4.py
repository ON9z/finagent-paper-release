# -*- coding: utf-8 -*-
"""把指定 id 的状态格原文整段导出（⚠ 不截断）。"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, r"C:/Users/<USER>/finagent/scripts")
import backlog_status as m  # noqa: E402

OUT = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/_tmp")

want = [a for a in sys.argv[1:] if not a.startswith("--")]
d = m.parse()
found = {}
for sec in d["sections"]:
    for it in sec["items"]:
        if it["id"] in want:
            found[it["id"]] = (sec["name"] if "name" in sec else "", it)
for w in want:
    if w not in found:
        print("MISS", w)
        continue
    secname, it = found[w]
    st = it.get("status", "") or ""
    p = OUT / f"cellfull_{w.replace('#','n')}.txt"
    p.write_text(
        f"id={it['id']}\nsection={secname}\nlead={m._lead_mark(st)!r}\ndone={it.get('done')}\n"
        f"status_from={it.get('status_from')}\nlen={len(st)}\n===STATUS===\n{st}\n",
        encoding="utf-8",
    )
    print(f"{w}: {p.name} {len(st)} chars lead={m._lead_mark(st)!r} done={it.get('done')}")
