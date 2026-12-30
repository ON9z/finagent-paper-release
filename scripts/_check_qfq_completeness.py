# -*- coding: utf-8 -*-
"""`stock_daily_qfq` 的**行数完整性**检查（账本 `W29` 的候选修法 (d)）。**只读。**

## 为什么有它（`W29` 的**主症状**）

⭐ `W29` 逐字记着：「`stock_daily_qfq` **正在静默缺行**，连续 3 个交易日、缺口 ~4,840 只/日，
**而新鲜度哨兵报 `lag=0`**」。
⇒ ⭐ **哨兵看不见它**：⚠ `freshness_sentinel` 判的是 `MAX(date)`（**最新日期**），
⚠ **而这里缺的是【行数】** ⇒ ⭐ **日期是新的、行数却少了一截 ⇒ 哨兵全绿** ✅

## ⚠⚠ 口径（⭐ 这段是本脚本的**全部价值** —— 我实测出来的）

⚠ **不排除任何一类**去比 ⇒ **常态就是 0.973**，⚠ **而那【不是缺口】**：
⭐ 实测（2026-09-27）：`16` 开头（**LOF 基金**）**整类不在 `qfq` 里**（169/184 只），
⚠ 而**已覆盖的前缀里完全没有 `16`** ⇒ ⭐ 那是**整类不在**，⛔ 不是「漏了几天」。

⭐ **排除 `16%` 之后**，实测逐日覆盖率：

| 日期 | 覆盖率 |
|---|---|
| `09-15`~`09-18` | **0.9980 / 0.9980 / 0.9983 / 0.9983** |
| `09-21`~`09-24` | **0.9983 / 0.9980 / 0.9980 / 0.9978** |

⇒ ⭐ **天天一样、零异常** ⇒ ⭐ **阈值取 ~0.995（⛔ 不是 `W29` 原文写的 0.95）** ——
⚠ **0.95 会把这个 2.7% 的【常态】当正常**，⭐ **而它恰恰是本条要抓的那种缺口。**

## ⭐ 2026-10-15 口径追加：**停牌日不算缺口**（用户逐字裁决）

⚠ 上表的 `0.9978~0.9983` **不是缺口** —— ⭐ **逐条拆开看，缺的那 9~15 行全部是 `volume=0`**。
⭐ 根因：`stock_daily_qfq` 由 `baostock` 构建，而**它只出【成交日】** ⇒ **停牌股本就没有 qfq 行**。
⇒ ⭐ 与「`16` 整类不在」**同族**：**是一类【合法不存在】，⛔ 不是「漏了几天」**。
⭐ 三条独立通路 + 双向判据（含反向实测 0 vs 9）：`docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`。
⚠ **反向风险已量**（准则 05/06）：`stock_daily.volume IS NULL` **全表 0 / 12,797,295**
⇒ ⛔ 「加 `volume>0`」**不会**让本闸对「volume 本身缺失」变盲。

| 判据 | `2026-10-14` | `09-23` |
|---|---|---|
| 旧（+排除 `16`） | `6909/6918 = 0.9987` | `6888/6900 = 0.9983` |
| 新（+`volume>0`） | **`6909/6909 = 1.0000`** | **`6887/6887 = 1.0000`** |

⭐ 实测（2026-10-15 00:2x，近 10 日）：**逐日 1.0000 · FAIL 0/10** ⇒ **成交日一行不漏**。
⚠ 灵敏度**未被削**：阈值仍 `0.995` ⇒ 仍**缺 ≥35 行必红**（`6909×0.005 ≈ 34.5`），⛔ 不是恒绿。

## ⚠ 两条限度（照实）

1. ⚠ **`16` 为什么不在 `qfq` 里，我【没找到声明】**（5 个记录面 grep 未命中）
   ⇒ ⭐ 本脚本只能说「**实测如此**」，⛔ **不能说「设计如此」**（见记忆 `work-style-existence-is-not-design`）。
2. ⚠ 它**只比行数**，⛔ **不判内容**——⚠ 行数对而值错，它看不见。
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
# ⭐ 阈值来自上面的实测表（⚠ 常态 0.9978~0.9983；取 0.995 留一点余量）。
THRESHOLD = 0.995
# ⭐ 被整类排除的前缀 —— ⚠ **写在这里而不是散在代码里**（⚠ 将来若查到「为什么」，改这一行）。
EXCLUDE_PREFIXES = ("16",)          # LOF 基金：整类不在 stock_daily_qfq


def check(days: int = 10, threshold: float = THRESHOLD,
          exclude: tuple[str, ...] = EXCLUDE_PREFIXES,
          db: str | None = None) -> list[tuple]:
    """返回 `[(date, hit, tot, ratio, ok)]`（⚠ 只读 `mode=ro`）。

    ⚠ `db`（2026-10-01 加）：**调用者正在用的那个库**，默认 `None` ⇒ 用本模块的 `DB`（生产）。
    ⭐ 为什么要这个参数：`scripts/freshness_sentinel.py` 原来**只传 `conn` 进来**，
      而本函数**自己开一条到生产库的连接** ⇒ ⭐ 于是哨兵的测试
      （`tests/test_freshness_sentinel.py::test_good_sample_is_silent`）给它一个**临时库**，
      它却**绕过那个库读生产** ⇒ 那条「好样本必须静默」的断言**不是密闭的**：
      它会随**生产数据**的覆盖率高低下红/绿，⛔ 抓不到本分支的代码回归。
    ⚠ 生产路径行为**不变**：哨兵传进来的就是它自己打开的那个库路径。
    """
    # ⭐ 2026-10-15（用户逐字裁决「判据加『停牌日不算缺口』」）：
    #   ⚠ 停牌股（`volume=0`）**本就无 qfq 行** —— 源侧 `baostock` 只出【成交日】
    #   ⇒ ⛔ 把它算成「缺行」= 假阴性（情形与下面「`16` 整类不在」**同族**）。
    #   证据三条独立通路 + 双向判据：`docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`。
    #   ⚠ 改动前实测（同域，2026-10-15 00:1x）：每日 `volume=0` 恰 9~15 只（全表 `volume IS NULL = 0`）
    #     ⇒ ⛔ 不会把「volume 本身缺失」静默放过（那正是本行要挡的反向风险）。
    where = ("AND s.volume > 0 " + " ".join("AND s.code NOT LIKE '%s%%'" % p for p in exclude))
    # ⭐ 2026-10-05 性能修复（⚠ 语义【一个字没变】，理由见下）：
    #   ⚠ 旧写法让 SQLite 对 `stock_daily_qfq`（1148 万行）**每次执行现建**一个 code 自动覆盖索引
    #     —— EXPLAIN 实测 `SEARCH q USING AUTOMATIC COVERING INDEX (code=?) LEFT-JOIN`；
    #     `idx_qfq_code` 因对 `code+date` **不覆盖**而被弃用 ⇒ **单次 192.6 s**
    #     （冷启动 226.5 s；days=1 仍 189 s ⇒ 与处理行数无关，就是那个建索引）。
    #     代价挂在两处：SessionStart 的 `check_pending.py`（每轮开工都跑）+ **每次 git commit**
    #     （守卫链里的 `test_deploy_freshness_gate` 会跑整个 `check_pending.py`）。
    #   ⭐ 改法 = **先把 q 预筛成同一下界的窗口**再 LEFT JOIN（`MATERIALIZED` CTE）：
    #     自动索引于是只建在那个**小窗口**上。实测 10 日窗口 ⇒ **0.18 s（原 173.1 s）**，
    #     且**逐行输出与原 SQL 完全相同**（`old10 == new10`，09-30/09-29 = 0.8624 仍照报）。
    #   ⚠ 为什么不用「两条单表计数相减」那个写法（它更快、两端单扫各 0.0x s）：
    #     它会把 hit 的语义从「s 里有多少行在 q 里找到配对」换成「q 里那个日期有多少行」——
    #     ⛔ 只有当 `q ⊆ s` 且 `q` 无重复时两者才相等 ⇒ 会把「q 出现重复行」这类异常
    #     **静默换一个症状**。本写法保留原 LEFT JOIN ⇒ **判据抓什么，一个字没变**。
    #   ⚠ 依赖：`AS MATERIALIZED` 需 SQLite >= 3.35（本机实测 3.45.1）；
    #     `INDEXED BY idx_qfq_date` 若该索引被删会 **fail-loud 报错**，⛔ 不静默降级。
    sql = ("""WITH L AS (SELECT MIN(date) AS lo
                        FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?)),
                  qwin AS MATERIALIZED (
                        SELECT date, code FROM stock_daily_qfq INDEXED BY idx_qfq_date
                        WHERE date >= (SELECT lo FROM L))
              SELECT s.date,
                     SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
                     COUNT(*) tot
              FROM stock_daily s
              LEFT JOIN qwin q ON q.date = s.date AND q.code = s.code
              WHERE s.date >= (SELECT lo FROM L)
              %s
              GROUP BY s.date ORDER BY s.date DESC""" % where)
    c = sqlite3.connect("file:%s?mode=ro" % (db or DB), uri=True)
    try:
        return [(d, h, t, (h / t if t else 0.0), (h / t if t else 0.0) >= threshold)
                for d, h, t in c.execute(sql, (days,))]
    finally:
        c.close()


def _selftest() -> int:
    """⭐ 准则 10：拿【已知会失败】的样本喂一遍，证明这条判据真的会红。

    ⚠ 三格喂靶（⚠ 缺一不可）：
      · **真缺口**（比值 0.90）⇒ ⭐ 必须判 **不 ok**
      · ⭐ **口径被破坏**（比值 0.973 = **不排除 `16`** 时那个数）⇒ ⭐ **必须判 不 ok**
      · **排除 `16` 后的正常日**（0.9978）⇒ ⭐ 必须判 **ok**
        （⚠ 2026-10-15 起新判据下逐日实测 **1.0000**；⛔ 本格**保留 0.9978** —— 它是**较紧**的那个界，
         用它 ⇒ 下面「阈值 ⛔ 不得高于常态」这条**更严**，⛔ 不是过期的数）

    ⚠⚠ **第二格是我第一版写错、被这条自证当场抓到的**：我原来把 0.973 写成「须 ok」，
    而它在 0.995 阈值下必然 FAIL ⇒ ⭐ **矛盾**。根因：⭐ **本脚本【本来就排除了 `16`】**
    ⇒ ⚠ **0.973 这种输入它【产不出来】** ⇒ ⭐ **而「产不出来」正是要验的那件事**：
    ⚠ **一旦「排除 `16`」那个口径被破坏（有人删了 `EXCLUDE_PREFIXES`、或它本身失效），
     比值就会掉到 0.973 ⇒ ⭐ 这条判据会红** ✅ —— ⭐ **所以期望是 FAIL，⛔ 不是 ok。**
    ⚠ 这条同时证明：⭐ **阈值 0.995 对「口径坏掉」这个方向【不恒绿】** ✅
    """
    fails = 0
    for ratio, want_ok, why in ((0.90, False, "真缺口"),
                                (0.973, False, "⚠ 口径被破坏（= 不排除 16 时的常态）"),
                                (0.9978, True, "排除 16 后的正常日")):
        got = ratio >= THRESHOLD
        ok = got == want_ok
        print("  %s [喂靶] 比值 %.4f（%s）⇒ ok=%s（须 %s）"
              % ("✓" if ok else "✗", ratio, why, got, want_ok))
        if not ok:
            fails += 1
    # ⚠ 另一向：**阈值不能低到「什么都过」**（⚠ 那会让它恒绿）。
    if THRESHOLD > 0.973:
        print("  ✓ [喂靶] 阈值 %.3f > 0.973 ⇒ ⚠ 口径坏掉时它【会】红（⛔ 不是恒绿）" % THRESHOLD)
    else:
        fails += 1
        print("  ✗ [喂靶] ⚠ 阈值 %.3f <= 0.973 ⇒ 它**恒绿**（⛔ 什么都抓不到）" % THRESHOLD)
    # ⚠ 第三向：**它也不能高到「常态也红」**（⚠ 那会让它成噪声源 —— 本仓反复吃过那个）。
    # ⚠ 界取【较紧】的那个：旧判据下最紧实测 0.9978（新判据下逐日 1.0000）
    #   ⇒ 用 0.9978 是**更严**的形式，⛔ 不是「抄了过期的数」。
    if THRESHOLD <= 0.9978:
        print("  ✓ [喂靶] 阈值 %.3f <= 常态下界 0.9978（旧判据最紧日）⇒ ⛔ 不会把常态当缺口" % THRESHOLD)
    else:
        fails += 1
        print("  ✗ [喂靶] ⚠ 阈值 %.3f > 常态下界 0.9978 ⇒ 它会**每日常红**" % THRESHOLD)
    print("\nselftest: %d 项不符" % fails)
    return 1 if fails else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--strict", action="store_true", help="有 FAIL 则退出码 1")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    rows = check(days=a.days, threshold=a.threshold)
    bad = [r for r in rows if not r[4]]
    print("=== stock_daily_qfq 行数完整性（⚠ 已排除 %s）===" % (",".join(EXCLUDE_PREFIXES) or "无"))
    for d, h, t, ratio, ok in rows:
        print("  %s %s  %d/%d = %.4f" % ("✅" if ok else "🔴", d, h, t, ratio))
    print("\n阈值 = %.3f · FAIL %d/%d" % (a.threshold, len(bad), len(rows)))
    if bad:
        print("🔴 缺行的日期: %s" % ", ".join(r[0] for r in bad))
        print("   ⚠ 而 `freshness_sentinel` 会报 `lag=0` —— ⭐ **它按 `MAX(date)` 判，看不见行数** ✅")
    return 1 if (bad and a.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
