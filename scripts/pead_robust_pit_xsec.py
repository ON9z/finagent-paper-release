# -*- coding: utf-8 -*-
"""轮 104 · ⭐ **最关键的一条**：主口径的标准化/分位是否含【截面前视】？（DeepSeek 判「是真的」）

## 被怀疑的机制（一手读源码，⛔ 非转述）

`pead_event_study.standardize()`（`:305`）的 winsorize(1/99) / 稳健 z（中位数·MAD）
都在 `(公告月 × 行业)` 组内算，而 `q5`（`:334`）是**按 `公告月` 内秩**分的。
⇒ 一个 **4 月 5 日**公告的事件，它的 z 与分位**用到了 4 月 28 日才公告的同行**。

## 本工具的 PIT-safe 对照（⛔ 不改主口径、⛔ 不改结果文件）

对每个事件：参数与分位分布**只用【本月之前】的信息** ——
cohort = 同行业 ∧ `pub_date` 严格早于【本月】的**最近 12 个日历月**的事件（滚动历史窗口）。
  · `z = (x − med_cohort) / (1.4826 · MAD_cohort)`（⚠ 本变体**不做 winsorize** ⇒ 见下）
  · `q5 = ceil( rank_cohort(x) / n_cohort × 5 )`，夹到 1..5（= 相对【上一年同业】的横截面分位）
回退：同行业 cohort < 30 ⇒ 改用【全行业】的同一时间窗（⛔ 逐级计数上报，不静默）。

⚠ **已知的两处与主口径不同**（必须先说清，否则读不懂差从哪来）：
  ① 本变体**不做 winsorize** —— 因为 PIT 的 1/99 分位会形成「参数依赖参数」的链；
     稳健 z 本身已抗离群。⭐ 这是**我得说出来的**取舍，⛔ 不是「等价」。
  ② 分位的**参照系不同**：主口径 = 本月同业，本变体 = 过去 12 个月同业。
     ⇒ 两者不该逐行相等，只该问「**前漂还在不在**」。

⭐ 本工具必须先在【冻结口径】上复现主脚本的 V2 +20 = +1.0571% 与 placebo +4.1187%，
   否则没有刻度（本仓实伤：刻度自检抓过两次口径打滑）。
"""
from __future__ import annotations

import sys
from pathlib import Path


