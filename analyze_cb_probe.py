"""可转债低价信号 反面验证 — 09-03 用已缓存的样本历史, 不联网, 拆三个 confound。

探针回来低价组 +1.252%/20日 t=18.98 看着强, 但先拆:
  1. 重叠窗口 inflate t (20日重叠 自相关 ~0.95, n 有效样本远小于 4745)。
  2. 凸性 vs alpha: 低价转债是「债底 + 内嵌看涨期权」, 均值高可能是右尾大赢家撑起来的
     (中位数≈0, 均值被少数暴涨拉高) = 彩票凸性, 不是可交易的 carry。
  3. 低价是低价的理由 = 信用风险(违约如搜特/蓝盾), +1.25% 可能是信用风险溢价, 非 alpha。

用法: python analyze_cb_probe.py
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HIST_CSV = r"<EXCLUDED_DATA_ROOT>\cache\cb_sample_history.csv"
HORIZON = 20


def load() -> pd.DataFrame:
    df = pd.read_csv(HIST_CSV)
    out = []
    for c, g in df.groupby("code"):
        d = g.sort_values("date").reset_index(drop=True)
        d["fwd"] = d["close"].shift(-HORIZON) / d["close"] - 1
        d["bucket"] = pd.cut(d["close"], bins=[0, 110, 130, 1e9],
                             labels=["低价<110", "中价110-130", "高价>130"])
        out.append(d.dropna(subset=["fwd"]))
    return pd.concat(out)


def non_overlap_t(grp: pd.Series, period: int = HORIZON) -> tuple[float, int]:
    """把序列按 period 步长抽非重叠样本, 算保守 t。"""
    g = grp.reset_index(drop=True)
    sub = g.iloc[::period]
    if len(sub) < 30:
        return np.nan, len(sub)
    t = sub.mean() / (sub.std() / np.sqrt(len(sub)))
    return t, len(sub)


def main():
    res = load()
    print(f"总样本 {len(res)} 行, {res['code'].nunique()} 只, horizon={HORIZON}日\n")
    print(f"{'分桶':<12} {'n':>6} {'均值':>9} {'中位数':>9} {'std':>8} "
          f"{'负收益%':>7} {'重叠t':>7} {'非重叠t':>7} {'非重叠n':>7}")
    for b, grp in res.groupby("bucket")["fwd"]:
        mean, med, sd = grp.mean(), grp.median(), grp.std()
        neg = (grp < 0).mean() * 100
        # 重叠 t (原始)
        t_overlap = mean / (sd / np.sqrt(len(grp)))
        t_non, n_non = non_overlap_t(grp)
        print(f"{str(b):<12} {len(grp):>6} {mean:>+8.2%} {med:>+8.2%} {sd:>8.2%} "
              f"{neg:>6.1f}% {t_overlap:>+7.2f} {t_non:>+7.2f} {n_non:>7}")

    print("\n=== 凸性分解: 低价组的均值是被右尾撑起来, 还是普遍 carry? ===")
    for b, grp in res.groupby("bucket")["fwd"]:
        q = grp.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
        tail = grp[grp >= q[0.95]].mean()  # 前5%赢家的均值
        no_tail = grp[grp < q[0.95]].mean()  # 去掉前5%后的均值
        print(f"  {str(b):<12} P5={q[0.05]:+.2%} P25={q[0.25]:+.2%} "
              f"中位={q[0.50]:+.2%} P75={q[0.75]:+.2%} P95={q[0.95]:+.2%} | "
              f"前5%均值={tail:+.2%}, 剔尾均值={no_tail:+.2%}")

    print("\n=== 下行: 各分桶最大前向回撤 / 深度负收益占比 ===")
    for b, grp in res.groupby("bucket")["fwd"]:
        deep = (grp < -0.05).mean() * 100
        print(f"  {str(b):<12} 前向<-5% 占比 {deep:.1f}%  最小 {grp.min():+.2%}")


if __name__ == "__main__":
    main()
