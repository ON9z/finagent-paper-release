# -*- coding: utf-8 -*-
"""#104 回补 —— 把 `stock_daily.turnover` 里**伪造的 0** 换成**同源同日的真实值**。

## 背景（写入侧已修，历史未修）
`src/data/sources/sina_client.py`（09-19 修）与 `pipeline.py` 已不再把「拿不到换手率」
写成 `0.0`（改为 `None`）。但**历史行**仍是伪造的 0：2026-09-19 13:1x 实测
`stock_daily.turnover = 0` 共 **64,043** 行，其中 `volume > 0`（⇒ 0 不可能是真值）**63,942** 行。
后果：`build_activity_pool` 的 `turnover > 1%` 把 6,891 只压到 ~94 只。

## 源在哪（**不是**用当前流通股本反推）
| 路线 | 覆盖 63,942 行 | 问题 |
|---|---|---|
| **A. `stock_daily_qfq.turnover` 同 (code,date)** | **63,929 (99.98%)** | 同系统、同日、**已记录**的真值；无 look-ahead |
| B. `stock_daily.volume / stocks.float_shares` | 56,187 (87.7%) | `float_shares` 是**当前快照** ⇒ 拿它算 13 个交易日前的换手率是**隐性未来函数**；且覆盖更差 |

⇒ 取 A。

**A 的判据（不是"看起来像"）**：对**已经正确**的行（`stock_daily.turnover > 0`，即从未被伪造过）
做同 (code,date) 对账 —— 2026-09-19 13:2x 实测 8 个交易日 / **47,677** 行：
**47,613 行与 qfq 完全一致（|Δ| ≤ 1e-6）= 99.866%**，不一致 64 行（0.134%），
最大 |Δ| = 0.0121（= 1.21pp 换手率）。
64 行再用**第三条独立口径** `volume/float_shares` 裁决：支持 `stock_daily` 45 行 / 支持 `qfq` 19 行
⇒ **谁也不绝对权威**，属**源间小差**，不是某一方坏。量级（≤1.2pp）对本回补的目标消费者
（活跃池 `turnover > 1%` 粗筛）无实质影响。
⇒ 结论：**可回补**，但只回补**当前为 0 且 volume>0** 的行，**绝不覆盖已有真实值**。

## 只回补「确实是 0 且应有值」的行
```
命中条件 = turnover = 0 AND volume > 0            -- 63,942 行（0 与"成交了但零换手"矛盾）
  ├─ qfq 同 (code,date) 有非空 turnover           -- 63,929 行 ⇒ **回补**
  ├─ qfq 无值（真的取不到）                        --     13 行 ⇒ 建议置 NULL（--null-residual）
  └─ volume = 0（停牌，0 是**算术正确**的）        --    101 行 ⇒ **不动**
```

## 回滚
`--apply` 先把每个将被改动的 (code,date,旧值) 落到
`<EXCLUDED_DATA_ROOT>/backup/rollback_turnover_<ts>.tsv`（**先写快照再写库**），
并在同一事务内 UPDATE；回滚 = 按该 tsv 逐行 `SET turnover = 旧值`。
`--rollback <tsv>` 即执行回滚（幂等）。

## 影响面（**必须先知道再决定**）
本表 `turnover` 是 `hunter_strategy.build_activity_pool` 的输入（`turnover > 1%`）。
回补后活跃池会**从 ~94 只恢复到设计规模**（`sina_client.py` 注释写「Filter 6000+ stocks」）。
⇒ 这是**行为变更**，不只是数据整洁。

用法:
    python scripts/backfill_turnover_from_qfq.py                # dry-run（默认，只读）
    python scripts/backfill_turnover_from_qfq.py --unit-check   # ★ 量纲硬闸（写库前必跑）
    python scripts/backfill_turnover_from_qfq.py --null-residual  # dry-run 并附置 NULL 方案
    python scripts/backfill_turnover_from_qfq.py --apply        # ★ 写库（需显式授权）
    python scripts/backfill_turnover_from_qfq.py --rollback <tsv>
"""
from __future__ import annotations

import argparse
import csv
import math
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
BACKUP_DIR = Path("<EXCLUDED_DATA_ROOT>/backup")

