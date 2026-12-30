# -*- coding: utf-8 -*-
"""领先题材数据墙摸底: 涨停原因文本 能否用 现有概念名 结构化。

三个问题:
  Q1 概念名长啥样(去后缀后核心词能不能当题材词典)
  Q2 涨停原因按 + 拆分后, top 标签词频(题材词 vs 个股事件词分布)
  Q3 概念核心词 对 涨停原因 的覆盖(多少涨停能被标到至少一个概念)
只读, 不写任何表。
"""
import sqlite3, sys, re
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")
db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

def q(sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]

# ---- Q1: 概念名形态 ----
print("=== Q1 概念名样本(全 375, 每 30 抽 1) ===")
concepts = [r["concept_name"] for r in q("SELECT DISTINCT concept_name FROM stock_board_concept")]
print("概念总数:", len(concepts))
for c in sorted(concepts)[::25]:
    print("  ", c)

# 去后缀得到核心词
def core(c):
    c = c.strip()
    for suf in ("概念", "板块", "指数", "主题"):
        if c.endswith(suf) and len(c) > len(suf):
            c = c[: -len(suf)]
    return c

cores = [core(c) for c in concepts]
# 去重 + 去掉 1 字/纯数字/超长
cores = sorted(set(x for x in cores if x and 2 <= len(x) <= 8))
print("去后缀核心词数:", len(cores))
print("核心词样本:", cores[:60])

# ---- Q2: 涨停原因标签词频 ----
print("\n=== Q2 涨停原因标签词频(top 40) ===")
reasons = [r["limit_up_reason"] or "" for r in q(
    "SELECT limit_up_reason FROM limitup_pool_ths WHERE limit_up_reason IS NOT NULL AND limit_up_reason!=''")]
print("reason 条数:", len(reasons))
tag_counter = Counter()
for r in reasons:
    for tag in re.split(r"[+\s、,，;；/]+", r):
        tag = tag.strip()
        if tag:
            tag_counter[tag] += 1
print("去重标签总数:", len(tag_counter))
for tag, cnt in tag_counter.most_common(40):
    print(f"  {cnt:6d}  {tag}")

# ---- Q3: 概念核心词 覆盖 涨停原因 ----
print("\n=== Q3 概念核心词命中涨停原因 ===")
hit = Counter()
total_hit = 0
no_hit = 0
for r in reasons:
    found = set()
    for c in cores:
        if c in r:
            found.add(c)
    if found:
        total_hit += 1
        for c in found:
            hit[c] += 1
    else:
        no_hit += 1
print(f"有 ≥1 概念命中的涨停: {total_hit}/{len(reasons)} = {total_hit/len(reasons):.1%}")
print(f"零命中的涨停: {no_hit} = {no_hit/len(reasons):.1%}")
print("命中最多的概念核心词 top 30:")
for c, cnt in hit.most_common(30):
    print(f"  {cnt:6d}  {c}")

# 零命中样本(看漏了什么)
print("\n零命中涨停原因样本(20 条):")
shown = 0
for r in reasons:
    if not any(c in r for c in cores):
        print("  ", r)
        shown += 1
        if shown >= 20:
            break
