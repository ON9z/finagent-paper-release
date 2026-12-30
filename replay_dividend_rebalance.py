"""红利低波底仓换股纪律重放 — 09-03 用历史月末 select() + 换股纪律, 量换手率/双重换手/硬触发。

目的: 不等一个月的影子跑, 直接用历史重放验证换股纪律是否合理:
  - 换手率是否落在 50-150%/年 区间(太高=churn, 太低=该换不换)。
  - 保护期是否挡住「双重换手」(硬触发换入 → 下季度又被排名淘汰)。
  - 硬触发是否漏掉(持有期间漂移出质量线/排雷/ST)。

方法: 逐历史月末 select() → 与上期篮子对比(分差阈值 SWAP_GAP + 保护期 PROTECT_MONTHS)。
季度主调仓(1/4/7/10月)走 rebalance_advice(分差+保护期); 非季度月只走 hard_trigger_scan(安全换)。

⚠ 局限(诚实标注): stocks 表是当前快照(is_st/行业/delist_date), 非 point-in-time → 历史重放有
幸存者偏差(当前 ST/已退市股被错误排除, 会略低估换手)。但换手率主要由股息率/波动率的月度波动驱动
(点-in-time, 来自 daily_basic_monthly + qfq), 偏差有限。

用法: python replay_dividend_rebalance.py [--start 2022-01-01] [--end 2026-08-31]
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.dividend_lowvol_selector import (
    select, rebalance_advice, hard_trigger_scan, _merge_added, _protected, SWAP_GAP, PROTECT_MONTHS,
)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
QUARTER_MONTHS = {1, 4, 7, 10}


def month_ends(start: str, end: str) -> list[str]:
    # ⚠ daily_basic_monthly.trade_date 是 ISO 'YYYY-MM-DD'(带横线), 非 YYYYMMDD。
    # 旧版 start.replace('-','') 把 '2022-01-01' 变 '20220101' 再跟 ISO 列比 → 只命中 2026 年、
    # 且 to_iso 二次切片出 '2026--0-1-30' 垃圾日期 → select() 全部「无数据」。已修: 直接传 ISO。
    c = sqlite3.connect(DB)
    rows = c.execute(
        "SELECT DISTINCT trade_date FROM daily_basic_monthly "
        "WHERE trade_date>=? AND trade_date<=? ORDER BY trade_date",
        (start, end)).fetchall()
    c.close()
    return [r[0] for r in rows]


def to_iso(d: str) -> str:
    # trade_date 已是 ISO 'YYYY-MM-DD', 无需再切片转换。
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--end", default="2026-08-31")
    args = ap.parse_args()
    months = month_ends(args.start, args.end)
    print(f"[重放] {len(months)} 个月末 ({to_iso(months[0])} ~ {to_iso(months[-1])}), "
          f"SWAP_GAP={SWAP_GAP}σ, PROTECT_MONTHS={PROTECT_MONTHS}月", flush=True)

    prev = None
    n_quarter = n_swap = n_nochurn = n_hard = n_double = 0
    qtr_swaps = []  # 每季度换手数
    for i, d in enumerate(months):
        asof = to_iso(d)
        print(f"  [{i+1}/{len(months)}] {asof} ...", flush=True)
        res = select(asof=asof, weighting="equal")
        if "error" in res:
            print(f"  {asof}: {res['error']}", flush=True)
            continue
        if prev is not None:
            _merge_added(prev, res)
            old_holdings = [h for mkt in ("沪", "深") for h in prev.get(mkt, [])]
            hard = hard_trigger_scan(old_holdings, asof)
            hard_codes = {t["code"] for t in hard}
            n_hard += len(hard)
            month = int(d[5:7])  # ISO 'YYYY-MM-DD': 月在第5-6位; 旧 d[4:6] 取到 '-0'→0, 季度调仓永不触发
            if month in QUARTER_MONTHS:
                adv = rebalance_advice(prev, res, hard_codes, asof)
                n_quarter += 1
                for p in adv["换股对"]:
                    if p["决定"].startswith("换"):
                        n_swap += 1
                        # 双重换手检测: 被换出的股若仍在保护期内, 说明保护期没挡住
                        out_code = p["出"][:6]
                        out_holding = next((h for h in old_holdings if h["code"] == out_code), None)
                        if out_holding and _protected(out_holding, asof):
                            n_double += 1
                    else:
                        n_nochurn += 1
                qtr_swaps.append(n_swap)  # 累计(用于趋势观察)
            # 非季度月的硬触发不在此计数(n_hard 已累计), 硬触发换股也走换手但属安全类
        prev = res

    n_qtr_swaps = n_swap  # 季度分差驱动的换手
    turnover_annual = n_swap / max(n_quarter, 1) * 4 / 8  # 每季度均换手 ×4季 /8只
    print(f"\n== 换股纪律重放结果 ==")
    print(f"  季度调仓期数: {n_quarter}")
    print(f"  分差驱动换手: {n_swap} 次 (免churn {n_nochurn} 次)")
    print(f"  季度均换手: {n_swap/max(n_quarter,1):.2f} 只/季 | 年化换手率: {turnover_annual:.0%}/年")
    print(f"  硬触发次数: {n_hard} | 双重换手(保护期未挡住): {n_double}")
    verdict = "合理(50-150%)" if 0.5 <= turnover_annual <= 1.5 else "偏离(过高churn/过低钝化)"
    print(f"  换手率判定: {verdict}")


if __name__ == "__main__":
    main()
