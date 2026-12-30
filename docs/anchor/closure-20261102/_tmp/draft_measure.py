# -*- coding: utf-8 -*-
"""为两条替代判据做实测 + 负控。只读（git 只读、SQL 只读）。"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")

print("=== A131 列名来源 ===")
c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
c.execute("PRAGMA query_only=1")
cols = [r[1] for r in c.execute("PRAGMA table_info(llm_calls)")]
print("llm_calls 列数 =", len(cols), cols)
n = c.execute("SELECT COUNT(*) FROM llm_calls WHERE origin='production' AND task IS NULL").fetchone()[0]
print("production 且 task IS NULL =", n)
try:
    c.execute("SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL").fetchone()
    print("负控：旧句未报错 ⛔（不符合预期）")
except sqlite3.OperationalError as e:
    print("负控：旧句报错 ✓ →", e)
c.close()

print("\n=== A118 ① ② 标题（现场取，不写死）===")
R = ["git", "-C", str(ROOT)]
a = subprocess.run(R + ["log", "-1", "--format=%s", "-S这个说法", "--", "src/analysis/chase_filters.py"],
                   capture_output=True, text=True).stdout.strip()
b = subprocess.run(R + ["log", "-1", "--format=%s", "--", "backfill_money_standalone.py"],
                   capture_output=True, text=True).stdout.strip()
print("① =", repr(a))
print("② =", repr(b))

print("\n=== A118 ③ 12 个 id 的包含判定 ===")
ids = ["N5", "18", "19", "27", "29", "40", "60", "113", "160", "K1", "K2", "W7"]
j = json.loads((ROOT / "docs/openitems-triage-20260926/textonly-fixes.json").read_text(encoding="utf-8"))
pool = {p.get("id") for p in j.get("per_item", [])}
print("json 里 per_item 数 =", len(j.get("per_item", [])), "· id 样本 =", sorted(x for x in pool if x)[:8])
hit = [i for i in ids if i in pool]
miss = [i for i in ids if i not in pool]
print(f"命中 {len(hit)}/12 · 缺 {miss}")

print("\n=== A118 负控：把期望标题改一个字 ===")
mut = a.replace("收口", "收囗", 1) if "收口" in a else a + "X"
print("原句 ==", a == a, "· 改后是否仍逐字相等 =", mut == a, "（必须 False）")

print("\n=== A131 负控第二通道：表名换对后旧列还报错吗 ===")
c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
try:
    c.execute("SELECT COUNT(*) FROM llm_call_log WHERE task IS NULL").fetchone()
    print("llm_call_log.task 存在 ⛔")
except sqlite3.OperationalError as e:
    print("llm_call_log.task 不存在 ✓ →", e)
c.close()