def main():

    sys.path.insert(0, str(Path(r"C:/Users/<USER>\finagent\scripts")))

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    import numpy as np  # noqa: E402
    import pead_event_study as P  # noqa: E402

    HOR = (1, 5, 20, 60)
    TRAIL_MONTHS = 12
    MIN_COHORT = 30

    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev_all, _drop = P.build_events(dec, panel, st_set, None)

    branch = P.select_benchmark_branch(ev_all[ev_all["kept"]], panel)
    assert branch["branch"] == "all_market_ew", "⚠ 分支变了 ⇒ 中止"
    ew, _ixr, _used = P.build_bench(panel, branch["branch"])
    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))

    # ── A：冻结口径 ────────────────────────────────────────────────────────────
    ev_kept, _info = P.standardize(ev_all[ev_all["kept"]].copy())
    ev_kept = ev_kept.copy()
    ev_kept["q5_main"] = ev_kept["q5"].astype(float)


    def ar_table(e, qcol):
        e = e.copy()
        e["q5"] = e[qcol]
        for h in HOR:
            c, _ = P.compute_ar(e, panel, ew, 1, h, P.MIN_WIN_FRAC, "h%d" % h, flagset)
            e = e.join(c.set_index("ei"))
        cp, _ = P.compute_ar(e, panel, ew, P.PLACEBO_WIN[0], P.PLACEBO_WIN[1],
                             P.MIN_WIN_FRAC, "plac", flagset)
        e = e.join(cp.set_index("ei"))
        out = {}
        for h in HOR:
            col, nf = "car_h%d" % h, "nflag_h%d" % h
            base = e[col].notna()
            v2 = base & (~e["v2_blocked_t1"]) & (e[nf] == 0)
            r = {}
            for name, m in (("V1", base), ("V2", v2)):
                q5 = float(e.loc[m & (e.q5 == 5), col].mean())
                q1 = float(e.loc[m & (e.q5 == 1), col].mean())
                r[name] = (int(m.sum()), q5 - q1)
            out[h] = r
        pmask = e["car_plac"].notna() & (~e["v2_blocked_t1"]) & (e["nflag_plac"] == 0)
        pm = e.loc[pmask].groupby("q5")["car_plac"].mean().reindex([1, 2, 3, 4, 5])
        out["plac"] = (int(pmask.sum()), float(pm.get(5, np.nan) - pm.get(1, np.nan)),
                       [float(v) for v in pm.values])
        return out, e


    A, _ = ar_table(ev_kept, "q5_main")
    print("=== A 冻结口径 ===")
    print("  V2 +20 价差 %+.4f%%（冻结 +1.0571%%）· placebo %+.4f%%（冻结 +4.1187%%）"
          % (A[20]["V2"][1] * 100, A["plac"][1] * 100))

    # ── PIT 参数的 cohort 池（按 【月 × 行业】 预聚，再按事件取滚动窗）─────────
    d = ev_all.copy()
    d["ym"] = d["pub_date"].str[:7]
    d["ym_i"] = d["ym"].str[:4].astype(int) * 12 + d["ym"].str[5:7].astype(int)
    d = d.dropna(subset=["sue_raw"])

    pool_ind: dict[tuple[int, str], list] = {}
    pool_all: dict[int, list] = {}
    for (yi, ind), g in d.groupby(["ym_i", "ind"], sort=False):
        pool_ind.setdefault((yi, ind), []).append(g["sue_raw"].values)
        pool_all.setdefault(yi, []).append(g["sue_raw"].values)
    for k in pool_ind:
        pool_ind[k] = np.sort(np.concatenate(pool_ind[k]))
    for k in pool_all:
        pool_all[k] = np.sort(np.concatenate(pool_all[k]))

    # 滚动 12 个月 —— 用前缀和数组（按月合并）避免每个事件重拼
    months = np.array(sorted(pool_all.keys()))
    m_all = {yi: pool_all[yi] for yi in months}
    # 每个 (ym_i, ind) 的 12 个月合并池（只对出现过的键算一次）
    keys = sorted(pool_ind.keys())
    rolled: dict[tuple[int, str], np.ndarray] = {}
    for yi, ind in keys:
        lo = yi - TRAIL_MONTHS
        parts = [pool_ind[(m, ind)] for m in months if lo <= m < yi and (m, ind) in pool_ind]
        rolled[(yi, ind)] = np.sort(np.concatenate(parts)) if parts else np.array([])
    rolled_all: dict[int, np.ndarray] = {}
    for yi in np.unique([k[0] for k in keys]):
        parts = [pool_all[m] for m in months if yi - TRAIL_MONTHS <= m < yi]
        rolled_all[yi] = np.sort(np.concatenate(parts)) if parts else np.array([])

    n_t1 = n_t2 = n_drop = 0
    z_pit = np.full(len(ev_all), np.nan)
    q_pit = np.full(len(ev_all), np.nan)
    for pos, (yi, ind, x) in enumerate(zip(d["ym_i"].values, d["ind"].values, d["sue_raw"].values)):
        i = d.index[pos]
        pool = rolled.get((yi, ind), np.array([]))
        if len(pool) >= MIN_COHORT:
            n_t1 += 1
        else:
            pool = rolled_all.get(yi, np.array([]))
            if len(pool) >= MIN_COHORT:
                n_t2 += 1
            else:
                n_drop += 1
                continue
        med = float(np.median(pool))
        mad = float(np.median(np.abs(pool - med)))
        den = 1.4826 * mad
        z_pit[i] = (x - med) / den if den > 0 else 0.0
        rk = int(np.searchsorted(pool, x, side="right"))
        q_pit[i] = float(np.clip(np.ceil(rk / len(pool) * 5.0), 1, 5))

    print()
    print("=== PIT 变体的 cohort 回退计数（⛔ 不静默）===")
    print("  tier1 同业12个月      : %s" % format(n_t1, ","))
    print("  tier2 全行业12个月回退: %s" % format(n_t2, ","))
    print("  ⛔ 样本不足被丢弃     : %s" % format(n_drop, ","))

    ev_pit = ev_kept.copy()
    ev_pit["z_pit"] = z_pit[ev_pit.index]
    ev_pit["q5_pit"] = q_pit[ev_pit.index]
    cov = ev_pit["q5_pit"].notna()
    print("  去重后 %s 个事件里 PIT 分位可算 = %s（未覆盖 %s）"
          % (format(len(ev_pit), ","), format(int(cov.sum()), ","),
             format(int((~cov).sum()), ",")))
    ev_pit_ok = ev_pit[cov].copy()
    print("  PIT q5 分布: %s"
          % {int(k): int(v) for k, v in ev_pit_ok["q5_pit"].value_counts().sort_index().items()})

    # ── 两个口径的分位一致性（量「信号被改了多大」）────────────────────────────
    a = ev_pit_ok["q5_main"].values
    b = ev_pit_ok["q5_pit"].values
    agree = float((a == b).mean())
    # ⚠ 不自造相关尺子：用 pandas 自带 spearman（⛔ 不手写秩相关公式）
    rho = float(ev_pit_ok["z_main"].corr(ev_pit_ok["z_pit"], method="spearman"))
    extreme = float(((a == b) & np.isin(a, [1, 5])).mean())
    print()
    print("=== 信号本身被改了多少 ===")
    print("  q5 完全同档比例      = %.4f" % agree)
    print("  Spearman(z_main, z_pit) = %.4f" % rho)
    print("  只在极端档(1/5)同档比例 = %.4f" % extreme)

    # ── B：PIT 口径下的 AR ────────────────────────────────────────────────────
    B, _ = ar_table(ev_pit_ok, "q5_pit")
    print()
    print("=== A/B 对照（V2 价差；A = 冻结主口径，B = PIT 滚动参数）===")
    print("%5s %14s %14s %10s | %14s %14s %10s"
          % ("h", "A V2 n", "A V2 价差", "A placebo", "B V2 n", "B V2 价差", "B placebo"))
    for h in HOR:
        print("%5d %14s %+13.4f%% %9s | %14s %+13.4f%% %9s"
              % (h, format(A[h]["V2"][0], ","), A[h]["V2"][1] * 100, "",
                 format(B[h]["V2"][0], ","), B[h]["V2"][1] * 100, ""))
    print()
    print("  placebo [-20,-1] 五档（A）: %s" % ["%+.4f%%" % (v * 100) for v in A["plac"][2]])
    print("  placebo [-20,-1] 五档（B）: %s" % ["%+.4f%%" % (v * 100) for v in B["plac"][2]])
    print()
    print("  ⭐ A placebo Q5-Q1 = %+.4f%%（n=%s）" % (A["plac"][1] * 100, format(A["plac"][0], ",")))
    print("  ⭐ B placebo Q5-Q1 = %+.4f%%（n=%s）" % (B["plac"][1] * 100, format(B["plac"][0], ",")))


if __name__ == "__main__":
    main()
