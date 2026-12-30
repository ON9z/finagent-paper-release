# -*- coding: utf-8 -*-
"""把「未收口」按【格首标记】分类 —— ⭐ 用账本自己的格首，⛔ 不用分诊的 verdict。

## ⚠ 来历（⭐ 它不是我今天新写的）
⭐ 原版在 `logs/tmp/_classify185.py`（⚠ **2026-09-27** 写的）—— ⚠ 而 **`logs/` 被 `.gitignore`**
  ⇒ ⭐ **它不在库里** ⇒ ⚠ **新窗口 / 读这个仓的人都看不见它** ✓
⇒ ⭐ **本笔把它搬进 `scripts/`**（⚠ 只搬 + 补，⛔ 不改它的判据）✓

## ⚠ 本笔补了什么（⭐ 原版只标了 3 种格首的语义，实测有 **11 种**）
⚠ 实测分布：`⏳`97 · **`开`48** · `🚧`10 · `未`7 · `⭐`6 · `🟡`4 · `⬜`4 · `🔴`3 · `P`2 · `⛔`1 · `🟠`1
  ⇒ ⭐ **原版让 75 条落在「无语义」里** ✓
⭐ 补的语义**全部从样本读出**（⚠ 每条只读，⛔ 不推断）：
  · `未`  = **「未修」⇒ 有明确动作**
  · `⭐`  = ⚠ **形态异常**：那是「⭐ 可复跑判据（…）」⇒ **判据格被当成了状态格**
  · `🟡`/`🔴`/`🟠` = ⚠ **样本全是「待裁」⇒ 归用户**
  · `⬜`  = 「未做」/「半个修复」混
  · `P`   = 「P1 · 开」/「P2 · 开」⇒ ⚠ 与 `开` 同族
  · `开`  = ⚠ **不明**：⚠ 实测它们 **09-27 被补过「机制 + 可复跑判据」** ⇒ ⭐ 需逐条看
  · `⏳`  = ⚠ **必须逐条分**（待办 vs 待裁），⛔ 不能一刀切

⚠ 只读，⛔ 不改任何判决。
⚠ 判据来源：记忆 `finagent-triage-bucket-needs-ledger-crosscheck`
  （「分诊的 already_done 15 条里只有 1 条真可闭」⇒ 上游清单一律当假设，与账本冲突以账本为准）✓
"""
from __future__ import annotations

import collections
import re
import sys

sys.path.insert(0, "scripts")
import backlog_status as BS                                  # noqa: E402

SEMANTICS = {
    "⏳": "（待办/待裁 —— ⚠ 混着「等我做」和「等用户裁」⇒ ⛔ 不能一刀切）",
    "开": "（状态列停在「开」—— ⚠ 实测：它们 09-27 被补过「机制 + 可复跑判据」⇒ ⭐ 逐条看）",
    "🚧": "（进行中/部分完成 —— ⭐ **可推**）",
    "未": "（「未修」—— ⭐ 有明确动作）",
    "⭐": "⚠（**形态异常**：那是「⭐ 可复跑判据（…）」⇒ 判据格被当成了状态格）",
    "🟡": "⚠（样本全是「待裁」⇒ 归用户）",
    "🔴": "⚠（样本全是「待裁」⇒ 归用户）",
    "🟠": "⚠（「待裁」⇒ 归用户）",
    "⬜": "（「未做」/「半个修复」混）",
    "P": "（「P1 · 开」/「P2 · 开」⇒ 与 `开` 同族）",
    "⛔": "（未授权/禁止 —— ⚠ 等用户点头）",
}
CAN_PUSH = ("🚧", "未", "⬜")          # ⭐ 明确可推的格首（⚠ 样本读出，⛔ 非推断）


def main() -> int:
    d = BS.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    open_items = [it for it in items if BS.is_open_item(it)]
    print("parse() 共 %d 条 · 未收口 %d 条（权威判据 `backlog_status.is_open_item`，⚠ 已扣掉第三态）"
          % (len(items), len(open_items)))
    print("（顶层 total 声明 = %s · open = %s）" % (d.get("total"), d.get("open")))

    buckets = collections.defaultdict(list)
    for it in open_items:
        buckets[BS._lead_mark(it.get("status") or "")].append(it)

    # ⚠⚠ 覆盖闭合（⛔ 不静默降级 —— 本仓已记「数出来的闸必须断言下界」）
    total = sum(len(v) for v in buckets.values())
    if total != len(open_items):
        print("⛔⛔ **覆盖不闭合**：分桶合计 %d ≠ 未收口 %d ⇒ ⛔ 别信下面的分布"
              % (total, len(open_items)))
        return 2

    n_push = sum(len(buckets[k]) for k in CAN_PUSH if k in buckets)
    unknown = sorted(k for k in buckets if k not in SEMANTICS)
    print("⭐ **覆盖闭合 = OK**（分桶合计 %d == 未收口 %d）" % (total, len(open_items)))
    print("⭐ **明确可推**（格首 ∈ %s）= **%d 条**" % ("/".join(CAN_PUSH), n_push))
    if unknown:
        print("⚠ **没有语义的格首** = %s（⚠ 这是缺口，⛔ 别读成「没有那一类」）" % unknown)
    print()

    for lead, arr in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        print("=" * 88)
        print("格首 %r —— %d 条  %s" % (lead, len(arr), SEMANTICS.get(lead, "⚠（无语义）")))
        for it in arr[:70]:
            stat = re.sub(r"\s+", " ", (it.get("status") or "")).strip()
            print("   %-12s %s" % (it.get("id") or str(it.get("uid", ""))[:12], stat[:92]))
        if len(arr) > 70:
            print("   … 另有 %d 条" % (len(arr) - 70))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
