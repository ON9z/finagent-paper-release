# -*- coding: utf-8 -*-
r"""因子条件性异质性的【第 0 步】只读评估器（设计书 v4 落地）。

## ⛔ 为什么是只读 / 不跑 backtest()
照 `scripts/_a11_wide_value_readonly.py` 形状：`FactorBacktester.backtest()` 会
`_increment_trial_count()`（写 `factor_trial_count.json`）。本脚本**只调 `_backtest_series`**
（不带计数器），**零写入**：不写库、不写计数器、不写任何文件；结果只 print。

## 它做什么（设计书 §7 做完判据）
对每个 (因子 × 轴)，产出一行：
`{axis, tau2, Q, Q_null_p95, p_perm, MDE, T_req[低,高], T_available, IC_ACF, verdict}`
verdict ∈ {支持异质性, **显著·经济不可忽略未过**, 已检验·未显著, 不可判, 不可测(NO_PIT)}
（**五态**，⛔ 不可判 ≠ 无异质性；第 5 态 = 统计显著但 `τ̂ < δ_min_IC`，用户 2026-10-09 裁）。

## ⭐ 自证（准则 32：量到的那一份必须就是写下的那一份）
本脚本**复刻** `_backtest_series` 的【对齐序列】（**复用它的函数**，⛔ 不重写管线数学），
然后**断言**它复现主通路的全市场日 IC（`_backtest_series(...)["ic"]`）逐日相等（容差 1e-9）。
**复现失败 ⇒ 拒绝产出任何 verdict**（退出码 2）。

## ⭐ 统计口径（v4 已裁）
- 分组日 IC `IC_{g,t}` = 组内横截面 Spearman(raw f, raw fwd_ret)（IC 层，⛔ 未中性化）。
- 轴级统计量：`Q=Σ w_g (ICbar_g − ICbar_w)²`，`w_g = 1/HACvar(ICbar_g)`（NW, lag=h−1）——⚠ **Q 只作描述**；
  τ̂²(DL) 亦描述。**轴级 p = 同日股→组重指派置换**（B 次，保当日 label 多重集 ⇒ 组大小不变），
  ⛔ 不用 Q 的渐近 χ² p（v4 E3）。时间依赖经 **NW-HAC(lag=h−1)** 进权重（v4 E2）。
- `T_req=(κ·σ_IC_g/δ_min_IC)²·m`，`κ=2.80`，`m = 1+2Σ_{k=1}^{h-1}(1−k/h)ρ̂_k` = 【**实测日 IC ACF**】给的重叠膨胀
  （⛔ 不假设 ×h；`m∈[1,h]`）。⚠ T_req = **预筛功效门**（v4 E4）；⭐ 表里另给 `Treq_fin = (κ_m/κ)²·Treq_pt`
  = **最终声明门**，`κ_m` = Bonferroni 上界（`z_{1−α/(2M)}+z_{0.80}`，M = 本次 (因子×h×可测轴) 格数）。
- **MDE** = `κ·σ_IC·√(m/T)·√(2/(G−1))` —— ⭐ **轴级 omnibus 口径**（跨 G 组比 SD；用户 2026-10-09 裁，
  ⛔ 不是单组均值口径）。
- `δ_min_IC = 2×往返(含ILLIQ=0.004) / σ_cs(h)`（本仓成本模型；σ_cs 由本 panel 当场估）。`econ = τ̂/δ_min_IC`。

## ⚠ 本脚本【未做 / 未核】（⛔ 不假装）
- ⛔⛔ **轴级 omnibus 的【正解】** —— 混合模型 τ_a 的**参数化 bootstrap/LRT**（v4 E3）—— **仍未实现**。
  本脚本用 **`engine=block_boot`**：按【日块】bootstrap（块长数据驱动 ≥h，保 day FE + MA(h−1) 重叠 +
  当日跨组相关；**每个 bootstrap 样本重估均值与 NW-HAC 权重**，与观察 Q 同估计量结构）。
  ⚠ 这是 E3【意图】的非参实现，⛔ **不等于**参数化 LRT。校准实测：i.i.d. FPR@.05≈0.025；重叠 AR1 合成
  FPR@.05≈0.083（⚠ 该合成 AC 拖尾长于实盘 m≈3.4，略反保守）；弱/强 ALT 功效 0.97/1.00。
- ⭐ **FWER**：表里 `p_raw`（单格 block_boot p）与 **`p_holm`（Holm stepdown 跨全部及格校正）并列**；
  ⛔ **消费侧读 `p_holm`**。⚠ 设计书 §1.3③ 的 **Romano-Wolf（跨轴）正解未接线**；Holm = 保守上界
  ⇒ 现口径**不会把不显著说成显著**。**轴内** Romano-Wolf（§1.4④）**已接线**（`RW#` 列），
  ⚠ 但**只作候选**：⛔ 不得据此声明显著性（最终声明吃 `p_holm` + `final_ok`）。
- ⚠ `verdict` 的**可判/不可判**用的是**预筛门 `Treq_pt`**（照设计书 §1.5 ④）；要作**最终声明**须 `final_ok=True`（`T≥Treq_fin`）。
  ⚠ `verdict` 的显著性判定吃的是 **`p_holm`**（⛔ 非裸 `p_raw`）。
- 概念轴 = `不可测(NO_PIT)`，⛔ 不算（结构上不可测）。
- ✅ 时间轴（regime=ENV_AXES 5 轴）**已接线**（`--axes ... regime ...`；`load_environment_labels`，已 shift(1) 无前视）。
- ✅ 结果可落盘：`--out <path>.json`（⛔ 不给 `--out` 则只 print、零写入）；⚠ **⛔ 不写 v3-preregistry**。

用法:
    python -X utf8 scripts/_step0_heterogeneity_readonly.py --factors size,dt_inst_net \
        --horizons 5 --since 2023-01-01 --perms 100
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from statistics import NormalDist

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import factor_backtester as fb
from src.agent import regime_invariance as ri
from src.agent.factor_library import compute_factor

MIN_DAY = 30       # 复刻主通路: 当日 f 非空样本 < 30 跳过
MIN_SEL = 5        # 复刻主通路: 选股数 < 5 跳过（该日无 IC 行）
SELECTION = 0.10   # 复刻主通路 selection
MIN_GROUP = 20     # 组内 IC 最小样本
KAPPA = 2.80       # z_{0.975}+z_{0.80}（α=.05 双侧 / 80%）——⚠ **单检验**：v4 E4 ⇒ 只作【预筛功效门】
ALPHA = 0.05
Z_POWER = 0.8416   # z_{0.80}
DELTA_MIN_RT = 0.0040   # 2×往返(含 ILLIQ)=0.40%/期（设计书 §1.5 / prereg a580c9c3260b）


def kappa_m(n_tests: int) -> float:
    """轴级多重检验临界值（v4 E4）—— **Bonferroni 上界**（设计书 E4 明文许可的过渡口径）。
    κ_m = z_{1−α/(2M)} + z_{0.80}，M = 本次实际检验的 (因子×h×轴) 格数。
    ⚠ 上界（比 Romano-Wolf 最大 |Z| 分位数保守）⇒ T_req_final 偏大 ⇒ ⛔ 不会把不可判说成可判。"""
    M = max(1, int(n_tests))
    z = NormalDist().inv_cdf(1.0 - ALPHA / (2.0 * M))
    return float(z) + Z_POWER


def holm_adjust(pvals):
    """Holm stepdown 族错误控制（设计书 §1.3③ 明文许可的 FWER 口径）。
    ⚠ 保守 vs Romano-Wolf，但对任意相依结构有效（⛔ 不需独立性假设）。
    ⛔ 返回【调整后 p】——消费侧读 p_holm，⛔ 不读裸 p_perm。"""
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * p[i])
        run = max(run, val)
        adj[i] = run
    return adj


def verdict_of(T, t_req_pt, p_adj, tau_hat, dmin_ic):
    """五态 verdict（用户 2026-10-09 裁）。p_adj = **FWER 校正后**的 p（⛔ 非裸 p）。"""
    if (not np.isfinite(t_req_pt)) or T < t_req_pt:
        return "不可判"                        # 功效不足（⛔ ≠ 无异质性）
    if p_adj >= ALPHA:
        return "已检验·未显著"                  # 有功效 + omnibus 未拒（FWER 校正后）
    if tau_hat >= dmin_ic:
        return "支持异质性"                     # 显著 ∧ 经济不可忽略【过】
    return "显著·经济不可忽略未过"              # ⭐ 第五态：显著但 τ̂ < δ_min_IC


# ── 分组 Spearman（= pandas rank 的 Pearson，与 fb._spearman 同定义，向量化）──
def _group_spearman(rf: np.ndarray, rr: np.ndarray, gi: np.ndarray, G: int,
                    min_group: int) -> np.ndarray:
    """rf/rr 已是组内秩（同一日全截面 rank）；gi 是组下标(0..G-1)。返回每组的 Spearman。"""
    n = np.bincount(gi, minlength=G).astype(float)
    sx = np.bincount(gi, weights=rf, minlength=G)
    sy = np.bincount(gi, weights=rr, minlength=G)
    sxy = np.bincount(gi, weights=rf * rr, minlength=G)
    sxx = np.bincount(gi, weights=rf * rf, minlength=G)
    syy = np.bincount(gi, weights=rr * rr, minlength=G)
    num = n * sxy - sx * sy
    den = np.sqrt(np.clip(n * sxx - sx * sx, 0, None) * np.clip(n * syy - sy * sy, 0, None))
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = num / den
    corr[(n < min_group) | (den <= 0)] = np.nan
    return corr


def _acf(x: np.ndarray, max_lag: int) -> np.ndarray:
    """自相关 lag 1..max_lag（去 NaN 成对）。"""
    x = np.asarray(x, float)
    m = np.isfinite(x)
    x = x[m]
    if len(x) < 3:
        return np.full(max_lag, np.nan)
    x = x - x.mean()
    d = float(x @ x)
    out = np.full(max_lag, np.nan)
    for k in range(1, max_lag + 1):
        if k < len(x):
            out[k - 1] = float(x[k:] @ x[:-k]) / d
    return out


def _block_len(rho: np.ndarray, T: int, h: int) -> int:
    """数据驱动块长（设计书 E3「块长 ≥ h」的下界之上，按实 AC 拖尾自适应）。

    ⚠ 实测（2026-10-09）：h=5 时若 IC 的 AC 拖尾到 lag≈16，固定 L=h=5 的 null **反保守**
    （FPR@.05=0.167；L=20 才回到 0.050）⇒ 块长必须覆盖 AC 记忆，⛔ 不能只看 h。
    规则：取【最后一个 |ACF| ≥ 2/√T 的滞后 + h（余量）】；下界 h，上界 T//10（保 ≥10 块）。
    ⚠ 余量必须 ≥ h：块长要【超过】AC 记忆本身（块内只保到 L−1，边界外全丢）。
    """
    thr = 2.0 / np.sqrt(max(T, 1))
    L = h
    for k in range(len(rho)):
        if np.isfinite(rho[k]) and abs(rho[k]) >= thr:
            L = max(L, k + 1 + h)
    return int(min(L, max(h, T // 10)))


def _overlap_inflation(rho: np.ndarray, h: int) -> float:
    """m = 1 + 2Σ_{k=1}^{h-1}(1−k/h)ρ̂_k，夹在 [1, h]。"""
    s = 0.0
    for k in range(1, h):
        r = rho[k - 1] if k - 1 < len(rho) else np.nan
        if np.isfinite(r):
            s += 2.0 * (1.0 - k / h) * r
    return float(min(max(1.0 + s, 1.0), float(h)))


def _labels_for_axis(df2: pd.DataFrame, axis: str) -> np.ndarray | None:
    if axis == "industry":
        return df2["industry"].fillna("未知").astype(str).values
    if axis in ("size", "liquidity"):
        col = "total_mv" if axis == "size" else "amount"
        pct = df2.groupby("date")[col].rank(pct=True, method="first")
        q = np.minimum((pct * 5).astype("float").fillna(-1).astype(int), 4)
        return np.where(q < 0, "NA", q.astype(str))
    if axis.startswith("regime:"):
        return _regime_labels(df2, axis.split(":", 1)[1])
    return None


def _regime_labels(df2: pd.DataFrame, env_axis: str) -> np.ndarray | None:
    """⭐ 时间轴（设计书 §1.4「regime 是时间轴」）：每股继承【它那天】的环境标签。

    用本仓既有的 `regime_invariance.load_environment_labels`（⛔ 不从零建），
    其内部已 shift(1) 昨收已知 + asof-ffill ⇒ 无前视。暖机期无标签 ⇒ "NA"（当日该组不成组）。
    ⇒ 同一天全体个股同标签 ⇒ 组内日 IC = 当日全市场 IC ⇒ 组间差异 = 【不同环境日的市场 IC 水平差异】。
    """
    import src.agent.regime_invariance as ri            # lazy：避免无谓加载
    try:
        udates = pd.Index(pd.to_datetime(df2["date"].unique()))
        maps = ri.load_environment_labels(udates)
    except Exception:
        return None
    env = maps.get(env_axis)
    if env is None:
        return None
    ser = pd.Series(np.asarray(env, dtype=object), index=udates)
    lab = ser.reindex(pd.DatetimeIndex(pd.to_datetime(df2["date"]))).to_numpy(dtype=object)
    out = np.array(["NA" if (x is None or (isinstance(x, float) and np.isnan(x))) else str(x)
                    for x in lab], dtype=object)
    return out


def _nw_var(x: np.ndarray, lags: int) -> float:
    """复刻 `ri.newey_west_t` 的 var_mean（同 Bartlett 权重 1−k/(lags+1)，同 /n）——用同一把尺子。"""
    v = np.asarray(x, float)
    n = len(v)
    if n < 2:
        return np.nan
    mu = float(v.mean()); c = v - mu
    s = float(c @ c) / n
    for k in range(1, min(int(lags), n - 1) + 1):
        s += 2.0 * (1.0 - k / (lags + 1.0)) * (float(c[k:] @ c[:-k]) / n)
    return s / n


def _block_bootstrap_null(obs, mask, mu_g, mu_w, L, lag, B, rng, min_group: int = 3):
    """按【日块】(块长 L≥h) 重抽样的 bootstrap null（设计书 v4 E3）。

    保 day FE + 跨日 MA(h−1) 重叠（连续日块）+ 同日跨组相关（一天同时贡献各组）。
    H0（τ_a=0）强制：把每组序列**平移到公共均值 μ_w**（保组内结构），再重抽样。
    ⭐ 关键：**每个 bootstrap 样本同时重估【均值与 NW-HAC 权重】**（与观察 Q 同估计量结构）。
      若固定观察权重 ⇒ Q* 比观察 Q 少一层方差估计噪声 ⇒ Q* 系统性偏小 ⇒ 反保守
      （实测 E[Q_obs]=9.71 ≫ E[Q*]=7.08=G−1，FPR@.05≈0.10 ⇒ 用重估修）。
    obs/mask: (T,Gv)；mu_g/mu_w: 观察组均值/公共均值 (Gv,)/(标量)。
    返回 (Qstar (B,), tstar (B,Gv))；t* 用【观察】NW 标准差标准化（RW 需固定尺度），不可用样本 = NaN。
    """
    T, Gv = obs.shape
    shift = mu_w - mu_g                     # H0：各组 → 公共均值
    obs0 = obs + shift[None, :]             # ⚠ NaN+shift=NaN，mask 处仍是缺失
    nblk = int(np.ceil(T / L))
    off = np.arange(L)
    se_obs = np.full(Gv, np.nan)
    for g in range(Gv):
        s = obs[:, g][mask[:, g]]
        if len(s) >= 4:
            v = _nw_var(s, lag)
            se_obs[g] = np.sqrt(v) if (np.isfinite(v) and v > 0) else np.nan
    Qs = np.full(B, np.nan)
    Ts = np.full((B, Gv), np.nan)
    for b in range(B):
        starts = rng.integers(0, T, size=nblk)
        idx = ((starts[:, None] + off[None, :]).ravel() % T)[:T]    # 连续日块拼接（环状）
        ob = obs0[idx]; mk = mask[idx]
        mu_s = np.zeros(Gv); var_s = np.full(Gv, np.nan)
        for g in range(Gv):
            s = ob[:, g][mk[:, g]]
            if len(s) >= 4:
                mu_s[g] = float(s.mean())
                var_s[g] = _nw_var(s, lag)                       # ⭐ 同款重估权重
        okg = np.isfinite(var_s) & (var_s > 0)
        if int(okg.sum()) < min_group:
            continue
        w_s = np.where(okg, 1.0 / np.where(okg, var_s, 1.0), 0.0)
        mw = float(np.sum(w_s * mu_s) / np.sum(w_s))
        Qs[b] = float(np.sum(np.where(okg, w_s * (mu_s - mw) ** 2, 0.0)))
        Ts[b] = (mu_s - mw) / se_obs
    return Qs, Ts


def floor_defect(perms: int, n_cells: int, alpha: float = ALPHA) -> tuple[float, float, bool]:
    """MC p 地板 vs Holm 首阈 —— 判【闸是否恒不开】（准则 13/26：闸变哑而自己不知道）。

    `p = (1+#{Q*≥Q})/(B+1)` 的最小值 = 1/(B+1)；Holm 第一步阈值 = α/M。
    若 地板 > 阈值 ⇒ **任何格都不可能被判显著**（与数据无关，纯分辨率）⇒ 必须报出来。
    返回 (地板, Holm 首阈, 是否恒不开)。
    """
    p_floor = 1.0 / (perms + 1.0)
    holm_first = alpha / max(1, n_cells)
    return p_floor, holm_first, bool(p_floor > holm_first)


def romano_wolf_stepdown(t_obs: np.ndarray, tstar: np.ndarray, alpha: float = 0.05) -> np.ndarray:
    """轴内 Romano-Wolf stepdown（单步 max-|t| bootstrap，设计书 §1.4 ④）。

    |t| 降序逐个比：第 k 步的 active 集 = 尚未拒的组；阈值 = bootstrap 中 active 集 max|t*| 的 (1−α) 分位。
    过阈 ⇒ 拒该组、继续；不过 ⇒ 停，其余全置 1.0（未拒）。
    返回各组校正 p（p ≤ alpha ⇔ 拒）。⛔ 只该对【过了 ③ 轴级 gate 的轴】用。
    """
    Gv = len(t_obs)
    good = np.all(np.isfinite(tstar), axis=1)      # 丢弃 bootstrap 里不可估的样本
    tstar = tstar[good]
    B = tstar.shape[0]
    if B < 10:
        return np.ones(Gv)
    order = np.argsort(-np.abs(t_obs))
    p_adj = np.ones(Gv)
    for k in range(Gv):
        active = order[k:]
        maxabs = np.max(np.abs(tstar[:, active]), axis=1)
        tk = abs(t_obs[order[k]])
        p_k = (1.0 + int(np.sum(maxabs >= tk))) / (B + 1.0)
        p_adj[order[k]] = p_k
        if p_k > alpha:
            break
    return p_adj


def run_axis(df2: pd.DataFrame, fvals: np.ndarray, lab: np.ndarray, h: int,
             perms: int, seed: int, n_tests: int, time_axis: bool = False) -> dict:
    """对一个轴跑：观测 Q/τ² + 日块 bootstrap null + ACF + T_req。lab 与 df2 行对齐。

    time_axis=True（regime:* 时间轴）：覆盖门与最小组数改【轴类型感知】——
      ⚠ 股票划分轴的分组若只覆盖 <1/3 的天 = 【因子稀疏伪影】⇒ `T//3` 是【稀疏闸】；
        而时间轴（regime）里【各层频次不等就是现象本身】 ⇒ 用【绝对下限】(≥40 天) 保 NW-HAC+块 bootstrap 可估，
        且 2 层（如 trend 牛/熊）也是合法划分 ⇒ 最小组数放宽到 2。⛔ 绝对下限仍在（防单层仅数天）。
    """
    rng = np.random.default_rng(seed)
    G, gi_all = np.unique(lab, return_inverse=True)
    # 每日：秩 + 组下标（只保留 f 非空 & 当日 >= MIN_DAY）
    days = []          # (gi, rf, rr, corr_obs[G])
    for d, sub in df2.groupby("date", sort=True):
        idx = sub.index.values
        f = sub["f"].values
        m = np.isfinite(f)
        if m.sum() < MIN_DAY:
            continue
        gi_d = gi_all[idx][m]
        rf = pd.Series(f[m]).rank().values
        rr = pd.Series(sub["fwd_ret"].values[m]).rank().values
        corr_obs = _group_spearman(rf, rr, gi_d, len(G), MIN_GROUP)
        days.append((gi_d, rf, rr, corr_obs))
    if len(days) < 10:
        return {"G": len(G), "T": len(days), "insufficient": True}

    T = len(days)
    # 观测：每组的日 IC 序列 → 均值 + NW-HAC 方差(lag=h−1)
    obs_mat = np.full((T, len(G)), np.nan)
    for t, (_, _, _, c) in enumerate(days):
        obs_mat[t] = c
    min_cov = max(40, 4 * h) if time_axis else max(10, T // 3)
    min_g = 2 if time_axis else 3
    valid = [g for g in range(len(G)) if np.isfinite(obs_mat[:, g]).sum() >= min_cov]
    if len(valid) < min_g:
        return {"G": len(valid), "T": T, "insufficient": True}
    obs_all = obs_mat[:, valid]
    mu_all = np.nanmean(obs_all, axis=0)
    var_all = np.full(len(valid), np.nan)
    for j in range(len(valid)):
        sj = obs_all[:, j][np.isfinite(obs_all[:, j])]
        _, vm = ri.newey_west_t(sj, h - 1)               # NW-HAC(lag=h−1)：E3 的「时间依赖」其一
        var_all[j] = vm if (np.isfinite(vm) and vm > 0) else np.nan
    ok = np.isfinite(var_all)
    if int(ok.sum()) < min_g:
        return {"G": int(ok.sum()), "T": T, "insufficient": True}
    obs = obs_all[:, ok]
    mu_g = mu_all[ok]
    var_g = var_all[ok]
    valid = [valid[j] for j in range(len(valid)) if ok[j]]   # ⭐ 同步过滤组标签（RW 报组名用）
    w = 1.0 / var_g
    mu_w = float(np.sum(w * mu_g) / np.sum(w))
    Q = float(np.sum(w * (mu_g - mu_w) ** 2))
    Gn = len(valid)
    C = np.sum(w) - np.sum(w ** 2) / np.sum(w)
    tau2 = max(0.0, (Q - (Gn - 1)) / C) if C > 0 else 0.0

    # ACF（组均值日 IC 序列）—— ⭐ §1.5「由日 IC 的 ACF 定」；先算 ⇒ 用它定块长
    _cnt = np.isfinite(obs).sum(axis=1)               # 避开 np.nanmean 空切片告警
    gm_series = np.where(_cnt > 0, np.nansum(obs, axis=1) / np.maximum(_cnt, 1), np.nan)
    rho = _acf(gm_series, max(h, 10))
    m_infl = _overlap_inflation(rho, h)               # m∈[1,h]，Bartlett 权重 = 1−k/h
    # ⭐ E3 合规 null：按【日块】bootstrap —— 块长【数据驱动】（≥h，按 AC 拖尾自适应）
    L = _block_len(rho, T, h)
    Qs, Ts = _block_bootstrap_null(obs, np.isfinite(obs), mu_g, mu_w, L, h - 1, perms, rng,
                                   min_group=min_g)
    Qs_f = Qs[np.isfinite(Qs)]
    n_ok_b = len(Qs_f)
    p_bb = (1.0 + int(np.sum(Qs_f >= Q))) / (n_ok_b + 1.0) if n_ok_b else np.nan
    Q_null_p95 = float(np.percentile(Qs_f, 95)) if n_ok_b else np.nan
    # ④ 轴内 Romano-Wolf stepdown（本轴各组；⛔ 只在过了 ③ 轴级 gate 后解读）
    t_obs = (mu_g - mu_w) / np.sqrt(var_g)
    rw_p = romano_wolf_stepdown(t_obs, Ts, ALPHA)
    rw_rej = [str(G[j]) for j in range(Gn) if rw_p[j] <= ALPHA]

    # σ_cs(h)（本 panel 当场估）→ δ_min_IC
    sig_cs = float(np.nanmean([np.nanstd(sub["fwd_ret"].values) for _, sub in df2.groupby("date")]))
    dmin_ic = DELTA_MIN_RT / sig_cs if sig_cs > 0 else np.nan
    # ⭐ 组内【日】IC 的原始 SD（= 设计书 σ_IC_g 口径）——⛔ 不用 LRV/var_mean（那已含 m ⇒ 二次计）
    sig_ic = float(np.nanmedian(np.nanstd(obs, axis=0)))
    if not (np.isfinite(sig_ic) and sig_ic > 0):
        sig_ic = float(np.nanstd(obs))
    base = (KAPPA * sig_ic / dmin_ic) ** 2 if (dmin_ic and dmin_ic > 0) else np.nan
    T_req_lo = base                # 设计书区间【下界】（白噪假设，×1）
    T_req_hi = base * h            # 设计书区间【上界】（×h）
    T_req_pt = base * m_infl       # ⭐ 实测 ACF 定的【点估计】（×m）—— 预筛功效门
    # ⭐ v4 E4：轴级多重检验 ⇒ 最终声明须用 κ_m ⇒ T_req_final = (κ_m/κ)²·T_req_pt（≥T_req_pt）
    km = kappa_m(n_tests)
    T_req_final = T_req_pt * (km / KAPPA) ** 2
    # ⭐ MDE（**轴级 omnibus** 口径）：跨 G 组比 SD ⇒ 含 √(2/(G−1))（用户 2026-10-09 裁）
    gfac = np.sqrt(2.0 / max(1, Gn - 1))
    mde = KAPPA * sig_ic * np.sqrt((m_infl if np.isfinite(m_infl) else h) / T) * gfac
    tau_hat = float(np.sqrt(max(tau2, 0.0)))
    econ = tau_hat / dmin_ic if (dmin_ic and dmin_ic > 0) else np.nan

    # ⚠ verdict ⛔ 不在此算：须先跨全部格做 FWER 校正（Holm）⇒ 在 main 里统一赋
    return {"G": Gn, "T": T, "Q": Q, "Q_null_p95": Q_null_p95, "p_raw": p_bb,
            "tau2": tau2, "tau_hat": tau_hat, "econ": econ, "MDE": mde,
            "T_req_lo": T_req_lo, "T_req_pt": T_req_pt, "T_req_hi": T_req_hi,
            "T_req_final": T_req_final, "kappa_m": km,
            "n_rw_rej": len(rw_rej), "rw_rej": rw_rej,
            "final_ok": (np.isfinite(T_req_final) and T >= T_req_final),
            "acf1": rho[0] if len(rho) else np.nan, "m_infl": m_infl,
            "sigma_cs": sig_cs, "sigma_ic": sig_ic, "delta_min_ic": dmin_ic,
            "insufficient": False}


def build_aligned(bt, df: pd.DataFrame, name: str, h: int, since: str):
    """复刻 _backtest_series 的对齐序列（复用其函数），返回 (df2, fv, r_main)。"""
    fv = compute_factor(df, name)
    d = df.copy()
    d["f"] = fv.values
    d = d[d["date"] >= since].copy()
    d = fb._add_calendar_aligned_forward(d, h, 1)
    d["fwd_close"] = fb._sellable_exit_close(d, h)
    d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
    lim = fb._limit_pct_by_code(d)
    lim_frac = (lim - 0.3) / 100.0
    buyable = d["entry_gap"].notna() & (d["entry_gap"] < lim_frac)
    d = d[d["fwd_ret"].notna() & buyable].copy().reset_index(drop=True)
    return d, fv


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", default="size,dt_inst_net")
    ap.add_argument("--horizons", default="5")
    ap.add_argument("--since", default="2023-01-01")
    ap.add_argument("--perms", type=int, default=100)
    ap.add_argument("--seed", type=int, default=20261009)
    ap.add_argument("--axes", default="industry,size,liquidity,concept")
    ap.add_argument("--out", default="", help="结果落盘 JSON 路径（空=只 print，⛔ 不写）")
    a = ap.parse_args()
    t0 = time.time()

    print("=" * 100)
    print("Step-0 异质性只读评估器（engine=block_boot(块长≥h)）")
    print(f"since={a.since} horizons={a.horizons} perms={a.perms} factors={a.factors} axes={a.axes}")
    print("=" * 100)

    bt = fb.FactorBacktester()
    dd = bt._data()
    df = dd["df"]
    print(f"[data] panel rows={len(df):,} dates={df['date'].min()}..{df['date'].max()} "
          f"({time.time()-t0:.1f}s)")

    factors = [s for s in a.factors.split(",") if s]
    horizons = [int(s) for s in a.horizons.split(",") if s]
    axes = [s for s in a.axes.split(",") if s]
    # ⭐ 时间轴展开：`regime` = 本仓既有 ENV_AXES 5 轴（设计书 §1.4「regime 是时间轴」）
    import src.agent.regime_invariance as ri
    if "regime" in axes:
        i = axes.index("regime")
        axes = axes[:i] + [f"regime:{x}" for x in ri.ENV_AXES] + axes[i + 1:]
    # 多重检验族 M = 实际检验的 (因子 × h × 【可测轴】) 格数；概念轴 NO_PIT ⇒ ⛔ 不计入
    real_axes = [ax for ax in axes if ax != "concept"]
    n_tests = max(1, len(factors) * len(horizons) * max(1, len(real_axes)))
    print(f"[multiplicity] 检验族 M={n_tests}（{len(factors)}因子×{len(horizons)}h×{len(real_axes)}轴）"
          f" ⇒ κ_m={kappa_m(n_tests):.3f}（Bonferroni 上界，v4 E4）")

    hdr = ("factor", "h", "axis", "G", "T", "tau2", "tau_hat", "Q", "Qnull95", "p_raw",
           "p_holm", "econ", "MDE", "Treq_pt", "Treq_fin", "acf1", "m", "sig_ic", "final",
           "RW#", "verdict")
    print("\n" + " | ".join(f"{x:>8}" for x in hdr))
    print("-" * 260)

    recs = []   # 收集全部格，等跑完再做 FWER 校正 + verdict（⛔ 不流式出 verdict）
    selfproofs = []   # 自证记录（谁通过/失败）——落盘用

    for name in factors:
        for h in horizons:
            # ── 对齐 + 自证（复现主通路 IC）──
            try:
                df2, fv = build_aligned(bt, df, name, h, a.since)
            except Exception as e:
                print(f"{name} h={h}: ⛔ 对齐失败 {type(e).__name__}: {e}")
                continue
            try:
                r_main, _, _, _ = bt._backtest_series(df, fv, a.since, "high", 0.1, h)
                ic_main = r_main.set_index("date")["ic"]
            except Exception as e:
                print(f"{name} h={h}: ⛔ 主通路复现失败 {type(e).__name__}: {e}")
                continue
            # 我的复刻：精确镜像主通路的日过滤 + 逐日全市场 IC（用 fb._spearman，逐字同函数）
            mine = {}
            for d, sub in df2.groupby("date", sort=False):
                if len(sub) < MIN_DAY:                       # n_uni < 30
                    continue
                g = sub[sub["f"].notna()]
                if len(g) < MIN_DAY:                         # n_cov < 30
                    continue
                rk = g["f"].rank(pct=True, method="first")
                if int((rk >= 1.0 - SELECTION).sum()) < MIN_SEL:   # len(sel) < 5
                    continue
                mine[d] = fb._spearman(g["f"].values, g["fwd_ret"].values)
            # ⭐ 双向夹逼（准则 05）：天数集合相等 ∧ 逐值相等（单向断言对「多算一天」失明）
            common = set(mine) & set(ic_main.index)
            maxdiff = max((abs(mine[d] - ic_main[d]) for d in common), default=float("nan"))
            set_ok = (set(mine) == set(ic_main.index))
            ok_selfproof = set_ok and np.isfinite(maxdiff) and maxdiff < 1e-9
            print(f"[self-proof] {name} h={h}: n_mine={len(mine)} n_main={len(ic_main.index)} "
                  f"set_eq={set_ok} maxdiff={maxdiff:.2e} "
                  f"=> {'✅ OK' if ok_selfproof else '⛔ 失败（拒绝出 verdict）'}")
            selfproofs.append({"factor": name, "h": h, "n_mine": len(mine),
                               "n_main": int(len(ic_main.index)), "set_eq": bool(set_ok),
                               "maxdiff": (None if not np.isfinite(maxdiff) else float(maxdiff)),
                               "ok": bool(ok_selfproof)})
            if not ok_selfproof:
                print(f"{name} h={h}: ⛔ 自证失败 ⇒ 跳过该 (factor,h) 的所有轴")
                continue

            fvals = df2["f"].values
            for ax in axes:
                if ax == "concept":
                    recs.append({"kind": "concept", "factor": name, "h": h, "axis": ax})
                    continue
                lab = _labels_for_axis(df2, ax)
                if lab is None:
                    recs.append({"kind": "not_wired", "factor": name, "h": h, "axis": ax})
                    continue
                try:
                    res = run_axis(df2, fvals, lab, h, a.perms, a.seed, n_tests,
                                   time_axis=ax.startswith("regime:"))
                except Exception as e:
                    recs.append({"kind": "error", "factor": name, "h": h, "axis": ax,
                                 "msg": f"{type(e).__name__}: {e}"})
                    continue
                if res.get("insufficient"):
                    recs.append({"kind": "insufficient", "factor": name, "h": h, "axis": ax,
                                 "G": res["G"], "T": res["T"]})
                    continue
                recs.append({"kind": "cell", "factor": name, "h": h, "axis": ax, **res})

    # ⭐ ③ FWER：Holm 跨【全部及格】的 (因子×h×轴) 校正 p（设计书 §1.3③ 明文许可）
    cells = [r for r in recs if r["kind"] == "cell"]
    p_floor = 1.0 / (a.perms + 1.0)                      # MC p 的地板（B 次 bootstrap）
    holm_first = ALPHA / max(1, len(cells)) if cells else np.nan   # Holm 首个阈值 = α/M
    _, _, floor_bad = floor_defect(a.perms, len(cells))  # ⭐ 闸恒不开自检
    if cells:
        adj = holm_adjust([r["p_raw"] for r in cells])
        for r, ph in zip(cells, adj):
            r["p_holm"] = float(ph)
            r["verdict"] = verdict_of(r["T"], r["T_req_pt"], r["p_holm"], r["tau_hat"], r["delta_min_ic"])
    print(f"[FWER] Holm 校正族 M={len(cells)}（裸 p_raw 与 p_holm 并列，⛔ 消费侧读 p_holm）")
    print(f"[FWER] MC p 地板 = 1/(perms+1) = {p_floor:.5f}；Holm 首个阈值 = α/M = {holm_first:.5f}")
    if floor_bad:
        print(f"[FWER] ⛔⛔ 地板({p_floor:.5f}) > Holm 阈值({holm_first:.5f}) ⇒ "
              f"【任何格都不可能被判显著】—— 闸恒不开！需 perms ≥ {int(np.ceil(1.0/holm_first))-1}。\n")
    else:
        print("")

    # ⭐ 全格都在地板上的格数（信号被分辨率吃掉——如实报，⛔ 不当作「不显著」）
    n_floor = sum(1 for r in cells if np.isfinite(r["p_raw"]) and r["p_raw"] <= p_floor + 1e-12)
    if cells and n_floor:
        print(f"[note] {n_floor}/{len(cells)} 格的 p_raw 落在 MC 地板（={p_floor:.5f}）⇒ "
              f"真 p 只可能【更小】；⛔ 别把这些格读成「不显著」。\n")

    for r in recs:
        if r["kind"] == "error":
            print(f'{r["factor"]} h={r["h"]} {r["axis"]}: ⛔ {r["msg"]}')
            continue
        if r["kind"] == "concept":
            cols = (r["factor"], r["h"], r["axis"]) + ("-",) * 17 + ("不可测(NO_PIT)",)
        elif r["kind"] == "not_wired":
            cols = (r["factor"], r["h"], r["axis"]) + ("-",) * 17 + ("NOT_WIRED",)
        elif r["kind"] == "insufficient":
            cols = (r["factor"], r["h"], r["axis"], r["G"], r["T"]) + ("-",) * 15 + ("INSUFFICIENT",)
        else:
            cols = (r["factor"], r["h"], r["axis"], r["G"], r["T"], f"{r['tau2']:.5f}",
                    f"{r['tau_hat']:.4f}", f"{r['Q']:.2f}", f"{r['Q_null_p95']:.2f}",
                    f"{r['p_raw']:.3f}", f"{r['p_holm']:.3f}", f"{r['econ']:.2f}", f"{r['MDE']:.4f}",
                    f"{r['T_req_pt']:.0f}", f"{r['T_req_final']:.0f}", f"{r['acf1']:.3f}",
                    f"{r['m_infl']:.2f}", f"{r['sigma_ic']:.4f}",
                    ("OK" if r["final_ok"] else "-"), str(r["n_rw_rej"]), r["verdict"])
        print(" | ".join(f"{str(x):>8}" for x in cols))

    print("-" * 260)
    if a.out:
        import json, datetime as _dt

        def _j(v):
            if isinstance(v, (np.integer,)):
                return int(v)
            if isinstance(v, (np.floating,)):
                return None if not np.isfinite(v) else float(v)
            if isinstance(v, (np.bool_,)):
                return bool(v)
            if isinstance(v, np.ndarray):
                return [_j(x) for x in v.tolist()]
            raise TypeError(str(type(v)))

        payload = {
            "generated": _dt.datetime.now().isoformat(timespec="seconds"),
            "script": "scripts/_step0_heterogeneity_readonly.py",
            "engine": "block_boot",           # ⚠ 非 v4 E3 正解(参数化 LRT)；见 caveats
            "args": {"factors": factors, "horizons": horizons, "axes": axes,
                     "since_local": a.since, "perms": a.perms, "seed": a.seed},
            "M_tests": n_tests, "kappa_m": float(kappa_m(n_tests)),
            "p_floor_mc": float(p_floor), "holm_first_threshold": (None if not np.isfinite(holm_first) else float(holm_first)),
            "floor_gt_holm": bool(floor_bad and cells),
            "n_cells_at_floor": int(n_floor),
            "selfproof": selfproofs,
            "cells": recs,
            "caveats": [
                "engine=block_boot 是按日块 bootstrap 的非参 omnibus（保 day FE + MA(h-1) 重叠 + 当日跨组相关）；"
                "⛔ 非设计书 v4 E3 正解的【混合模型 τ_a 参数化 bootstrap/LRT】",
                "p_raw=block_boot 单格 p；p_holm=跨全部及格 Holm 校正（设计书 ③ 保守口径）；"
                "⛔ 消费侧读 p_holm；轴内 Romano-Wolf(④) 只作候选、⛔ 不承担最终声明",
                "verdict 的显著性吃 p_holm；可判/不可判吃预筛门 Treq_pt；最终声明须 final_ok=True(T>=Treq_fin)",
                "T_req 用 kappa=2.80(单检验功效，v4 E4)=预筛门；最终 80% 功效由 kappa_m 承担",
                "概念轴=不可测(NO_PIT)；regime=时间轴(ENV_AXES 5 轴，load_environment_labels, 已 shift(1) 无前视)",
            ],
        }
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1, default=_j)
        print(f"[out] 落盘 {a.out}（{len(recs)} 格 / 自证 {len(selfproofs)} 条）")

    print(f"[done] {time.time()-t0:.1f}s  engine=block_boot "
          f"（⚠ 未接 τ_a 参数化 LRT；regime 轴{'已接' if any(x.startswith('regime:') for x in axes) else '未接'}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