TARGET_WHERE = "s.turnover = 0 AND COALESCE(s.volume, 0) > 0"

FILL_SQL = """
SELECT s.code, s.date, s.turnover AS old_turnover, q.turnover AS new_turnover
FROM _z s
JOIN stock_daily_qfq q ON q.code = s.code AND q.date = s.date
WHERE s.turnover = 0 AND COALESCE(s.volume, 0) > 0 AND q.turnover IS NOT NULL
"""

RESIDUAL_SQL = """
SELECT s.code, s.date FROM _z s
WHERE COALESCE(s.volume, 0) > 0
  AND NOT EXISTS (SELECT 1 FROM stock_daily_qfq q
                  WHERE q.code = s.code AND q.date = s.date AND q.turnover IS NOT NULL)
"""
# ⚠ `RESIDUAL_SQL` **已不再使用**（留在原处当反例，见 `_plan` 的注释）：
#   同一语义的 `NOT EXISTS` 相关子查询实测 >110s 出不来，现改用 Python 集合差（0.0s）。
#   ⚠ 更要紧的是：**`_z` 里同时有 `turnover=0` 与 `turnover IS NULL` 两类行**，
#   凡是基于 `_z` 的查询都**必须显式带上 `s.turnover = 0`** ——
#   第一版 `FILL_SQL` 漏了这个条件，dry-run 立刻报出
#   `回补 64,650 (104.33% of 目标)` 这种**子项大于父项**的荒谬数（dry-run 的价值就在这）。


def _plan(conn: sqlite3.Connection, since: str = ""):
    """→ (可回补行 list[(code,date,old,new)], 无源残余行 list[(code,date)], 统计 dict)

    ⚠ 先把「0 或 NULL」的行物化进**临时表** `_z` 再算 —— 直查
    `WHERE turnover = 0` 要全表扫 1,155 万行且**每问一次扫一次**。
    物化一次后所有统计与 join 都只跑窗口内那几十万行。

    ⚠ `since`（YYYY-MM-DD，可选）：库被别的进程占着时全表扫会慢到分钟级
    （实测被 timeout 杀掉三次）。给了 `since` 就走 `ix_stock_daily_date`，
    代价是**只报窗口内的数** —— 打印时会**明写窗口**，不把窗口数说成全量数
    （见 work-style-silent-drop-confident-total 第 3 条「措辞降级」）。
    """
    win = f" AND date >= '{since}'" if since else ""
    conn.execute("CREATE TEMP TABLE _z AS "
                 "SELECT code, date, volume, turnover FROM stock_daily "
                 f"WHERE (turnover = 0 OR turnover IS NULL){win}")

    # ── 取源：**逐行点查**，不写 JOIN ────────────────────────────────────────
    # ⚠ 这里刻意**不用** JOIN。实测同一件事的 JOIN 版本被查询计划器翻来覆去地选错：
    #   · 没给 `_z` 建索引 → `SCAN q`（1,144 万行）× 线性扫 `_z` ⇒ >110s
    #   · 建了索引、但 FILL_SQL 里一加 `s.turnover = 0` 谓词 → 计划**翻转**成
    #     `SCAN s` + `SEARCH q USING INDEX idx_qfq_code (code=?)`（只按 code 不含 date）
    #     ⇒ 6.5 万 × ~1,600 行/代码 ≈ 1 亿次行访问 ⇒ 又 >110s
    #   两次都是 timeout 杀掉（EXIT=124），**改谓词就换计划**太脆。
    #   `stock_daily_qfq` 有 (code,date) 的唯一索引 ⇒ **点查是确定性的 O(log n)**，
    #   不给计划器任何发挥空间。6.5 万次点查实测秒级。
    # ⚠ **两个游标**：同一个 sqlite3 游标上套一层查询会**重置外层迭代** ——
    #  第一版共用 `cur` 时外层 `for` 只跑出 1 行（dry-run 报 `回补 1 / 目标 61,969`，
    #  子项被悄悄截断成 0.00%，而不是报错）。这种「静默少算」必须靠**内外游标分离**根治。
    outer, inner = conn.cursor(), conn.cursor()
    # ⚠ `turnover > 0` 而**不是** `IS NOT NULL`：源里还有 **751** 行 `turnover = 0.0`
    #   （例 `000018 2019-11-25`）。把它们算成"可回补"是**虚报** —— 0 → 0 是**空操作**，
    #   真相仍未知。实测 2026-09-19 13:5x：`IS NOT NULL` 得 63,929，`> 0` 得 **63,178**，
    #   差 751 行。判据：**"源有值"必须是"有非零值"** —— 否则多出来的 751 会让
    #   「回补后 turnover=0 剩余」的自检对不上，并让成绩虚高 1.2%。
    q_one = ("SELECT turnover FROM stock_daily_qfq "
             "WHERE code = ? AND date = ? AND turnover IS NOT NULL AND turnover > 0")
    # 只为那 764 行残余多跑一次**无过滤**点查，好把「源是 0」与「源缺行/NULL」分开 ——
    # 二者都不可回补，但**成因不同**，报告里不能混成一句。
    q_raw = "SELECT turnover FROM stock_daily_qfq WHERE code = ? AND date = ?"
    fill: list[tuple] = []
    residual: list[tuple] = []
    for code, d, vol, old in outer.execute(
            "SELECT code, date, volume, turnover FROM _z "
            "WHERE turnover = 0 AND COALESCE(volume, 0) > 0"):
        got = inner.execute(q_one, (code, d)).fetchone()
        if got is None:
            raw = inner.execute(q_raw, (code, d)).fetchone()
            residual.append((code, d, "src_zero" if (raw and raw[0] == 0) else "src_missing"))
        else:
            fill.append((code, d, old, got[0]))

    st = conn.execute(
        "SELECT COUNT(*), "
        "SUM(CASE WHEN turnover = 0 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN turnover = 0 AND COALESCE(volume,0) > 0 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN turnover = 0 AND COALESCE(volume,0) = 0 THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN turnover IS NULL THEN 1 ELSE 0 END) FROM _z").fetchone()
    # 分类完备：目标行 = fill(源非零) + residual(源为 0 或 源缺行/NULL)
    src_zero = sum(1 for r in residual if r[2] == "src_zero")
    src_missing = len(residual) - src_zero
    stats = {
        "window": since or "(全表)",
        "zeros_total": st[1], "zeros_vol_gt0": st[2],
        "zeros_vol_eq0_untouched": st[3], "nulls_untouched": st[4],
        "fillable": len(fill), "residual": len(residual),
        "src_zero": src_zero, "src_missing": src_missing,
    }
    return fill, residual, stats


