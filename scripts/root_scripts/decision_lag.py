"""决策滞后成本量化 — 量出「用昨日收盘信息决策、在(次日)早盘成交」到底亏多少钱。

背景: 两账户的成交价是「次日早盘 09:30-09:35 附近 + 滑点」, 而决策锚点是
前一交易日的收盘(当天盘中/收盘信息)。这段「决策 → 成交」之间的价格差,
就是大鳄收割 / 隔夜跳空 / 追涨杀跌的实际成本。

口径:
  买入滞后成本 = (实际成交价 - 前收盘) × 数量   (正 = 买贵了, 追涨/被收割)
  卖出滞后成本 = (前收盘 - 实际成交价) × 数量   (正 = 卖便宜了, 杀跌)
  前收盘 = 成交日前一交易日 stock_daily.close (不看 pre_close, 避免复权口径问题)

输出: 每账户 BUY/SELL 的笔数、平均价差%、总成本¥、占总资金%。

用法:
    python decision_lag.py            # 全量
    python decision_lag.py --recent 30   # 只看最近 30 笔
"""

import sys
import sqlite3
from collections import defaultdict

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CAPITAL = {1: 50_000, 2: 500_000}  # portfolio_id -> 本金


def load_close_map(conn):
    """code -> 有序 [(date, close)] 仅 close>0, 用于查「成交日前一收盘」."""
    m = defaultdict(list)
    for code, date, close in conn.execute(
            "SELECT code, date, close FROM stock_daily WHERE close>0 ORDER BY code, date"):
        m[code].append((date, close))
    return {k: v for k, v in m.items()}


def prev_close(series, fill_date):
    """series 按日期升序; 返回日期 < fill_date 的最近一条 close."""
    import bisect
    dates = [d for d, _ in series]
    i = bisect.bisect_left(dates, fill_date) - 1
    if i < 0:
        return None
    return series[i][1]


def main(recent=None):
    conn = sqlite3.connect(DB, timeout=30)
    close_map = load_close_map(conn)

    rows = conn.execute(
        "SELECT id, portfolio_id, symbol, direction, quantity, price, executed_at "
        "FROM sim_trades ORDER BY id").fetchall()
    if recent:
        rows = rows[-recent:]
    conn.close()

    # 每账户聚合: dir -> [gap_cost, abs_cost, count, no_data, detail_gaps]
    agg = defaultdict(lambda: {"BUY": [0.0, 0.0, 0, 0, []],
                               "SELL": [0.0, 0.0, 0, 0, []]})

    for tid, pf, sym, direction, qty, price, executed_at in rows:
        if direction not in ("BUY", "SELL"):
            continue
        fill_date = (executed_at or "")[:10]
        series = close_map.get(sym)
        pc = prev_close(series, fill_date) if series else None
        if not pc or price is None or qty is None:
            agg[pf][direction][3] += 1
            continue
        if direction == "BUY":
            gap = (price - pc) / pc          # 正 = 买贵
            cost = (price - pc) * qty
        else:
            gap = (pc - price) / pc          # 正 = 卖便宜
            cost = (pc - price) * qty
        agg[pf][direction][0] += cost
        agg[pf][direction][1] += abs(cost)
        agg[pf][direction][2] += 1
        agg[pf][direction][4].append((sym, fill_date, round(gap * 100, 2)))

    # 汇总输出
    lines = []
    lines.append("=" * 78)
    lines.append("决策滞后成本量化  (成交价 vs 前收盘; 正 = 方向不利)")
    lines.append("=" * 78)
    total_adv = 0.0
    for pf in sorted(agg):
        cap = CAPITAL.get(pf, 0)
        lines.append(f"\n--- 账户 portfolio_id={pf} (本金 {cap:,}) ---")
        for direction in ("BUY", "SELL"):
            cost, absc, cnt, nodata, gaps = agg[pf][direction]
            avg_gap = sum(g for _, _, g in gaps) / len(gaps) if gaps else 0.0
            lines.append(
                f"  {direction:>4}: {cnt} 笔, 平均价差 {avg_gap:+.2f}%, "
                f"滞后成本 {cost:+,.2f} 元 (占本金 {cost/cap*100:+.2f}%)"
                f"{'  [另有 ' + str(nodata) + ' 笔无前收盘数据]' if nodata else ''}")
            total_adv += cost
    lines.append("")
    lines.append(f"两账户合计滞后成本: {total_adv:+,.2f} 元")
    lines.append("口径: 买入 (成交价-前收盘)*量  +  卖出 (前收盘-成交价)*量; 正 = 决策滞后/追涨杀跌吃掉的差额")

    report = "\n".join(lines)
    # 附: 极端样例(追涨最狠的 5 笔买入 / 杀跌最狠的 5 笔卖出)
    ext = []
    for pf in sorted(agg):
        for direction in ("BUY", "SELL"):
            gaps = agg[pf][direction][4]
            if not gaps:
                continue
            gaps_sorted = sorted(gaps, key=lambda x: x[2], reverse=True)
            ext.append((pf, direction, gaps_sorted[:5]))
    lines2 = ["\n极端样例(价差%最高 5 笔):"]
    for pf, direction, top in ext:
        lines2.append(f"  pf={pf} {direction}: " + ", ".join(f"{s}@{d} {g:+.1f}%" for s, d, g in top))
    full = report + "\n" + "\n".join(lines2)
    # 报告写 UTF-8 文件(GBK 控制台会乱码), 只往 stdout 打一行 ASCII
    with open("decision_lag_report.txt", "w", encoding="utf-8") as f:
        f.write(full + "\n")
    print(f"done. report -> decision_lag_report.txt  (total adverse {total_adv:+,.2f} yuan)")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--recent", type=int, default=None, help="只看最近 N 笔")
    args = p.parse_args()
    main(recent=args.recent)
