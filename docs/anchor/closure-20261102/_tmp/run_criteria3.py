# -*- coding: utf-8 -*-
"""第三轮：27 / A153 / 52 / A143 命中位置 / A139。只读。"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sqlite3

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
res = {}

# ---- 27 ----
p = ROOT / "src" / "agent" / "scheduler.py"
tree = ast.parse(p.read_text(encoding="utf-8"))
node_s = node_b = None
for n in tree.body:
    if isinstance(n, ast.Assign):
        for t in n.targets:
            if getattr(t, "id", "") == "SCHEDULE":
                node_s = n.value
            if getattr(t, "id", "") == "EVENT_BUDGET_MIN":
                node_b = n.value
S = [e.elts[0].value for e in node_s.elts if isinstance(e, ast.Tuple) and e.elts and isinstance(e.elts[0], ast.Constant)]
B = [k.value for k in node_b.keys]
print("27 SCHEDULE 元素数 =", len(S), "· 元素名 =", S)
print("27 EVENT_BUDGET_MIN 键数 =", len(B), "· 键 =", B)
only_s, only_b = sorted(set(S) - set(B)), sorted(set(B) - set(S))
print("27 只在 SCHEDULE =", only_s, "· 只在 BUDGET =", only_b)
res["27"] = dict(n_s=len(S), n_b=len(B), only_s=only_s, only_b=only_b, satisfied=(set(S) == set(B)))

# ---- A153 ----
p = ROOT / "scripts" / "mc4_qlora_train.py"
tree = ast.parse(p.read_text(encoding="utf-8"))
cfgs = None
for n in tree.body:
    tgt = n.target if isinstance(n, ast.AnnAssign) else (
        n.targets[0] if isinstance(n, ast.Assign) and len(n.targets) == 1 else None)
    if getattr(tgt, "id", "") == "CONFIGS":
        cfgs = ast.literal_eval(n.value)
print("\nA153 CONFIGS 顶层键 =", sorted(cfgs))
probe, full = cfgs["probe"], cfgs["full"]
ks, kf = set(probe), set(full)
diff = sorted(k for k in ks & kf if probe[k] != full[k])
same = sorted(k for k in ks & kf if probe[k] == full[k])
print("A153 probe", len(ks), "键 · full", len(kf), "键")
print("A153 差异", len(diff), diff)
print("A153 相同", len(same), same)
res["A153"] = dict(n_p=len(ks), n_f=len(kf), diff=diff, same=same,
                   satisfied=(len(ks) == 9 and len(diff) == 6 and len(same) == 3))

# ---- 52 ----
c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
c.execute("PRAGMA query_only=1")
cols = [r[1] for r in c.execute('PRAGMA table_info("pending_orders")')]
print("\n52 pending_orders 列 =", cols)
rows = c.execute('SELECT * FROM "pending_orders" ORDER BY rowid DESC LIMIT 3').fetchall()
print("52 最后 3 行 =", rows)
res["52_cols"] = cols
res["52_sample"] = rows
c.close()

# ---- A143 命中位置 ----
print("\nA143 逐条命中：")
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
            loc.append((sx.split("/finagent/")[-1], ln, t.splitlines()[ln - 1].strip()[:100]))
for x in loc:
    print("  ", x)
res["A143"] = dict(n=len(loc), loc=loc, satisfied=(len(loc) == 0))

# ---- A139 ----
base = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs")
files = sorted(base.glob("*.json"))
kinds = {}
for f in files:
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        continue
    k = j.get("kind")
    kinds[repr(k)] = kinds.get(repr(k), 0) + 1
print("\nA139 文件 =", len(files), "· distinct kind =", len(kinds), kinds)
res["A139"] = dict(files=len(files), kinds={k: v for k, v in kinds.items()},
                   satisfied=(len(kinds) <= 1))

(ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "run_criteria3.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("\nOK")
