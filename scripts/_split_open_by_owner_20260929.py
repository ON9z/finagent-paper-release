# -*- coding: utf-8 -*-
"""在【未收口】这个总体里，按格内文字分出「归用户」与「候选可做」。

## ⚠ 为什么不用 `keepclass.json`
⭐ 它自己的 docstring 逐字：「把 **`AUDIT-S*.json` 里 `action=keep` 的条目**分类」
⚠ ⇒ **它的总体是「审计 keep 条目」，⛔ 不是「账本的未收口」** ⇒ ⭐ **用它筛未收口 = 跨口径** ✓

## ⚠ 判据（⚠ 当场可判，且【双向】）
  · ⭐ **归用户** ⟺ 状态格里出现「归用户 / 待用户 / 待裁 / 请你裁 / 等用户 / 须先点名 / 等你点头 …」
  · ⭐ **候选可做** ⟺ ⛔ **不出现**上述任一词
⚠ ⚠ **双向都要报**（⚠ 本仓准则 5：单向断言对「放松」方向失明）：
  ⭐ **两个集合必须【恰好】覆盖未收口**（⛔ 不重不漏）—— 不满足就**亮红** ✓

⚠ 只读，⛔ 不改任何判决。

## ⭐ 2026-10-05 订正（`backlog-134-diagnosis.md` §7.2）：文本源改用【完整单元格】
  ⚠ 原写法用 `it["desc"]`，而 `backlog_status.parse()` 里 `desc = _clean(cells[1])[:110]`
  ⇒ **截断**。⚠ 危险的偏法是「把『归用户』显示成『可做』」。
  ⭐ **实测当天影响 = 0**（截断口径 50 · 全文字口径 50 · 改归边 **0 行**）⇒ 修的是**潜伏**风险，⛔ 不是数。
  配对由 **`backlog_open_composition.load()`** 负责（它自己断言「配对不上就停」）⇒ ⛔ 本脚本不自编第四份配对。
  ⚠ **ASK 词表原样保留**（⛔ 不动 —— 那是口径，不是缺陷）。
"""
from __future__ import annotations

import re
import sys

sys.path.insert(0, "scripts")
import backlog_status as bs                                  # noqa: E402
import backlog_open_composition as boc                       # noqa: E402
sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None

# ⚠ 判据词表（⭐ 与 `check_pending.py` 的 ASK 同源，⛔ 不另立一套）
ASK = re.compile(r"归用户|待用户|待裁|请你裁|等你裁|等用户|须先点名|用户点名|用户点头|"
                 r"请你定|需用户|归你|待你|你点头")


def main() -> int:
    d = bs.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    open_items = [it for it in items if not it["done"]]

    # ⭐ 文本源 = 【完整单元格】。⚠ 配对交给 boc（⛔ 不自编第四份）。
    _meta, _pop, allit = boc.load()
    full_open = [r for r in allit if r["st"] == "open"]
    # ⚠⚠ 双向夹逼：两个口径的人口必须一致（⛔ 不一致就停，别让数看起来对）
    if len(full_open) != len(open_items):
        print("  ⛔⛔ 人口不一致：`parse()` 的 `not done` = %d ≠ `load()` 的 `open` = %d ⇒ 停"
              % (len(open_items), len(full_open)))
        return 2

    user, todo = [], []
    for it in full_open:
        blob = str(it.get("status", "")) + str(it.get("cell", ""))
        (user if ASK.search(blob) else todo).append(it)

    # ⭐ 把「截断 vs 全文」两个数**都打出来**（⚠ 本笔实测同值；⛔ 别让读者以为它修了一个数）
    _trunc_todo = sum(1 for it in open_items
                      if not ASK.search(str(it.get("status", "")) + str(it.get("desc", ""))))
    _full_todo = len(todo)
    print("  ⭐ 文本源对照：截断 desc ⇒ %d · 完整单元格 ⇒ %d%s"
          % (_trunc_todo, _full_todo, "（同值）" if _trunc_todo == _full_todo else "（⚠ 不同！）"))

    print("=" * 74)
    print("⭐ 未收口按【归用户 / 候选可做】两分（⚠ 判据 = 格内文字，⛔ 非过期分类表）")
    print("=" * 74)
    print("  ① 未收口（`parse()` 口径）        = **%d**" % len(open_items))
    print("  ② ⛔ 归用户（格内有「待你裁」词）   = **%d**" % len(user))
    print("  ③ ⭐ 候选可做（格内【无】那些词）    = **%d**" % len(todo))
    s = len(user) + len(todo)
    # ⚠⚠ 双向夹逼：⛔ 不重不漏（本仓准则 5）
    if s != len(open_items):
        print("  ⛔⛔ **覆盖不闭合**：%d + %d = %d ≠ %d ⇒ ⚠ 别信上面的数" % (len(user), len(todo), s, len(open_items)))
        return 2
    print("  ⭐ **覆盖闭合 = OK**（%d + %d == %d）" % (len(user), len(todo), len(open_items)))
    print()
    print("  ⭐ **候选可做明细**（⚠ 前 40，⚠ 每条仍要先读它自己声明的判据）：")
    for it in todo[:40]:
        print("     %-8s %.76s" % (str(it["id"]), str(it["cell"]).replace("\n", " "))[:92])
    print()
    print("  ⚠⛔ **「候选可做」⛔ 不等于「该做」** —— ⭐ 每条先答两问（本仓判例）：")
    print("     ① **改完它变成几**（一个可复跑的数；⚠ 与现在相同 ⇒ 改的是别的东西）")
    print("     ② **它自己声明的判据是什么**（⚠ 有的格内写着别的约束）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
