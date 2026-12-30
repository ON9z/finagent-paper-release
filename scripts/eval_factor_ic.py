"""因子 IC 有效性评估（借鉴 Vibe-Trading Alpha Zoo 的 alive/reversed/dead 分类）。

计算每个特征的截面 IC（每日 Spearman 相关系数）与 IR，分类：
  alive     — |IC| 显著且方向稳定（因子有效）
  reversed  — IC 显著但方向与预期相反（因子反转）
  dead      — IC 接近 0（因子失效）

用法:
    python scripts/eval_factor_ic.py [--top N] [--horizon D] [--days D]

输出按 |IC均值| 排序的特征健康度报告。
"""

import argparse
import sqlite3
from datetime import date, timedelta

import numpy as np
import pandas as pd

import sys

# ⚠ 必须强制 UTF-8：本脚本的 stdout 常被【管道/重定向】接走（如 ic_eval_weekly.py
#    以 encoding="utf-8" 读它）。不设则 Windows 下按 GBK 出字 ⇒ 下游按 utf-8 解码
#    得到 U+FFFD ⇒ 下游 print 到 GBK 控制台时 UnicodeEncodeError。
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def spearman_corr(x, y) -> float:
    """手动 Spearman 相关系数（rank + Pearson），避免 scipy 依赖。"""
    rx = pd.Series(x).rank()
    ry = pd.Series(y).rank()
    return float(rx.corr(ry))


def load_universe(top_n: int, end_date: str) -> list[str]:
    """选最近一段成交额 Top N 的股票（非 ST、非北交所）。"""
    conn = sqlite3.connect(DB)
    codes = [r[0] for r in conn.execute(
        "SELECT code FROM stock_daily WHERE date<=? AND close>0 AND amount>1e8 "
        "AND code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%' "
        "GROUP BY code ORDER BY AVG(amount) DESC LIMIT ?",
        (end_date, top_n),
    ).fetchall()]
    conn.close()
    return codes


def load_ohlcv(code: str, days: int, end_date: str) -> pd.DataFrame:
    """读单只股票日线，按日期升序。"""
    conn = sqlite3.connect(DB)
    df = pd.read_sql_query(
        "SELECT date, open, high, low, close, volume, amount FROM stock_daily "
        "WHERE code=? AND date<=? AND close>0 ORDER BY date",
        conn, params=(code, end_date),
    )
    conn.close()
    return df.tail(days).reset_index(drop=True)


def compute_ic(features: list[str], universe: list[str], days: int,
               horizon: int, end_date: str) -> pd.DataFrame:
    """计算每个特征的截面 IC（每日 Spearman），汇总均值/IR/正比例。"""
    from src.ml.trainer import FeatureEngineer

    # 收集每日 (特征, 未来收益) 的截面
    daily_ics = {f: [] for f in features}

    for code in universe:
        df = load_ohlcv(code, days, end_date)
        if len(df) < 60:
            continue
        try:
            df = FeatureEngineer.compute_all(df)
        except Exception:
            continue
        # 未来 horizon 日收益
        df["fwd_ret"] = df["close"].shift(-horizon) / df["close"] - 1
        # 丢弃无未来收益的行（末尾 horizon 行）
        valid = df.dropna(subset=["fwd_ret"])
        for f in features:
            if f not in df.columns:
                continue
            # 截面相关：当前股票内，特征值与未来收益的时序 Spearman
            x = df[f].values[:-horizon] if len(df) > horizon else df[f].values
            y = df["fwd_ret"].values[:-horizon] if len(df) > horizon else df["fwd_ret"].values
            mask = ~(np.isnan(x) | np.isnan(y))
            if mask.sum() < 30:
                continue
            ic = spearman_corr(x[mask], y[mask])
            daily_ics[f].append(ic)

    rows = []
    for f in features:
        ics = [v for v in daily_ics[f] if not np.isnan(v)]
        if not ics:
            continue
        ics = np.array(ics)
        mean_ic = float(np.mean(ics))
        std_ic = float(np.std(ics)) + 1e-9
        ir = mean_ic / std_ic
        pos_ratio = float((ics > 0).mean())
        # 分类
        if abs(mean_ic) < 0.02 or abs(ir) < 0.3:
            status = "dead"
        elif mean_ic < 0:
            status = "reversed"
        else:
            status = "alive"
        rows.append({
            "feature": f, "IC_mean": round(mean_ic, 4),
            "IC_std": round(std_ic, 4), "IR": round(ir, 3),
            "pos_ratio": round(pos_ratio, 2), "n": len(ics), "status": status,
        })

    return pd.DataFrame(rows).sort_values("IC_mean", key=abs, ascending=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=200, help="股票数量")
    ap.add_argument("--horizon", type=int, default=3, help="未来收益天数")
    ap.add_argument("--days", type=int, default=120, help="回看天数")
    ap.add_argument("--end", type=str, default=None, help="截止日期 YYYY-MM-DD")
    args = ap.parse_args()

    end_date = args.end or date.today().strftime("%Y-%m-%d")
    features = ["ret_1d", "ret_5d", "ret_20d", "ma_5_dist", "ma_10_dist",
                "ma_20_dist", "vol_ratio", "atr_14", "price_position", "rsi_14"]

    print(f"=== 因子 IC 评估（universe={args.top}只, horizon={args.horizon}日, "
          f"回看={args.days}日, 截止={end_date}）===")
    universe = load_universe(args.top, end_date)
    print(f"选中 {len(universe)} 只股票\n")

    result = compute_ic(features, universe, args.days, args.horizon, end_date)
    if result.empty:
        print("无有效数据")
        return

    # 打印报告
    header = f"{'特征':<16} {'IC均值':>8} {'IC标准差':>9} {'IR':>7} {'正比例':>7} {'样本':>5}  {'状态'}"
    print(header)
    print("-" * len(header))
    for _, r in result.iterrows():
        print(f"{r['feature']:<16} {r['IC_mean']:>8.4f} {r['IC_std']:>9.4f} "
              f"{r['IR']:>7.3f} {r['pos_ratio']:>7.2f} {r['n']:>5}  {r['status']}")

    alive = result[result["status"] == "alive"]
    dead = result[result["status"] == "dead"]
    rev = result[result["status"] == "reversed"]
    print(f"\n总结: alive={len(alive)} dead={len(dead)} reversed={len(rev)}")
    if dead["feature"].any():
        print(f"失效特征(建议移除/降权): {', '.join(dead['feature'])}")


if __name__ == "__main__":
    main()