def classify(conn: sqlite3.Connection, fill: list[tuple]):
    """→ (ok行, unit混淆行, drift样例, unknown数, {code: [比值...]})

    见 `unit_check` docstring 的四分类。
    """
    outer, inner = conn.cursor(), conn.cursor()
    q_vol = "SELECT volume FROM stock_daily WHERE code = ? AND date = ?"
    q_fs = "SELECT float_shares FROM stocks WHERE code = ?"
    ok, unit_rows, drift_rows = [], [], []
    drift_n = 0
    unknown_n = 0
    ratio_by_code: dict[str, list] = {}
    for code, d, old, new in fill:
        fs = inner.execute(q_fs, (code,)).fetchone()
        vol = inner.execute(q_vol, (code, d)).fetchone()
        fs = fs[0] if fs else None
        vol = vol[0] if vol else None
        if not fs or not vol or new is None:
            unknown_n += 1
            continue
        calc = vol / fs
        if calc <= 0:
            unknown_n += 1
            continue
        ratio = new / calc
        if abs(ratio - 1) <= 0.05:
            ok.append((code, d, old, new))
            continue
        k = math.log10(ratio) if ratio > 0 else 0.0
        if abs(k - round(k)) <= 0.05 and round(k) != 0:
            unit_rows.append((code, d, new, round(calc, 4), round(ratio, 3)))
        else:
            drift_n += 1
            ratio_by_code.setdefault(code, []).append(round(ratio, 2))
            if len(drift_rows) < 8:      # ⚠ 只留样例：不设上限会把 500+ 行全打出来
                drift_rows.append((code, d, new, round(calc, 4), round(ratio, 2)))
    return ok, unit_rows, drift_rows, drift_n, unknown_n, ratio_by_code


