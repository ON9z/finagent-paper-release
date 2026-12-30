"""连板高度(题材龙头) 事件研究 — 2026-09-13。

背景: 首探「概念平均收益」的题材热度 = 弱(ICIR 0.09, t=1.27, 且是静态成分快照的上界)。
根因之一 = 构造错了: 题材热是「少数龙头」驱动的, 等权平均把龙头edge稀释成噪声。
本脚本测「真龙头」信号 = 连板高度(连续涨停天数), 这是题材发动机的核心, 之前从未直接测过
(limitup_seal.bars 字段全 48 broken, 但连板高度可从 limitup_seal 自身推导)。

口径(T+1 严格无前视):
  - 连板高度(board_height) = 该股在连续交易日里连续涨停的天数(从 limitup_seal 逐日推导)
  - 入场 = 涨停次日 open(T+1 可行动: 看到昨天涨停, 今天开盘买)
  - 出场 = 入场后 h 日 close
  - fwd = close[entry+h] / open[entry] - 1
  - 对照 = 所有涨停(不分连板)的次日溢价(记忆里已知负期望 17K 样本, 这里复核)

诚实边界:
  1. 涨停日无法当日买入(涨停封板买不进), 一律 T+1 开盘入场 → 这是保守口径。
  2. 新股/ST 未剔除(首日无涨跌幅限制的新股会污染), 下回加 filter。
  3. limitup_seal 覆盖 2025-08-14~2026-08-28, 253 交易日。

用法: python scripts/_spike_board_height.py
"""
import sys
import sqlite3
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROUNDTRIP = 0.0015


def main():
    conn = sqlite3.connect(DB, timeout=30)
    # 涨停事件
    lu = pd.read_sql_query(
        "SELECT code, date FROM limitup_seal ORDER BY date, code", conn)
    # 交易日历 + 日线(取 open/close/amount)
    cal = pd.read_sql_query(
        "SELECT DISTINCT date FROM stock_daily WHERE date>='2025-08-01' ORDER BY date", conn)
    px = pd.read_sql_query(
        "SELECT code, date, open, close, amount FROM stock_daily "
        "WHERE date>='2025-08-01' ORDER BY date, code", conn)
    conn.close()

    cal = cal["date"].tolist()
    cal_idx = {d: i for i, d in enumerate(cal)}

    # 连板高度推导: 逐股按日期序, 前一个交易日也涨停则 +1
    lu = lu[lu["date"].isin(set(cal_idx))]
    lu["di"] = lu["date"].map(cal_idx)
    lu = lu.sort_values(["code", "di"]).reset_index(drop=True)
    heights = {}
    prev_code = None
    prev_di = None
    prev_h = 0
    for code, di, date in zip(lu["code"], lu["di"], lu["date"]):
        if code != prev_code or prev_di is None or di != prev_di + 1:
            h = 1
        else:
            h = prev_h + 1
        heights[(code, date)] = h
        prev_code, prev_di, prev_h = code, di, h
    lu["board_height"] = [heights[(c, d)] for c, d in zip(lu["code"], lu["date"])]

    # 入场 = 次日 open; 需要 next-day 的 open 和 close[entry+h]
    px["di"] = px["date"].map(cal_idx)
    op = px.pivot(index="date", columns="code", values="open").sort_index()
    cl = px.pivot(index="date", columns="code", values="close").sort_index()
    am = px.pivot(index="date", columns="code", values="amount").sort_index()

    dates = op.index.tolist()
    rows = []
    for code, date, bh in zip(lu["code"], lu["date"], lu["board_height"]):
        di = cal_idx[date]
        entry_di = di + 1
        if entry_di >= len(dates):
            continue
        entry_date = dates[entry_di]
        if code not in op.columns:
            continue
        o = op.loc[entry_date, code]
        if o is None or np.isnan(o) or o <= 0:
            continue
        amt = am.loc[date, code] if code in am.columns else None
        for h in (5, 20):
            exit_di = entry_di + h
            if exit_di >= len(dates):
                c = np.nan
            else:
                c = cl.loc[dates[exit_di], code] if code in cl.columns else np.nan
            if c is None or np.isnan(c) or c <= 0:
                continue
            rows.append((code, date, bh, h, c / o - 1.0, amt))
    ev = pd.DataFrame(rows, columns=["code", "date", "board_height", "h",
                                     "fwd", "amount"])

    # 分桶: 连板高度 1 / 2 / >=3
    def bucket(bh):
        return "1板" if bh == 1 else ("2板" if bh == 2 else ">=3板")
    ev["bucket"] = ev["board_height"].map(bucket)

    print("=== 连板高度 → T+1开盘入场 forward 收益 (2025-08~2026-08) ===")
    for h in (5, 20):
        sub = ev[ev["h"] == h]
        print(f"\n--- 持有 h={h} 日 ---")
        g = sub.groupby("bucket").agg(
            n=("fwd", "size"),
            mean=("fwd", "mean"),
            median=("fwd", "median"),
            win_rate=("fwd", lambda s: (s > 0).mean()),
            net=("fwd", lambda s: s.mean() - ROUNDTRIP),
            med_amt_w=("amount", lambda s: s.median() / 1e4),
        )
        print(g.round(4).to_string())
        # 龙头(>=2板) vs 跟风(1板) 的差
        lead = sub[sub["board_height"] >= 2]["fwd"]
        follow = sub[sub["board_height"] == 1]["fwd"]
        if len(lead) > 20 and len(follow) > 20:
            diff = lead.mean() - follow.mean()
            t = diff / np.sqrt(lead.var() / len(lead) + follow.var() / len(follow))
            print(f"  龙头(>=2板 n={len(lead)}) vs 跟风(1板 n={len(follow)}): "
                  f"mean差={diff:.4f}  t={t:.2f}")

    # 样本规模
    print("\n=== 样本规模 ===")
    print(ev.groupby(["h", "bucket"])["fwd"].size().unstack().to_string())


if __name__ == "__main__":
    main()
