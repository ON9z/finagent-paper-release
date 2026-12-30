"""缺陷3 A/B: 跌停出场后滞 + 成交额分层动态成本 对 PASS 因子的影响。

对比三种口径的 test 超额/净超额/t/cost/train超额/sfc, 判断 size/analyst_upside 在
「诚实出场 + 动态成本」后是否仍 PASS:
  baseline : 原始 fwd_close(pos+h 收盘), 静态成本 0.003 (旧口径)
  exit_fix : 跌停顺延到首个可卖日收盘, 静态成本 0.003
  both     : 跌停顺延 + 成交额分层动态成本 (新诚实口径)

直连 _add_calendar_aligned_forward/_sellable_exit_close, 不 _increment_trial_count(重验旧假设,
非新搜索, 不膨胀 DSR 累计 T)。基准 vs 08-31/09-01 重验结果可交叉验证 replication 是否忠实。
"""
import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from src.agent.factor_backtester import (
    FactorBacktester, _add_calendar_aligned_forward, _sellable_exit_close, _spearman,
    BASE_COST, ILLIQ_COST, COST_CAP, ROUNDTRIP_COST,
)
from src.analysis.limit_up import limit_pct
from src.agent import factor_library as fl

FACTORS = [("size", "low"), ("analyst_upside", "high"), ("revenue_growth", "high")]
SELECTION = 0.10
HORIZONS = [5, 10, 20]


def run_day_loop(a: pd.DataFrame, fcol: str, direction: str, cost_col: str) -> pd.DataFrame:
    rows = []
    for d, g in a.groupby("date", sort=False):
        if len(g) < 30:
            continue
        g = g[g[fcol].notna()]
        if len(g) < 30:
            continue
        rk = g[fcol].rank(pct=True)
        mask = (rk >= 1.0 - SELECTION).values if direction == "high" \
            else (rk <= SELECTION).values
        sel = g[mask]
        if len(sel) < 5:
            continue
        top = sel["fwd_ret"].mean()
        bench = g["fwd_ret"].mean()
        cost = sel[cost_col].mean()
        rows.append({"date": d, "excess": top - bench, "cost_top": cost,
                     "excess_net": (top - cost) - bench})
    return pd.DataFrame(rows)


def summarize(r: pd.DataFrame):
    if len(r) == 0:
        return None
    split = int(len(r) * 0.6)
    te, tr = r.iloc[split:], r.iloc[:split]

    def s(x):
        ex = x["excess"].values
        t = ex.mean() / ex.std(ddof=1) * np.sqrt(len(ex)) if len(ex) > 1 and ex.std(ddof=1) > 0 else 0.0
        return ex.mean(), t, x["excess_net"].mean(), x["cost_top"].mean()

    te_ex, te_t, te_net, te_cost = s(te)
    tr_ex = s(tr)[0]
    chunks = [r["excess"].iloc[int(len(r) * i / 4):int(len(r) * (i + 1) / 4)].mean() for i in range(4)]
    ov = 1 if r["excess"].mean() > 0 else -1
    sfc = sum(1 for c in chunks if (c > 0) == (ov > 0)) / 4
    return te_ex, te_t, te_net, te_cost, tr_ex, sfc


def main():
    bt = FactorBacktester(horizon=5)
    df = bt._data()["df"].copy()
    for name, _ in FACTORS:
        p = {k: spec.get("default") for k, spec in fl.FACTORS[name]["params"].items()}
        df[f"f__{name}"] = fl.compute_factor(df, name, p)
    print("数据 + 因子值就绪\n")

    for h in HORIZONS:
        a = _add_calendar_aligned_forward(df, h)
        exit_sell = _sellable_exit_close(a, h)
        lim = np.where(a["is_st"], 5.0, [limit_pct(cd, 0) for cd in a["code"]])
        buyable = a["entry_chg"].fillna(0) < (lim - 0.3)
        amt = a["amount"].where(a["amount"] > 0)
        daily_med = a.groupby("date")["amount"].transform("median")
        dyn_cost = (BASE_COST + ILLIQ_COST * (daily_med / amt)).clip(upper=COST_CAP)
        a["cost_dyn"] = dyn_cost
        a["cost_flat"] = ROUNDTRIP_COST

        print(f"===== h={h} =====")
        print(f"{'factor':<16}{'mode':<10}{'test超额':>9}{'test净':>9}{'t':>7}"
              f"{'cost':>7}{'train超额':>9}{'sfc':>6}")
        for name, direction in FACTORS:
            since = fl.FACTORS[name]["available_since"]
            aa = a[a["date"] >= since]
            for mode in ["baseline", "exit_fix", "both"]:
                aa2 = aa.copy()
                if mode == "baseline":
                    aa2["fwd_ret"] = aa2["fwd_close"] / aa2["entry_open"] - 1.0
                    cost_col = "cost_flat"
                elif mode == "exit_fix":
                    aa2["fwd_ret"] = exit_sell.loc[aa2.index] / aa2["entry_open"] - 1.0
                    cost_col = "cost_flat"
                else:
                    aa2["fwd_ret"] = exit_sell.loc[aa2.index] / aa2["entry_open"] - 1.0
                    cost_col = "cost_dyn"
                aa2 = aa2[aa2["fwd_ret"].notna() & buyable.loc[aa2.index]]
                r = run_day_loop(aa2, f"f__{name}", direction, cost_col)
                s = summarize(r)
                if s is None:
                    print(f"{name:<16}{mode:<10}  无样本")
                    continue
                te_ex, te_t, te_net, te_cost, tr_ex, sfc = s
                print(f"{name:<16}{mode:<10}{te_ex*100:+8.3f}%{te_net*100:+8.3f}%"
                      f"{te_t:+6.2f}{te_cost*100:>6.2f}%{tr_ex*100:+8.3f}%{sfc:>5.2f}")
        print()


if __name__ == "__main__":
    main()
