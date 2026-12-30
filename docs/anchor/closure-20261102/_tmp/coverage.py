# -*- coding: utf-8 -*-
"""77 条 open 的覆盖盘点：谁已带本线三段式声明，谁格内自带三段，谁还缺。"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)

data = bs.parse()
open_items = []
third = []
for sec in data["sections"]:
    for it in sec["items"]:
        if bs._is_third_state(it):
            third.append(it)
        elif not it["done"]:
            open_items.append((sec.get("title", ""), it))

print(f"OPEN_COUNT {len(open_items)}  THIRD_STATE {len(third)}")
print("THIRD_IDS", " ".join(i["id"] for i in third))

MY = "本线三段式声明"
PREM = ("前提：", "卡点：", "阻塞：", "卡在")
WHO = ("谁能解：", "归用户", "归 team-lead", "等你", "待裁", "归你")
CRIT = ("判据：", "可复跑", "做完判据", "判定条件")

rows = []
for title, it in open_items:
    st = it["status"]
    rows.append({
        "id": it["id"],
        "lead": bs._lead_mark(st),
        "len": len(st),
        "mine": MY in st,
        "prem": any(k in st for k in PREM),
        "who": any(k in st for k in WHO),
        "crit": any(k in st for k in CRIT),
        "title": title,
    })

out = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "coverage.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

mine = [r for r in rows if r["mine"]]
full = [r for r in rows if not r["mine"] and r["prem"] and r["who"] and r["crit"]]
rest = [r for r in rows if not r["mine"] and r not in full]

print(f"MINE {len(mine)}")
print("MINE_IDS", " ".join(r["id"] for r in mine))
print(f"CELL_FULL {len(full)}")
print("CELL_FULL_IDS", " ".join(r["id"] for r in full))
print(f"REST {len(rest)}")
for r in rest:
    print(f"  {r['id']:<8} lead={r['lead']} len={r['len']:<5} prem={int(r['prem'])} who={int(r['who'])} crit={int(r['crit'])}  {r['title'][:28]}")
