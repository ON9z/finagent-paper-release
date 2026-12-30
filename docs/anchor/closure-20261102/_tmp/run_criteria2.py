# -*- coding: utf-8 -*-
"""第二轮：用修好的量具重跑 A131 / 27 / A153 / 52 / A143 / A139。只读。"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sqlite3

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")


def ro():
    c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    c.execute("PRAGMA query_only=1")
    return c


out = {}

# A131 —— 正确的表是 llm_calls（llm_call_log 无 origin/task 列）
c = ro()
n = c.execute("SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL").fetchone()[0]
tot = c.execute("SELECT COUNT(*) FROM llm_calls WHERE origin='production'").fetchone()[0]
alln = c.execute("SELECT COUNT(*) FROM llm_calls").fetchone()[0]
origins = c.execute("SELECT origin, COUNT(*) FROM llm_calls GROUP BY origin").fetchall()
c.close()
out["A131"] = dict(cmd="SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL",
                   val=n, tot=tot, alln=alln, origins=origins,
                   satisfied=(n == 0), note="判据原句写的是 llm_call_log（该表无 origin/task 列）⇒ 表名错，真表是 llm_calls")
print("A131", out["A131"])

# 27 —— 只读 src/agent/scheduler.py（⛔ 不是 logs/tmp 的副本）
p = ROOT / "src" / "agent" / "scheduler.py"
src = p.read_text(encoding="utf-8")
tree = ast.parse(src)
vals = {}
for node in tree.body:
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        tg = node.targets if isinstance(node, ast.Assign) else [node.target]
        for t in tg:
            if isinstance(t, ast.Name) and t.id in ("SCHEDULE", "EVENT_BUDGET_MIN"):
                vals[t.id] = ast.literal_eval(node.value)
S, B = vals["SCHEDULE"], vals["EVENT_BUDGET_MIN"]
names = []
for el in S:
    if isinstance(el, dict):
        names.append(el.get("name") or el.get("task") or el.get("id"))
    else:
        names.append(el)
ks, kb = set(map(str, names)), set(B)
print("27 SCHEDULE 元素", len(S), "BUDGET 键", len(B))
print("27 元素名样本", names[:4])
print("27 差 S-B", sorted(ks - kb), "差 B-S", sorted(kb - ks))
out["27"] = dict(cmd="ast: src/agent/scheduler.py SCHEDULE vs EVENT_BUDGET_MIN",
                 n_s=len(S), n_b=len(B), only_s=sorted(ks - kb), only_b=sorted(kb - ks),
                 satisfied=(ks == kb))

# A153 —— CONFIGS 是 AnnAssign
p = ROOT / "scripts" / "mc4_qlora_train.py"
tree = ast.parse(p.read_text(encoding="utf-8"))
cfgs = None
for node in tree.body:
    if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "CONFIGS":
        cfgs = ast.literal_eval(node.value)
    if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CONFIGS" for t in node.targets):
        cfgs = ast.literal_eval(node.value)
print("A153 CONFIGS 顶层键 =", sorted(cfgs))
probe, full = cfgs["probe"], cfgs["full"]
ks, kf = set(probe), set(full)
diff = sorted(k for k in ks & kf if probe[k] != full[k])
same = sorted(k for k in ks & kf if probe[k] == full[k])
print("A153 probe", len(ks), "full", len(kf), "差异", len(diff), diff, "相同", len(same), same)
out["A153"] = dict(cmd="ast: CONFIGS['probe'] vs CONFIGS['full']", n_p=len(ks), n_f=len(kf),
                   diff=diff, same=same, satisfied=(len(ks) == 9 and len(diff) == 6 and len(same) == 3))

# 52 —— pending_orders 存在（149 行）⇒ 量「超一天」的行数
c = ro()
cols = [r[1] for r in c.execute('PRAGMA table_info("pending_orders")')]
print("52 pending_orders 列 =", cols)
tcol = next((x for x in cols if re.search(r"time|date|created|ts", x, re.I)), None)
rows = c.execute('SELECT * FROM "pending_orders" LIMIT 3').fetchall()
print("52 样本行 =", rows)
agg = None
if tcol:
    agg = c.execute(f'SELECT MIN("{tcol}"), MAX("{tcol}") FROM "pending_orders"').fetchone()
print("52 时间列 =", tcol, "范围 =", agg)
c.close()
out["52"] = dict(cmd="pending_orders 行数 / 时间列范围", n=149, tcol=tcol, rng=agg,
                 satisfied=None, note="表存在且 149 行 ⇒「表不存在」这一腿不成立；须量『超一天』行数")

# A143 —— 那 10 次命中在哪
print("\nA143 命中位置：")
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
            line = t[: m.start()].count("\n") + 1
            loc.append((sx.split("/finagent/")[-1], line, t.splitlines()[line - 1].strip()[:90]))
for x in loc:
    print("  ", x)
out["A143"] = dict(cmd="扫描命中位置", n=len(loc), loc=loc[:12],
                   satisfied=(len(loc) == 0))

# A139 —— 修正后的分母
base = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs")
files = sorted(base.glob("*.json"))
kinds = {}
fake = 0
for f in files:
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        continue
    k = j.get("kind")
    kinds[repr(k)] = kinds.get(repr(k), 0) + 1
print("\nA139 文件", len(files), "distinct kind =", len(kinds))
out["A139"] = dict(cmd="遍历归档 ruler_runs 数 kind", files=len(files), distinct=len(kinds),
                   kinds=sorted(kinds.items(), key=lambda x: -x[1])[:5],
                   satisfied=(len(kinds) == 1))

json_path = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "run_criteria2.json"
json_path.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("\nWROTE", json_path)
