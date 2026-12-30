# -*- coding: utf-8 -*-
"""复核「两个总体差 33」—— ⚠ 这是**换通路**复核（⚠ 上一次 B 是正则抽的，可能抽错）。

判据（⚠ 本笔必须能答出）：
  · ⭐ A（全表 ⏳ 的 id）—— ⚠ 用**权威解析器** `backlog_status.parse()`，⛔ 不自编正则
  · ⭐ B（`## 🚧 活动挂起项` 那一节里【原样出现】的 id）
  · ⚠ A − B 的每一条：在**那一节原文**里做**逐字子串**搜索（⛔ 不做编号归一化 —— 本仓已记该病）
     ⭐ 同时报「它在**整份账本**里出现几次」—— ⚠ 若整份账本都搜不到 ⇒ 那是【别的坏法】
"""
from __future__ import annotations

import sys

sys.path.insert(0, "scripts")
import backlog_status as bs   # noqa: E402

ROOT_TXT = open("docs/backlog-master-20260917.md", encoding="utf-8").read()

d = bs.parse() if callable(getattr(bs, "parse", None)) else None   # ⚠ parse() 零参（自带路径）
print("parse() 返回:", type(d).__name__)
if isinstance(d, dict):
    print("  键:", sorted(d.keys()))

# ⭐ A：全表里「首标记 == ⏳」的 id
A = []
secs = d.get("sections") if isinstance(d, dict) else None
if not isinstance(secs, list):
    raise SystemExit("⛔ sections 不是 list")
print("  sections = %d 个" % len(secs))
print("  sec[0] 类型 = %s" % type(secs[0]).__name__)
if isinstance(secs[0], dict):
    print("  sec[0] 键 = %s" % sorted(secs[0].keys()))
    for k, v in secs[0].items():
        if isinstance(v, list) and v:
            print("     %s -> list[%d], 元素类型 %s" % (k, len(v), type(v[0]).__name__))
            if isinstance(v[0], dict):
                print("        元素键 = %s" % sorted(v[0].keys()))
items = []
for s in secs:
    if isinstance(s, dict):
        for k, v in s.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                items.extend(v)
print("  ⭐ 汇总 items = %d" % len(items))
if items:
    print("  样本 = %s" % {k: str(v)[:40] for k, v in items[0].items()})

lead = getattr(bs, "_lead_mark", None)
for it in items:
    s = it.get("status") if isinstance(it, dict) else None
    if s is None:
        continue
    lm = lead(s) if lead else None
    if lm == "⏳":
        A.append(str(it.get("id")))
print("⭐ A（全表 ⏳）= %d" % len(A))

# ⭐ 那一节的原文
BLOCK = "## 🚧 活动挂起项"
i = ROOT_TXT.find(BLOCK)
assert i >= 0, "⛔ 找不到那一节"
j = ROOT_TXT.find("\n## ", i + len(BLOCK))
blk = ROOT_TXT[i: j if j > 0 else len(ROOT_TXT)]
print("⭐ 那一节 = %d 字节" % len(blk))

# ⭐ B：那一节里【原样子串】出现的 A 的 id（⚠ 最保守的判法：只要出现过就算「提了」）
missing = [x for x in A if x not in blk]
print("⭐ A − B（那一节里【逐字搜不到】）= %d" % len(missing))
for x in missing:
    n_all = ROOT_TXT.count(x)
    print("   %-6s 整份账本出现 %d 次" % (x, n_all))

# ⚠ 把 missing 的账本原行打出来（⚠ 只看状态格，⛔ 不 dump 整条）
print("\n⭐ 那 33 条的账本原行：")
for ln in ROOT_TXT.splitlines():
    for x in missing:
        if ln.strip().startswith("| " + x + " ") or ("| " + x + " |") in ln:
            print("   " + ln[:190])
            break
