"""回测器 ground-truth 校验 — 用「已知溢价」的合成截面数据, 检验 8 闸回测器是否
能正确区分真 alpha 与噪声。

动机(接 Kronos 调研结论): Kronos 合成数据的唯一防御价值 = 给回测做稳健性压力测试。
但在「压力测试」之前, 有个更根本的问题没验证过 —— 我反复在修的那套 8 闸回测器,
到底会不会「该收的收、该拒的拒」? 合成数据带「已知 ground truth」正是金标准检验法。

设计:
  合成 N 只股票 × T 日的横截面。注入「小市值(size)溢价」作为唯一 alpha:
    日收益 r_it = -gamma_t * zsize_i + eps_it
    zsize_i = 市值(对数)的横截面 z 分, gamma_t = 溢价强度(可随时间变), eps ~ N(0,2%)。
  于是 size 因子(方向 low = 做多小市值)的 h 期前向收益天然含溢价 → 回测器应该 PASS。

4 个场景(成功标准):
  no-alpha  gamma=0           → 应 FAIL(纯噪声)
  weak      gamma=2bps/日     → 应 FAIL(低于检测门槛)
  strong    gamma=30bps/日    → 应 PASS(真信号)
  transient gamma=30bps 前60% → 应 FAIL(train/test 切分应抓到「只有样本内有信号」)

关键: 走「真正的」FactorBacktester(读合成库 stock_daily_qfq + stocks), 不重写回测逻辑。
DSR 闸门(闸7)依赖全局 trial 计数 → 临时指到干净文件(T=1..4), 不污染真实研究状态。

用法: python backtester_ground_truth.py [--n-stocks 400] [--n-days 500]
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.agent.factor_backtester import FactorBacktester
import src.agent.factor_backtester as fb

SIGMA_EPS = 0.02        # 日个股噪声 2%(与 A 股日波动同量级)
HORIZON = 5             # 持有期(回测器默认)


def _iso_trial_path():
    """把 DSR 闸门的全局 trial 计数指到临时文件, 干净 T=1 起, 不碰真实研究状态。"""
    p = os.path.join(tempfile.gettempdir(), "synthetic_factor_trial_count.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"trial_count": 0}, f)
    fb._TRIAL_COUNT_PATH = p
    return p


def gen_synthetic_db(db_path: str, n_stocks: int, n_days: int,
                     gamma: float, transient: bool, seed: int):
    """生成合成库: stock_daily_qfq(注入已知 size 溢价) + stocks + 空表。"""
    rng = np.random.default_rng(seed)
    codes = [f"6{i:05d}" for i in range(1, n_stocks + 1)]          # 600001.., SH 主板(涨停10%)
    dates = pd.bdate_range("2023-01-02", periods=n_days).strftime("%Y-%m-%d").tolist()

    # 市值(对数)固定不变 → 横截面 size 因子值恒定, 溢价注入干净
    log_mv = rng.normal(3.5, 1.5, n_stocks)
    total_mv = np.exp(log_mv)                                       # 万元
    zsize = (log_mv - log_mv.mean()) / log_mv.std()                 # 横截面 z 分

    # 溢价强度: 全程 gamma, 或 transient 只在前 60% 天
    gamma_t = np.full(n_days, gamma, dtype=float)
    if transient:
        gamma_t[int(0.6 * n_days):] = 0.0

    # 日收益: r_it = -gamma_t * zsize_i + eps_it  (小市值 zsize<0 → 正溢价)
    eps = rng.normal(0.0, SIGMA_EPS, size=(n_stocks, n_days))
    r = -gamma_t[None, :] * zsize[:, None] + eps

    # 价格: 随机游走, open=昨收(无跳空), close=今收; 高/低 = 收盘上下微幅
    base = 10.0
    close = base * np.cumprod(1.0 + r, axis=1)                      # [N, T]
    open_ = np.concatenate([np.full((n_stocks, 1), base), close[:, :-1]], axis=1)
    high = np.maximum(open_, close) * 1.002
    low = np.minimum(open_, close) * 0.998

    rows = []
    for j, code in enumerate(codes):
        for t, d in enumerate(dates):
            rows.append((code, d,
                         round(open_[j, t], 4), round(high[j, t], 4),
                         round(low[j, t], 4), round(close[j, t], 4),
                         round(r[j, t] * 100, 4),                 # change_pct %
                         round(total_mv[j], 2)))                   # total_mv(万元)
    df = pd.DataFrame(rows, columns=["code", "date", "open", "high", "low",
                                     "close", "change_pct", "total_mv"])
    df["turnover"] = 1.0
    df["volume"] = 1_000_000.0
    df["amount"] = 1_000_000.0                                     # 常数 → 动态成本常数(不混淆 size 溢价)
    df["circ_mv"] = df["total_mv"] * 0.7
    df["pe_ttm"] = 20.0
    df["pb"] = 2.0
    df["pre_close"] = df["open"]  # 合成数据 open=昨收(无跳空), 补 _load_qfq 新 SELECT 的 pre_close 列

    conn = sqlite3.connect(db_path)
    # 核心表(列名与 _load_qfq SELECT 完全对齐)
    df.to_sql("stock_daily_qfq", conn, if_exists="replace", index=False)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_q ON stock_daily_qfq(code,date)")
    # 宇宙元数据(无 ST, 无退市)
    sdf = pd.DataFrame({"code": codes, "name": [f"测试股{i}" for i in range(n_stocks)],
                        "delist_date": [""] * n_stocks})
    sdf.to_sql("stocks", conn, if_exists="replace", index=False)
    # 空表(列名对齐, 供 _load_qfq left-join 成 NaN)
    pd.DataFrame(columns=["symbol", "date", "ps_ttm", "pcf_ncf"]).to_sql("valuation_baostock_hist", conn, if_exists="replace", index=False)
    pd.DataFrame(columns=["date", "code", "net", "seat_type"]).to_sql("dragon_tiger_seat", conn, if_exists="replace", index=False)
    pd.DataFrame(columns=["symbol", "date", "main_net", "super_large", "large"]).to_sql("money_flow_daily", conn, if_exists="replace", index=False)
    pd.DataFrame(columns=["code", "report_date", "roe_avg", "roe_weighted", "net_margin",
                          "operating_margin", "roa", "revenue_growth", "profit_growth",
                          "equity_growth", "asset_growth", "debt_to_asset", "current_ratio",
                          "quick_ratio", "eps_diluted", "bvps", "ocfps"]).to_sql("fundamental_indicators", conn, if_exists="replace", index=False)
    pd.DataFrame(columns=["code", "report_date", "rating_score", "max_price", "min_price",
                          "rating_change"]).to_sql("analyst_rating", conn, if_exists="replace", index=False)
    conn.commit()
    conn.close()


def run_scenario(name, db_path, **kw):
    bt = FactorBacktester(db_path=db_path, horizon=HORIZON)
    res = bt.backtest("size", direction="low", selection=0.10)
    if "error" in res:
        print(f"\n[{name}] ERROR: {res['error']}")
        return res
    v = res["verdict"]
    te, tr = res["test"], res["train"]
    print(f"\n[{name}]")
    print(f"  test超额={te.get('excess_per_horizon',0):+.4f} t={te.get('excess_t',0):+.2f} "
          f"净={te.get('excess_net_per_horizon',0):+.4f} | train超额={tr.get('excess_per_horizon',0):+.4f}")
    print(f"  IC={res['full'].get('ic_mean',0):+.4f} IR={res['full'].get('ic_ir',0):+.2f} "
          f"覆盖={res['full'].get('coverage',0):.0%} 稳定性={res.get('stability',{}).get('sign_consistent_frac')}")
    print(f"  置换p={res.get('p_value_permuted')} DSR={v.get('dsr')} T={v.get('trial_count')}")
    print(f"  verdict={v['verdict']}")
    if v["verdict"] == "FAIL":
        print(f"  失败闸门: {v['failed_gates']}")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-stocks", type=int, default=400)
    ap.add_argument("--n-days", type=int, default=500)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    _iso_trial_path()  # 干净 DSR(T=1 起), 不污染真实 trial 计数
    print(f"合成宇宙 {args.n_stocks} 只 × {args.n_days} 日, 持有期 h={HORIZON}, 噪声 σ={SIGMA_EPS}")

    scenarios = [
        ("no-alpha", 0.0, False),
        ("weak", 0.0002, False),
        ("strong", 0.003, False),
        ("transient(前60%才有溢价)", 0.003, True),
    ]
    for name, gamma, transient in scenarios:
        db = os.path.join(tempfile.gettempdir(), f"synth_{name}.db")
        seed = {"no-alpha": 0, "weak": 1, "strong": 2, "transient(前60%才有溢价)": 3}[name]
        gen_synthetic_db(db, args.n_stocks, args.n_days, gamma, transient, seed)
        run_scenario(name, db)

    print("\n== 成功标准 ==")
    print("  no-alpha/weak/transient 应 FAIL, strong 应 PASS。")
    print("  若 weak 也 PASS 说明检测门槛比我预想低(可下调 weak 的 gamma);")
    print("  若 strong 也 FAIL, 查是哪道闸误杀(真信号不该被拒)。")


if __name__ == "__main__":
    main()