def unit_check(conn: sqlite3.Connection, since: str = "") -> int:
    """**写库前的量纲硬闸**：把 `stock_daily_qfq.turnover` 逐行对着
    `volume / stocks.float_shares` 验一遍。

    为什么要它：`stock_daily_qfq.turnover` 的**量纲不纯**。2026-09-19 13:4x 抽查
    `stock_daily_qfq` 的最大值发现 `600460 2024-08-01 turnover=7.56`，而
    `volume/float_shares = 0.0756` —— **正好差 100 倍**（那一行是按「百分数」存的，
    而全表惯例是「分数」，如 `000001` 的 0.0044 = 0.44%）。
    全表 `turnover > 1`（按分数即 >100%）有 **1,667** 行，几乎全是 ETF。
    ⇒ 若这类行落进回补集合，写进去就是**放大 100 倍**的换手率
    （活跃池 `turnover > 1%` 会被灌满）。撞 `finagent-unit-scale-hardgate`：
    **改单位/搬数值前必须先验量纲、且要验在「将被写入的那批行」上**，不能只抽查全表。

    判据（**分成两类，不能混**）：
      ① `frac`  ：比值 ≈ 1（|Δ| ≤ 5%）⇒ 量纲对得上
      ② `unit`  ：比值 ≈ 10^k（k≠0）⇒ **量纲混淆**（分数 vs 百分数）⇒ ❌ **禁止写库**
      ③ `drift` ：比值既不是 1 也不是 10 的幂（如 1.3 / 3.0）⇒ **不是量纲问题**，
         而是 `float_shares` 是**当前快照**、与「当日真实流通股本」不同 ⇒ 这正是
         路线 B（用当前股本反推历史）**自身的 PIT 缺陷**，构成**反对 B、支持 A** 的证据。
         判据：若同一 code 的比值在多个日期上**几乎恒定**（如 301575 = 3.0 × 5 天）
         ⇒ 是股本变动（恒定倍数），不是随机噪声。
      ④ `unknown`：拿不到 `float_shares`（多为 ETF）⇒ 只是**没验**，不是验过了。

    ⇒ 只有 ② `unit` 会 rc=1 阻断；③ 报事实不阻断（它的名字就叫「对照组暴露的是 B 的缺陷」）。
    """
    fill, residual, st = _plan(conn, since)
    ok, unit_rows, drift_rows, drift_n, unknown_n, ratio_by_code = classify(conn, fill)
    buckets = {"frac": len(ok), "unit(10^k)": len(unit_rows),
               "drift": drift_n, "unknown": unknown_n}
    print("=" * 78)
    print("量纲硬闸 —— 回补集合逐行对账 `volume / stocks.float_shares`")
    print(f"时刻 {datetime.now():%Y-%m-%d %H:%M:%S} · 窗口 {st['window']} · 回补集合 {len(fill):,} 行")
    print("=" * 78)
    for k in ("frac", "unit(10^k)", "drift", "unknown"):
        print(f"  {k:<12}: {buckets[k]:>7,}  ({buckets[k]/max(len(fill),1):.2%})")
    if unit_rows:
        print("  ❌ **量纲混淆**样例 (code, date, qfq值, volume/float_shares, 比值):")
        for w in unit_rows:
            print(f"      {w}")
    if drift_rows:
        print("  ⚠ `drift` 样例（**不是量纲问题**，是当前 float_shares 与当日不同）:")
        for w in drift_rows:
            print(f"      {w}")
        # 恒定倍数 ⇒ 股本变动；随机 ⇒ 才需要担心
        const = [c for c, rs in ratio_by_code.items() if len(rs) >= 3 and max(rs) - min(rs) <= 0.05]
        print(f"  ⚠ drift 涉及 {len(ratio_by_code):,} 个 code，其中 {len(const):,} 个"
              f"在 ≥3 个日期上**比值恒定**（⇒ 股本变动，非随机噪声）")
    if buckets["unknown"]:
        print(f"  ⚠ {buckets['unknown']:,} 行**无 float_shares 可比**（多为 ETF）"
              f" ⇒ 这批**只是没验**，不是验过了")
    if buckets["unit(10^k)"]:
        print(f"  ❌ {buckets['unit(10^k)']} 行疑似量纲混淆 ⇒ **默认禁止写库**")
        print(f"     处理办法：`--apply --drop-unit-exceptions` 会把这 {buckets['unit(10^k)']} 行"
              f"**从回补集合里剔除**（它们保持 0 不动），其余 {buckets['frac']:,} 行照写。")
        print("     ⚠ 剔除是**具名**的（上面逐行列了 code/date），不是静默丢弃。")
        return 1
    print("  ✅ 无一行是 `10^k` 量纲混淆 ⇒ 量纲硬闸通过（与 `screening.py` 的「分数」约定一致）")
    return 0


