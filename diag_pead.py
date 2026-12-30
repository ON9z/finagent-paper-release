"""诊断: PEAD(盈余公告后漂移) 数据可行性。

回答三个问题(决定 PEAD 能不能测、要不要先补数据):
  1. report_date 分布: 是报告期(03-31/06-30/09-30/12-31)吗? 有无公告日 ann_date?
  2. eps_diluted 覆盖: 多少股票有 4+ 季度历史(季节性随机游走算预期 EPS 的最低门槛)?
  3. 预期 EPS 来源: 分析师目标价(max_price)能反推隐含预期 EPS 吗? 覆盖率?

关键已知缺口: fundamental_indicators 只有 report_date(报告期), 无 ann_date(公告日)。
当前 _report_avail 用「法定披露截止」(年报→次年4/30) 做点-in-time, 是最保守口径(晚于实际公告),
PEAD 的漂移起点在「实际公告日」, 用截止日会错过早期漂移。

⚠ 2026-09-27 订正 (账本 `45`, 一手读码 + 只读查库复算) —— ⛔ 上面那句【原文保留】, 本段是订正:
  「无 ann_date(公告日)」**字面为真、但【误导】** —— 它暗示「公告日数据不存在」,
  ⭐ **而那个数据存在, 只是列名不同**:
    · `ann_date`  : ⛔ 确实不在列里 (实测 PRAGMA table_info)
    · `pub_date`  : ✅ **在列里** —— 实测 **非空 179,330 / 总行 211,842**, 范围 **2016-04-08 .. 2026-08-31**
    · 且它**已被接线**: `src/agent/factor_backtester.py` 用它做 PIT。
  ⇒ ⭐ **准确说法**: 公告日**信息已就位**(列名 `pub_date`); ⚠ 残项是 **PEAD 重测本身**(未做), ⛔ 不是「先补数据」。
  ⚠ 教训(本仓已记过的形状): **按【字段名】找列 ⇒ 等价列被漏掉 ⇒ 缺口被虚报** ——
    判「缺口」之前要先换词找等价列(本条: `ann_date` → 公告日 → `pub_date`)。
"""
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import sqlite3

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    conn = sqlite3.connect(DB, timeout=120)
    conn.execute("PRAGMA busy_timeout=120000")

    # ── 1. report_date 分布 ──
    print("== 1. report_date 分布(月-日) ==", flush=True)
    df = pd.read_sql_query(
        "SELECT code, report_date, eps_diluted FROM fundamental_indicators "
        "WHERE report_date IS NOT NULL", conn)
    df["md"] = df["report_date"].str[5:10]
    dist = df.groupby("md").size().sort_values(ascending=False)
    print(dist.to_string(), flush=True)

    # ── 2. eps_diluted 覆盖 ──
    print("\n== 2. eps_diluted 覆盖 ==", flush=True)
    total = len(df)
    eps_nn = df["eps_diluted"].notna().sum()
    print(f"  总报告行 {total:,}, eps_diluted 非空 {eps_nn:,} ({eps_nn/total*100:.1f}%)", flush=True)
    # 每 code 有多少个非空 eps 报告期
    qtr = df[df["eps_diluted"].notna()].groupby("code")["report_date"].nunique()
    for k in [1, 4, 8, 12, 16]:
        print(f"  ≥{k:2d} 个季度非空 eps 的 code 数: {(qtr >= k).sum():,} ({(qtr>=k).sum()/qtr.size*100:.0f}%)", flush=True)

    # ── 3. 分析师目标价覆盖率(反推隐含预期 EPS) ──
    print("\n== 3. analyst_rating 目标价覆盖 ==", flush=True)
    ar = pd.read_sql_query(
        "SELECT code, report_date, max_price, min_price, rating_score FROM analyst_rating", conn)
    print(f"  研报总行 {len(ar):,}", flush=True)
    # ⚠ 2026-10-02 修（原写法必崩，见下）：`yr` 必须【先】加到 `ar` 上。
    #   `tp = ar[...]` 取到的是【切片副本】⇒ 之后再写 `ar["yr"]` 时 `tp` 里【没有】这一列
    #   ⇒ 原来的 `tp.groupby("yr")` 必抛 KeyError: 'yr'（实测：§1§2 正常，§3 崩）。
    #   ⭐ 教训形状：**在【切片】之后才给【原表】加列** ⇒ 切片看不到它，而报错点在【用】的那一行、
    #     不是在【加】的那一行（⛔ 错的位置和原因的位置隔了 4 行）。
    ar["yr"] = ar["report_date"].str[:4]
    tp = ar[ar["max_price"].notna() & (ar["max_price"] > 0)]
    print(f"  有目标价(max_price>0) 研报行 {len(tp):,} ({len(tp)/len(ar)*100:.1f}%)", flush=True)
    print(f"  有目标价的 code 数: {tp['code'].nunique():,}", flush=True)
    tpr = tp.groupby("yr")["code"].nunique()
    print("  有目标价 code 数(按年):", flush=True)
    print(tpr.to_string(), flush=True)

    conn.close()
    print("\nDONE", flush=True)


if __name__ == "__main__":
    main()
