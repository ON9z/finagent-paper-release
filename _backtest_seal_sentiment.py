# -*- coding: utf-8 -*-
"""情绪因子回测: 封板强度(打板情绪) -> 次日市场收益。

上一回测坐实: 封板时间对"次日个股收益"有 ICIR -19 的极强信号, 但龙头封死买不到。
本回测把该信号从"个股(买不到)"升维成"市场情绪(可交易)":
  每日从涨停池算封板强度度量(涨停总数 / 早封板占比 / 平均封板时间 / 连板占比),
  测它对次日指数(上证 000001 / 中证1000 000852)收益的时间序列预测力。
预期候选方向: 亢奋反转(涨停多/封板早 -> 次日弱), 承接 [[finagent-sentiment-extreme]]。
只读。
"""
import sqlite3, sys
import pandas as pd
import numpy as np
from scipy import stats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

    conn = sqlite3.connect(DB)
    pool = pd.read_sql_query("SELECT trade_date, code, limit_up_time, continue_day_cnt FROM limitup_pool_ths", conn)
    idx = pd.read_sql_query("SELECT code, date, close FROM index_daily WHERE code IN ('000001','000852')", conn)
    conn.close()

    def to_min(t):
        try:
            hh, mm = str(t).split(":"); return int(hh)*60+int(mm)
        except Exception:
            return None
    pool["seal_min"] = pool["limit_up_time"].map(to_min)

    # 每日封板强度度量
    g = pool.groupby("trade_date").agg(
        n_limitup=("code", "size"),
        n_early=("seal_min", lambda x: ((x >= 570) & (x < 600)).sum()),   # 09:30-09:40 秒板
        avg_seal=("seal_min", lambda x: x[x >= 570].mean()),              # 越小=封板越早=情绪越强
        n_board2=("continue_day_cnt", lambda x: (x.fillna(1) >= 2).sum()),
    ).reset_index()
    g["early_ratio"] = g["n_early"] / g["n_limitup"]
    g["board2_ratio"] = g["n_board2"] / g["n_limitup"]

    # 指数次日收益
    idx = idx.sort_values(["code", "date"])
    idx["next_ret"] = idx.groupby("code")["close"].shift(-1) / idx["close"] - 1
    for c in ("000001", "000852"):
        d = idx[idx["code"] == c][["date", "next_ret"]].rename(columns={"next_ret": f"idx_{c}"})
        g = g.merge(d, left_on="trade_date", right_on="date", how="left")
    g["seg"] = np.where((g["trade_date"] >= "2023-07-01") & (g["trade_date"] <= "2024-04-30"),
                        "polluted", "clean")

    metrics = ["n_limitup", "early_ratio", "avg_seal", "board2_ratio"]
    print("=== 情绪度量 -> 次日指数收益 Spearman(clean 段, 时间序列) ===")
    clean = g[g["seg"] == "clean"].copy()
    for m in metrics:
        for c in ("000001", "000852"):
            sub = clean.dropna(subset=[m, f"idx_{c}"])
            r, p = stats.spearmanr(sub[m], sub[f"idx_{c}"])
            print(f"  {m:12s} -> {c}: r={r:+.4f}  p={p:.4f}  n={len(sub)}")

    # 分年: 最强候选 early_ratio 和 n_limitup -> 中证1000
    print("\n=== 分年 Spearman(n_limitup / early_ratio -> 中证1000 次日) ===")
    for y, gg in clean.groupby(clean["trade_date"].str[:4]):
        row = []
        for m in ("n_limitup", "early_ratio"):
            sub = gg.dropna(subset=[m, "idx_000852"])
            if len(sub) > 20:
                r, p = stats.spearmanr(sub[m], sub["idx_000852"])
                row.append(f"{m}:r={r:+.3f}")
            else:
                row.append(f"{m}:n={len(sub)}")
        print(f"  {y}: " + "  ".join(row))

    # 分桶: n_limitup 和 early_ratio 各分 5 桶 -> 次日指数收益(看方向是反转还是延续)
    print("\n=== n_limitup 分5桶 -> 次日收益(均值) ===")
    for c in ("000001", "000852"):
        clean["nb"] = pd.qcut(clean["n_limitup"], 5, labels=False, duplicates="drop")
        print(f"  [idx {c}]", [f"{clean[clean['nb']==i][f'idx_{c}'].mean():+.4f}" for i in range(5)])

    print("\n=== early_ratio 分5桶 -> 次日收益(均值) ===")
    for c in ("000001", "000852"):
        clean["eb"] = pd.qcut(clean["early_ratio"], 5, labels=False, duplicates="drop")
        print(f"  [idx {c}]", [f"{clean[clean['eb']==i][f'idx_{c}'].mean():+.4f}" for i in range(5)])


if __name__ == "__main__":
    main()
