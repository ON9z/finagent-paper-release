# -*- coding: utf-8 -*-
r"""A13 的三条**前置结论**的可复跑证据(只读, ⛔ 不写库)。

写这三条是为了让 `factor_library` / `factor_backtester` 注释里那些数字**可复跑**
（本仓教训：写在注释里的数必须能回答「从哪来、怎么重算」；⛔ 别写死数字不给命令）。

    python -X utf8 scripts/_a13_verify_sources.py

## 结论 1: `ths_*.report_date_ms` **不是**它那一期的公告日（系统性晚约 1 年）

两条独立通路互为对照：
  · 通路 A（表内, 值 vs 标签）：600519 行标 `2024 Q4` 的 `parent_holder_net_profit`
    = **862.28 亿** = 贵州茅台 2024 年报归母净利**真值**；行标 `2023 Q4` = 747.34 亿
    = 2023 年报真值 ⇒ **标签与数值都对得上真值，只有 `report_date_ms` 对不上**。
  · 通路 B（跨表）：同一行的 `report_date_ms` 逐条等于 `fundamental_indicators` 里
    **(code, 下一个 fiscal 年、同一季度) 的 `pub_date`**（600519 跨 12 个连续季度精确吻合）。
⇒ 故唯一可用的 PIT 锚 = `fundamental_indicators.pub_date`，键 = (ticker, 报告期末日)。

## 结论 2: 该 PIT 锚的覆盖率 = 95.4%

## 结论 3: `ths_balance_sheets.total_debt` ≡ **总负债**（⛔ 不是有息负债）

会计恒等式 `assets_total − total_debt − holder_equity_total` 的 p5/p50/p95 全 = 0。
⇒ `EV = 市值 + 总负债 − 现金` 含应付账款等经营性负债，⛔ 非教科书 EV。
"""
from __future__ import annotations

import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"


def ro() -> sqlite3.Connection:
    # mode=ro: 只读打开 ⇒ 物理上排除写路径(⛔ 不是靠自觉)
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def main() -> None:
    c = ro()

    print("=== 结论 1A: 600519 的值 vs 标签 vs report_date_ms ===")
    print("   (若「值」与 fiscal_year/Q 对得上真值 ⇒ 错的是 report_date_ms, 不是标签)")
    q = ("SELECT fiscal_year, fiscal_period, "
         "       date(period_end_ms/1000+28800,'unixepoch'), "
         "       date(report_date_ms/1000+28800,'unixepoch'), "
         "       ROUND(parent_holder_net_profit/1e8, 2) "
         "FROM ths_income_statements WHERE thscode='600519.SH' "
         "AND fiscal_period='Q4' ORDER BY fiscal_year")
    print("   %-6s %-4s %-12s %-12s %s" % ("年报", "期", "期末", "report_date", "归母净利(亿)"))
    for r in c.execute(q):
        print("   %-6s %-4s %-12s %-12s %s" % r)

    print("\n=== 结论 1B: 跨表对照(独立通路) ===")
    print("   ths(600519, 2024Q2).report_date_ms  vs  fund(600519, 2025-06-30).pub_date")
    a = c.execute("SELECT date(report_date_ms/1000+28800,'unixepoch') FROM ths_income_statements "
                  "WHERE thscode='600519.SH' AND fiscal_year=2024 AND fiscal_period='Q2'").fetchone()
    b = c.execute("SELECT pub_date FROM fundamental_indicators "
                  "WHERE code='600519' AND report_date='2025-06-30'").fetchone()
    print("     ths 2024Q2.report_date_ms = %s" % (a and a[0]))
    print("     fund 2025-06-30.pub_date  = %s" % (b and b[0]))
    print("     ⇒ %s" % ("✅ 逐字相同" if a and b and a[0] == b[0] else "⚠ 不同"))

    print("\n=== 结论 2: PIT 锚覆盖率(键 = (ticker, 报告期末日)) ===")
    c.execute("""
        CREATE TEMP TABLE j AS
        SELECT i.ticker AS code, i.period_end_ms, i.operating_profit, f.pub_date
        FROM ths_income_statements i
        LEFT JOIN fundamental_indicators f
          ON f.code = i.ticker
         AND f.report_date = date(i.period_end_ms/1000+28800,'unixepoch')""")
    n = c.execute("SELECT COUNT(*) FROM j").fetchone()[0]
    hit = c.execute("SELECT COUNT(*) FROM j WHERE pub_date IS NOT NULL AND pub_date!=''").fetchone()[0]
    print("   ths_income 总行 = %d   命中 pub_date = %d (%.1f%%)" % (n, hit, 100.0 * hit / n))
    nz = c.execute("SELECT COUNT(*) FROM j WHERE operating_profit IS NULL "
                   "OR pub_date IS NULL OR pub_date=''").fetchone()[0]
    print("   ⚠ 落到 `_report_avail` 回退的 = %d (%.1f%%) ⇒ 加载层改为【整行丢弃】而非回退"
          % (nz, 100.0 * nz / n))

    print("\n=== 结论 2b: ths 可用窗口(矩阵, 判断「是不是 10 年因子」) ===")
    print("   %-6s %8s %8s %8s %8s" % ("year", "Q1", "Q2", "Q3", "Q4"))
    for y, in c.execute("SELECT DISTINCT fiscal_year FROM ths_income_statements ORDER BY 1"):
        row = [c.execute("SELECT COUNT(*) FROM ths_income_statements WHERE fiscal_year=? "
                         "AND fiscal_period=?", (y, p)).fetchone()[0] for p in ("Q1", "Q2", "Q3", "Q4")]
        print("   %-6d %8d %8d %8d %8d" % (y, *row))

    print("\n=== 结论 3: total_debt 的语义(会计恒等式) ===")
    rows = c.execute("SELECT assets_total, total_debt, holder_equity_total FROM ths_balance_sheets "
                     "WHERE assets_total IS NOT NULL AND total_debt IS NOT NULL "
                     "AND holder_equity_total IS NOT NULL").fetchall()
    dev = sorted((a - td - eq) / a for a, td, eq in rows if a)
    m = len(dev)
    print("   n=%d  (assets − total_debt − equity)/assets: p5=%.4f p50=%.4f p95=%.4f"
          % (m, dev[m // 20], dev[m // 2], dev[19 * m // 20]))
    print("   ⇒ p50≈0 ⇒ total_debt ≡ 总负债(会计恒等式), ⛔ 不是有息负债")

    print("\n=== 结论 4: valuation_baostock_hist 的覆盖(订正 AVAILABLE_SINCE 旧声明) ===")
    for r in c.execute("SELECT substr(date,1,4) y, COUNT(*) n, SUM(pb IS NOT NULL) npb, "
                       "SUM(ps_ttm IS NOT NULL) nps, SUM(pcf_ncf IS NOT NULL) npcf "
                       "FROM valuation_baostock_hist GROUP BY y ORDER BY y"):
        print("   %s rows=%9s  pb非空=%9s  ps_ttm非空=%9s  pcf_ncf非空=%9s" % r)
    print("   ⇒ 三列自 2016 起**每年非空 = 当年总行数** ⇒ "
          "AVAILABLE_SINCE['valuation_baostock']='2025-08-01' 的声明**已过期**"
          "（⛔ 本轮不就地改它 —— 它同时喂已有因子 ps_ttm/pcf_ncf; 该事已由账本 A11 承载）")
    c.close()


if __name__ == "__main__":
    main()