def dry_run(conn: sqlite3.Connection, show_residual: bool, since: str = "") -> int:
    t0 = time.time()
    fill, residual, st = _plan(conn, since)
    print("=" * 78)
    print("DRY-RUN（只读，未写库）—— #104 `stock_daily.turnover` 回补计划")
    print(f"时刻 {datetime.now():%Y-%m-%d %H:%M:%S} · 库 {DB} · 耗时 {time.time()-t0:.1f}s")
    print(f"⚠ 统计窗口: {st['window']}"
          + ("  ← **不是全量数**，只是该窗口内的数" if since else ""))
    print("=" * 78)
    print(f"  turnover = 0（窗口内）                    : {st['zeros_total']:>7,}")
    print(f"    ├─ volume > 0（**伪造**，本次目标）    : {st['zeros_vol_gt0']:>7,}")
    print(f"    │    ├─ qfq 有**非零**真值 ⇒ **回补**  : {st['fillable']:>7,}"
          f"  ({st['fillable']/max(st['zeros_vol_gt0'],1):.2%} of 目标)")
    print(f"    │    └─ 不可回补                        : {st['residual']:>7,}"
          f"  （源也是 0 的 {st['src_zero']:,} 行 = 0→0 **空操作**;"
          f" 源缺行/NULL 的 {st['src_missing']:,} 行）⇒ 建议置 NULL")
    print(f"    └─ volume = 0（停牌；0 是**对的**）    : {st['zeros_vol_eq0_untouched']:>7,}"
          f"  ⇒ 不动")
    print(f"  turnover IS NULL（本来就未知）           : {st['nulls_untouched']:>7,}  ⇒ 不动")
    print()
    if st["fillable"]:
        print(f"  回补样例（前 5 行）: code / date / 旧 0.0 -> 新值")
        for code, d, old, new in fill[:5]:
            print(f"      {code} {d}  {old} -> {new}")
        print(f"  新值分布: min={min(r[3] for r in fill):.4f} "
              f"max={max(r[3] for r in fill):.4f} "
              f"中位≈{sorted(r[3] for r in fill)[len(fill)//2]:.4f}")
        n_gt1 = sum(1 for r in fill if r[3] > 0.01)
        print(f"  ⚠ 其中 **{n_gt1:,}** 行新值 > 1% ⇒ `build_activity_pool` 的 "
              f"`turnover > 1%` 会**开始纳入它们**（行为变更）")
    print()
    print("  SQL（回补）:")
    print("      UPDATE stock_daily SET turnover = (SELECT q.turnover FROM stock_daily_qfq q"
          " WHERE q.code=stock_daily.code AND q.date=stock_daily.date)")
    print(f"      WHERE {TARGET_WHERE.replace('s.', '')}"
          " AND EXISTS (SELECT 1 FROM stock_daily_qfq q WHERE q.code=stock_daily.code"
          " AND q.date=stock_daily.date AND q.turnover IS NOT NULL);")
    print()
    print("  回滚: `--apply` 先把 (code,date,旧值) 落"
          f" `{BACKUP_DIR}/rollback_turnover_<ts>.tsv`，再在同一事务内 UPDATE；")
    print("        `--rollback <tsv>` 按该表逐行恢复。**先快照后写**，顺序不可颠倒。")
    if show_residual and st["residual"]:
        print()
        print(f"  `--null-residual` 会把这 {st['residual']} 行置 NULL（0 是伪造的，真相未知 ⇒ NULL 更诚实）:")
        for code, d, why in residual[:10]:
            print(f"      {code} {d}  ({why})")
    print()
    print("  ⛔ 本次**未写库**（dry-run）。写库需 `--apply` 且需显式授权。")
    return 0


