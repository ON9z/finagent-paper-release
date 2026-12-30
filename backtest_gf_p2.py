"""09-03 广发 P2: 难做指数状态门。

问题: 活因子(dt_inst_net/size)的 alpha 是否随「市场难度」变化? 难做时是否该回避?
方法: 从 qfq 全宇宙构造每日市场难度指数(赚钱效应=上涨广度+涨停占比; 风险=跌停占比+横截面离散),
      把活因子的逐日 IC/净超额按难度三档(易做/中性/难做)分组, 看 IC 是否在「易做」档显著高于「难做」档。
      同时报每档的市场收益(排除「易做=牛市=beta」这个混淆)。

用法: python backtest_gf_p2.py
"""
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from src.agent.factor_backtester import FactorBacktester
from src.agent.factor_library import compute_factor


def daily_difficulty(df: pd.DataFrame) -> pd.DataFrame:
    """构造每日市场难度指数(全宇宙口径)。"""
    rows = []
    for dt, g in df.groupby("date", sort=False):
        chg = g["change_pct"]
        rows.append({
            "date": dt,
            "n": len(g),
            "breadth": float((chg > 0).mean()),          # 上涨家数占比(赚钱效应)
            "limit_up": float((chg >= 9.8).mean()),      # 涨停占比(近似, 主板口径)
            "limit_dn": float((chg <= -9.8).mean()),     # 跌停占比
            "disp": float(chg.std()),                    # 横截面离散度
            "mkt_ret": float(chg.mean()),                # 市场平均涨跌(混淆项: 易做≈牛市)
            "turn": float(g["turnover"].mean()),
        })
    dd = pd.DataFrame(rows)
    # 难度指数 = 低广度 + 高离散 + 少涨停 + 多跌停(标准化的组合)
    dd["disp_z"] = (dd["disp"] - dd["disp"].mean()) / dd["disp"].std()
    dd["difficulty"] = (-dd["breadth"]) + dd["disp_z"] - dd["limit_up"] + dd["limit_dn"]
    return dd


def _f(v, nd=4):
    return "NA" if v is None else round(float(v), nd)


def regime_ic(r: pd.DataFrame, dd: pd.DataFrame, label: str):
    m = r.merge(dd[["date", "difficulty", "breadth", "limit_up", "disp", "mkt_ret"]],
                on="date", how="left")
    m = m.dropna(subset=["ic", "difficulty"])
    if len(m) < 30:
        print(f"  {label}: 样本不足 {len(m)} 天"); return
    m["terc"] = pd.qcut(m["difficulty"], 3, labels=["易做", "中性", "难做"])
    print(f"\n== {label} 按市场难度分档 (共 {len(m)} 天) ==")
    print(f"  {'难度':4s} {'天数':>4s} {'日IC':>8s} {'IC_IR':>6s} {'净超额':>8s} "
          f"{'t':>6s} {'广度':>6s} {'市场涨跌':>8s}")
    for grp, gg in m.groupby("terc", observed=True):
        ic = gg["ic"].values
        ex = gg["excess_net"].values
        ic_ir = ic.mean() / ic.std(ddof=1) if ic.std(ddof=1) > 0 else 0.0
        t = ex.mean() / ex.std(ddof=1) * np.sqrt(len(ex)) if ex.std(ddof=1) > 0 else 0.0
        print(f"  {grp:4s} {len(gg):4d} {ic.mean():8.4f} {ic_ir:6.2f} {ex.mean():8.4f} "
              f"{t:6.2f} {gg['breadth'].mean():6.3f} {gg['mkt_ret'].mean():8.4f}")
    easy = m[m["terc"] == "易做"]["ic"].values
    hard = m[m["terc"] == "难做"]["ic"].values
    if len(easy) > 0 and len(hard) > 0:
        se = np.sqrt(easy.var() / len(easy) + hard.var() / len(hard))
        tdiff = (easy.mean() - hard.mean()) / se if se > 0 else 0.0
        print(f"  → 易做 vs 难做 日IC差 = {easy.mean() - hard.mean():.4f} (t = {tdiff:.2f})")


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    print(f"数据 {len(df)} 行 | {df['date'].min()} ~ {df['date'].max()} "
          f"| 载入 {time.time()-t0:.0f}s", flush=True)

    dd = daily_difficulty(df)
    print(f"难度指数: {len(dd)} 个交易日 | 难度 min={dd['difficulty'].min():.2f} "
          f"max={dd['difficulty'].max():.2f}", flush=True)

    for factor, params, direction, h in [
        ("dt_inst_net", {"days": 10}, "high", 10),
        ("size", {}, "low", 20),
    ]:
        fv = compute_factor(df, factor, params)
        r, _raw, _audit, _contract = bt._backtest_series(
            df, fv, since="2016-01-04", direction=direction, selection=0.1, h=h)
        regime_ic(r, dd, f"{factor} h={h} {direction}")

    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
