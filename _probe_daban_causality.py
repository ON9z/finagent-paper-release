# -*- coding: utf-8 -*-
"""打板策略因果拆解: 连板高度 vs 封板时间, 谁才是真正的 alpha 驱动?

上一探针发现封板时间单调(秒板+4.51%→尾板-0.09%), 且高连板股更倾向秒板。这引出关键因果问题:
  连板高度的「打板 alpha」是不是「封板时间」的马甲? (高连板→更早封板→次日更强, 连板高度只是代理)

验证: ①秒板子集内, 连板高度是否仍单调? ②控封板时间(连续)+市值后, 连板高度的 Fama-MacBeth 边际?
只读。
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import numpy as np
from scipy import stats
sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def main():
    conn = sqlite3.connect(DB)
    pool = pd.read_sql_query(
        "SELECT trade_date, code, limit_up_time, continue_day_cnt, is_st, is_new FROM limitup_pool_ths", conn)
    qfq = pd.read_sql_query(
        "SELECT code, date, open, close, total_mv FROM stock_daily_qfq "
        "WHERE date >= '2020-07-01' AND code IN (SELECT DISTINCT code FROM limitup_pool_ths)", conn)
    conn.close()

    def to_min(t):
        try:
            hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
        except Exception:
            return None
    pool["seal_min"] = pool["limit_up_time"].map(to_min)
    qfq = qfq.sort_values(["code", "date"])
    qfq["next_open"] = qfq.groupby("code")["open"].shift(-1)

    m = pool.merge(qfq[["code", "date", "close", "next_open", "total_mv"]],
                   left_on=["code", "trade_date"], right_on=["code", "date"], how="inner")
    m = m[(m["is_st"].fillna(0).astype(int) == 0) & (m["is_new"].fillna(0).astype(int) == 0)]
    m = m.dropna(subset=["next_open", "total_mv"])
    m["board"] = m["continue_day_cnt"].fillna(1).clip(upper=6)
    m["gap"] = m["next_open"] / m["close"] - 1.0
    m = m[m["seal_min"] >= 570]  # 只看非一字板(可打板)

    # ① 秒板子集内, 连板高度单调性
    print("=== ① 秒板(570~600)子集内, 分连板高度 gap ===")
    for lo, hi_, name in [(570, 600, "秒板"), (600, 660, "早板"), (660, 900, "午/尾板")]:
        sub = m[(m["seal_min"] >= lo) & (m["seal_min"] < hi_)]
        print(f"  [{name}] seal_min={lo}-{hi_}:")
        for b in range(1, 7):
            sb = sub[sub["board"] == b]
            if len(sb) < 20:
                continue
            print(f"    {b}板: n={len(sb):>5d} gap={sb['gap'].mean():+.2%}", end="")
        print()

    # ② 控封板时间(连续 seal_min) + 市值(logmv) 后的连板高度边际 Fama-MacBeth
    def daily_beta(g):
        if len(g) < 20:
            return pd.Series({"b_board": np.nan, "b_seal": np.nan})
        X = pd.DataFrame({"board": g["board"], "seal": g["seal_min"], "lnmv": np.log(g["total_mv"])})
        X = pd.concat([pd.Series(1.0, index=g.index, name="const"), X], axis=1)
        y = g["gap"]
        Xm = X.to_numpy(dtype=float); ym = y.to_numpy(dtype=float)
        try:
            beta, *_ = np.linalg.lstsq(Xm, ym, rcond=None)
        except Exception:
            return pd.Series({"b_board": np.nan, "b_seal": np.nan})
        return pd.Series({"b_board": beta[1], "b_seal": beta[2]})

    fm = m.groupby("trade_date").apply(daily_beta).reset_index().dropna()
    for col, name in [("b_board", "连板高度"), ("b_seal", "封板时间(分钟)")]:
        b = fm[col]
        t = b.mean() / b.std() * np.sqrt(len(b))
        print(f"\n=== ② Fama-MacBeth 边际: {name} (控另两个变量) ===")
        print(f"  b={b.mean():+.5f}  t={t:.2f}  n_days={len(b)}")

    # 封板时间 vs 连板高度 的 Spearman(连板是否=封板时间代理)
    r_seal_board, _ = stats.spearmanr(m["board"], m["seal_min"])
    r_seal_gap, _ = stats.spearmanr(m["seal_min"], m["gap"])
    r_board_gap, _ = stats.spearmanr(m["board"], m["gap"])
    print(f"\n=== 相关结构 ===")
    print(f"  连板 vs 封板时间: r={r_seal_board:+.3f}  (负=连板越高封板越早)")
    print(f"  封板时间 vs gap: r={r_seal_gap:+.3f}")
    print(f"  连板 vs gap:     r={r_board_gap:+.3f}")

if __name__ == "__main__":
    main()
