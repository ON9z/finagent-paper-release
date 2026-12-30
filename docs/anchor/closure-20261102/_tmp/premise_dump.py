# -*- coding: utf-8 -*-
"""Dump the raw ledger row(s) for each of the 77 open items (authority = backlog_status.parse()).

⛔ 不改账本、⛔ 不写账本。只读。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as bs  # noqa: E402

BACKLOG = ROOT / "docs" / "backlog-master-20260917.md"
lines = BACKLOG.read_text(encoding="utf-8", errors="replace").splitlines()

d = bs.parse()
flat = [(s["title"], it) for s in d["sections"] for it in s["items"]]
op = [(t, it) for t, it in flat if bs.is_open_item(it)]
print("open =", len(op), "total =", d["total"], "done =", d["done"])

# 为每一行建索引：行号 -> (cleaned first cell, cleaned status cell index/text)
rows = []
for i, ln in enumerate(lines):
    cells = bs._cells(ln)
    if not cells:
        continue
    rows.append((i, cells, bs._clean(cells[0])))

out = []
missing = []
for title, it in op:
    cands = []
    for i, cells, c0 in rows:
        if c0 != it["id"] and c0 != it["uid"].split("#")[-1]:
            continue
        # 状态格必须逐字等于 parse() 看到的那一格（保证取到同一条）
        hit = any(bs._clean(c) == it["status"] for c in cells)
        if hit:
            cands.append((i, cells))
    if len(cands) != 1:
        missing.append((it["id"], len(cands), [c[0] + 1 for c in cands]))
        # 退而求其次：只按 id 取
        cands = [(i, cells) for i, cells, c0 in rows if c0 == it["id"]]
    out.append({
        "id": it["id"],
        "uid": it["uid"],
        "section": title,
        "status_from": it["status_from"],
        "done": it["done"],
        "n_cands": len(cands),
        "line_no": cands[0][0] + 1 if cands else None,
        "cells": cands[0][1] if cands else [],
        "raw": lines[cands[0][0]] if cands else "",
        "status": it["status"],
        "desc": it["desc"],
        "trigger": it["trigger"],
        "evidence": it["evidence"],
    })

print("无法唯一匹配的：", missing)
for r in out:
    print("\n" + "=" * 100)
    print(f"### id={r['id']}  line={r['line_no']}  sec={r['section']}  n_cands={r['n_cands']}  cells={len(r['cells'])}")
    for j, c in enumerate(r["cells"]):
        print(f"  [{j}] {c}")
pathlib.Path(ROOT / "docs/anchor/closure-20261102/_tmp/open77_raw.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nwrote open77_raw.json  n=", len(out))