def apply(conn: sqlite3.Connection, null_residual: bool, drop_units: bool = False) -> int:
    fill_all, residual, st = _plan(conn)
    ok, unit_rows, _drift, _dn, _unk, _r = classify(conn, fill_all)
    if unit_rows and not drop_units:
        print(f"[FAIL-LOUD] 量纲硬闸未过：{len(unit_rows)} 行疑似 `10^k` 混淆。"
              f"先跑 `--unit-check` 看明细；确认后加 `--drop-unit-exceptions` 剔除它们。",
              file=sys.stderr)
        return 2
    if unit_rows:
        print(f"  ⚠ 按 `--drop-unit-exceptions` 剔除 {len(unit_rows)} 行（保持 0，不动）：")
        for w in unit_rows[:20]:
            print(f"      {w}")
    fill = ok if unit_rows else fill_all
    print(f"  量纲硬闸: 写入集合 {len(fill):,} 行（原始候选 {len(fill_all):,}）")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    snap = BACKUP_DIR / f"rollback_turnover_{ts}.tsv"
    with snap.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["code", "date", "old_turnover"])
        w.writerows([[c, d, o] for c, d, o, _ in fill])
    print(f"  快照已写: {snap}  ({len(fill)} 行)")

    cur = conn.cursor()
    cur.execute("BEGIN")
    n = 0
    for code, d, _old, new in fill:
        cur.execute("UPDATE stock_daily SET turnover = ? WHERE code = ? AND date = ? "
                    "AND turnover = 0", (new, code, d))
        n += cur.rowcount
    if null_residual and residual:
        for code, d, _why in residual:
            cur.execute("UPDATE stock_daily SET turnover = NULL WHERE code = ? AND date = ? "
                        "AND turnover = 0", (code, d))
    conn.commit()
    left = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE turnover = 0").fetchone()[0]
    print(f"  已更新 {n} 行；回补后 turnover=0 剩余 {left}（预期 "
          f"{st['zeros_total'] - n}）")
    print(f"  回滚: python scripts/backfill_turnover_from_qfq.py --rollback {snap}")
    return 0 if n == st["fillable"] else 1


def rollback(conn: sqlite3.Connection, snap: str) -> int:
    rows = list(csv.DictReader(Path(snap).open(encoding="utf-8"), delimiter="\t"))
    cur = conn.cursor()
    cur.execute("BEGIN")
    for r in rows:
        cur.execute("UPDATE stock_daily SET turnover = ? WHERE code = ? AND date = ?",
                    (float(r["old_turnover"]), r["code"], r["date"]))
    conn.commit()
    print(f"  已按 {snap} 恢复 {len(rows)} 行")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="★ 真的写库（默认只 dry-run）")
    ap.add_argument("--null-residual", action="store_true",
                    help="把取不到源的行置 NULL（0 是伪造的，真相未知）")
    ap.add_argument("--drop-unit-exceptions", action="store_true",
                    help="把疑似量纲混淆的行**剔除**出写入集合（默认拒绝写库）")
    ap.add_argument("--rollback", default="", help="按给定 tsv 回滚")
    ap.add_argument("--since", default="", help="只统计 >= 该日期的行（YYYY-MM-DD；库忙时用）")
    ap.add_argument("--unit-check", action="store_true",
                    help="★ 量纲硬闸：逐行对账 volume/float_shares（写库前必跑）")
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()

    if not Path(a.db).exists():
        print(f"[FAIL-LOUD] 数据库不存在: {a.db}", file=sys.stderr)
        return 2
    conn = sqlite3.connect(a.db) if (a.apply or a.rollback) else sqlite3.connect(
        f"file:{a.db}?mode=ro", uri=True)
    if a.rollback:
        return rollback(conn, a.rollback)
    if a.unit_check:
        return unit_check(conn, a.since)
    if a.apply:
        if a.since:
            # 写库**拒绝**带窗口 —— 半量回补会把「还有多少伪 0」这件事搅浑。
            print("[FAIL-LOUD] `--since` 只用于 dry-run；写库必须全量。", file=sys.stderr)
            return 2
        return apply(conn, a.null_residual, a.drop_unit_exceptions)
    return dry_run(conn, a.null_residual, a.since)


if __name__ == "__main__":
    sys.exit(main())
