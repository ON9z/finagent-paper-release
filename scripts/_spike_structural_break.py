# -*- coding: utf-8 -*-
"""P6 天敌深挖 · 制度断裂猎手 spike(throwaway, 只读 npz 缓存, 不落库)。

验证: 「灭绝检测器」(纵向结构断裂 Chow/CUSUM) 是否有牙 —— 是否抓到 gate5
(跨桶横截面 sign-flip) 抓不到的「alpha 永久死亡/漂移」。用 NW t 处理 h=20 重叠自相关。
"""
import numpy as np
import pandas as pd
from src.agent import constraint_judge as cj
from src.agent import factor_library as fl

H = 20
BREAKS = {
    "2018去杠杆": "2018-02-01",
    "2020疫情": "2020-02-03",
    "2021抱团瓦解": "2021-02-18",
    "2022俄乌加息": "2022-03-01",
    "2024小微盘危机": "2024-02-05",
}
FACTORS = ["dt_inst_net", "size", "analyst_upside", "smart_analyst"]


def _nw_ols_t(y: np.ndarray, X: np.ndarray, lags: int) -> tuple[np.ndarray, np.ndarray]:
    """OLS + Newey-West 协方差, 返回 (beta, se)。X 含截距列。"""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    Xr = X * resid[:, None]
    S = Xr.T @ Xr
    for lag in range(1, lags + 1):
        w = 1.0 - lag / (lags + 1)
        G = Xr[lag:].T @ Xr[:-lag]
        S += w * (G + G.T)
    cov = XtX_inv @ S @ XtX_inv
    se = np.sqrt(np.diag(cov))
    return beta, se


def chow_t(y: np.ndarray, dates, break_date: str, lags: int) -> dict:
    """y ~ 1 + I(t>=break) 的 NW t(dummy 系数)。"""
    after = dates >= pd.Timestamp(break_date)
    X = np.column_stack([np.ones(len(y)), after.astype(float)])
    beta, se = _nw_ols_t(y, X, lags)
    return {"beta_after": float(beta[1]), "t": float(beta[1] / se[1]),
            "n_before": int((~after).sum()), "n_after": int(after.sum()),
            "mean_before": float(y[~after].mean()), "mean_after": float(y[after].mean())}


def cusum(y: np.ndarray) -> dict:
    """标准化 CUSUM(均值漂移): 峰值位置 = 最可能断裂点。"""
    y = np.asarray(y, float)
    z = (y - y.mean()) / (y.std() + 1e-12)
    c = np.cumsum(z) / np.sqrt(len(y))
    return {"max_abs": float(np.max(np.abs(c))), "argmax": int(np.argmax(np.abs(c)))}


def main():
    for factor in FACTORS:
        direction = fl.factor_direction(factor)
        r, _market = cj._load_daily(factor, direction, H)
        dates = pd.to_datetime(r["date"])
        y = r["excess_net"].to_numpy(dtype=float)
        print(f"\n===== {factor} (dir={direction}) n={len(y)} "
              f"全样本均值={y.mean():+.5f}/日 =====")
        cs = cusum(y)
        print(f"  CUSUM: max|CUSUM|={cs['max_abs']:.2f} @ idx={cs['argmax']} "
              f"({dates[cs['argmax']].date()})  [|CUSUM|>1.36 约 5% 显著]")
        for name, bd in BREAKS.items():
            if pd.Timestamp(bd) < dates.min() or pd.Timestamp(bd) > dates.max():
                continue
            t = chow_t(y, dates, bd, H)
            flag = "SIG" if abs(t["t"]) > 2.0 else "   "
            print(f"  [{name:12s}] t={t['t']:+6.2f} {flag}  "
                  f"mean {t['mean_before']:+.5f}→{t['mean_after']:+.5f} "
                  f"(n {t['n_before']}/{t['n_after']})")


if __name__ == "__main__":
    main()
