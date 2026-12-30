# -*- coding: utf-8 -*-
"""第四轮：A153(dict(...) 调用) / 52 / A143 / A139。只读。"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sqlite3

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
res = {}


def ev(node):
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "dict":
        d = {}
        for kw in node.keywords:
            d[kw.arg] = ast.literal_eval(kw.value)
        return d
    return ast.literal_eval(node)


p = ROOT / "scripts" / "mc4_qlora_train.py"
tree = ast.parse(p.read_text(encoding="utf-8"))
cfgs = None
for n in tree.body:
    tgt = n.target if isinstance(n, ast.AnnAssign) else (
        n.targets[0] if isinstance(n, ast.Assign) and len(n.targets) == 1 else None)
    if getattr(tgt, "id", "") == "CONFIGS":
        cfgs = {k.value: ev(v) for k, v in zip(n.value.keys, n.value.values)}
probe, full = cfgs["probe"], cfgs["full"]
ks, kf = set(probe), set(full)
diff = sorted(k for k in ks & kf if probe[k] != full[k])
same = sorted(k for k in ks & kf if probe[k] == full[k])
print("A153 probe =", probe)
print("A153 full  =", full)
print(f"A153 键 {len(ks)} vs {len(kf)} · 差异 {len(diff)} {diff} · 相同 {len(same)} {same}")
res["A153"] = dict(n_p=len(ks), n_f=len(kf), diff=diff, same=same,
                   satisfied=(len(ks) == 9 and len(diff) == 6 and len(same) == 3))

# ---- 52 ----
c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
c.execute("PRAGMA query_only=1")
cols = [r[1] for r in c.execute('PRAGMA table_info("pending_orders")')]
print("\n52 pending_orders 列 =", cols)
for r in c.execute('SELECT * FROM "pending_orders" ORDER BY rowid DESC LIMIT 3'):
    print("   样本:", r)
res["52_cols"] = cols
c.close()

# ---- A143 ----
pat = re.compile(r"K-906 *过|F-fin *过")
loc = []
for root in ("docs", "src", "scripts"):
    for f in pathlib.Path(ROOT / root).rglob("*"):
        if not f.is_file() or f.suffix not in (".md", ".py"):
            continue
        sx = str(f).replace("\\", "/")
        if any(x in sx for x in ("audit", "backlog-master", "anchor-handoff")):
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        for m in pat.finditer(t):
            ln = t[:m.start()].count("\n") + 1
            loc.append([sx.split("/finagent/")[-1], ln, t.splitlines()[ln - 1].strip()[:110]])
print("\nA143 命中", len(loc))
for x in loc:
    print("   ", x)
res["A143"] = dict(n=len(loc), loc=loc)

# ---- A139 ----
base = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs")
files = sorted(base.glob("*.json"))
kinds = {}
for f in files:
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        continue
    kinds[repr(j.get("kind"))] = kinds.get(repr(j.get("kind")), 0) + 1
print("\nA139 文件 =", len(files), "· distinct kind =", len(kinds))
for k, v in kinds.items():
    print("   ", v, k[:110])
res["A139"] = dict(files=len(files), kinds={k: v for k, v in kinds.items()})

(ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "run_criteria4.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("OK")
