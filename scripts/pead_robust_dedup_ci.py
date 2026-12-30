# -*- coding: utf-8 -*-
"""轮 104 · §6 第 4 项的【统计尾巴】：去重 Δ 的**聚类 bootstrap CI**
（DeepSeek 复核第 (4) 条逐字：「只报 naive t 不够诚实；应加 stock 聚类、日历日/月聚类、
 stock×date block bootstrap。…当场算的数 = 算【被去重剔除样本】的 Q5−Q1，
 以及 no-dedup 与 dedup 的点估计差 Δ；再给 stock-cluster bootstrap CI。
 若 Δ≈0 且 CI 跨 0 ⇒ 去重不改结论；若 Δ 大且 CI 远离 0 ⇒ 去重是结论关键。」）

⚠ 本工具只做两件事：
  ① 被剔除样本自己的 Q5−Q1（⛔ 上一条工具没算）
  ② 按【股票】与按【公告月】两种 block bootstrap 的重抽 CI（A 去重 / B 不去重 / Δ=B−A）
⛔ 不重跑主口径 · ⛔ 不写结果文件 · ⛔ 不宣称「显著」（CI 是描述量，判决仍归预注册门）。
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
    import pandas as pd  # noqa: E402
    import pead_event_study as P  # noqa: E402

    SEED = 20261002
    NB = 1000
    HOR = (20, 60)
    RNG = np.random.default_rng(SEED)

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


    def arm(e, tag):
        e = e.copy()
        for h in HOR:
            c, _ = P.compute_ar(e, panel, ew, 1, h, P.MIN_WIN_FRAC, "h%d" % h, flagset)
            e = e.join(c.set_index("ei"))
        out = {}
        for h in HOR:
            col, nf = "car_h%d" % h, "nflag_h%d" % h
            m = e[col].notna() & (~e["v2_blocked_t1"]) & (e[nf] == 0)
            out[h] = pd.DataFrame({"code": e["code"].values, "ym": e["pub_ym"].values,
                                   "q5": e["q5"].values, "car": e[col].where(m).values})
        return out


    evA, _iA = P.standardize(ev_all[ev_all["kept"]].copy())
    evB, _iB = P.standardize(ev_all.copy())
    print("A 去重 %s · B 不去重 %s" % (format(len(evA), ","), format(len(evB), ",")))
    obsA = arm(evA, "A")
    obsB = arm(evB, "B")


    def q51(df):
        m = df["car"].notna()
        q5 = df.loc[m & (df["q5"] == 5), "car"].mean()
        q1 = df.loc[m & (df["q5"] == 1), "car"].mean()
        return float(q5), float(q1), int(m.sum())


    print()
    print("=== 刻度自检 ===")
    for h in HOR:
        q5, q1, n = q51(obsA[h])
        ref = {20: 1.0571, 60: 2.1188}[h]
        print("  A +%-3d V2 价差 %+8.4f%%（冻结 %+8.4f%%）delta %+.4f pp"
              % (h, (q5 - q1) * 100, ref, (q5 - q1) * 100 - ref))

    print()
    print("=== ① 被【去重剔除】的样本自己有没有 PEAD？（用 B 的 q5）===")
    kept_mask = evB["kept"].values
    for h in HOR:
        d = obsB[h]
        dr = d[~kept_mask]
        kp = d[kept_mask]
        a, b, n = q51(dr)
        a2, b2, n2 = q51(kp)
        print("  +%-3d 剔除样本 n=%s Q5 %+.4f%% Q1 %+.4f%% 价差 %+8.4f%%"
              % (h, format(n, ","), a * 100, b * 100, (a - b) * 100))
        print("       保留样本 n=%s 价差 %+8.4f%%   （两者加权 = 全量 %+8.4f%%）"
              % (format(n2, ","), (a2 - b2) * 100,
                 q51(d)[0] * 100 - q51(d)[1] * 100))


    def agg_blocks(df, key):
        """按 key 聚出 (n1, s1, n5, s5, s_all, n_all) —— 供 block bootstrap 重抽。"""
        m = df["car"].notna()
        d = df[m]
        g = d.groupby([key, "q5"])["car"].agg(["count", "sum"])
        keys = np.array(sorted(d[key].unique()))
        pos = {k: i for i, k in enumerate(keys)}
        n1 = np.zeros(len(keys)); s1 = np.zeros(len(keys))
        n5 = np.zeros(len(keys)); s5 = np.zeros(len(keys))
        for (k, q), r in g.iterrows():
            i = pos[k]
            if q == 1:
                n1[i] = r["count"]; s1[i] = r["sum"]
            elif q == 5:
                n5[i] = r["count"]; s5[i] = r["sum"]
        return keys, n1, s1, n5, s5


    def boot_ci(dfA, dfB, key, label):
        kA, a1, A1, a5, A5 = agg_blocks(dfA, key)
        kB, b1, B1, b5, B5 = agg_blocks(dfB, key)
        common = np.intersect1d(kA, kB)
        print()
        print("=== ② block bootstrap（按 %s 重抽，种子 %d，%d 次）==="
              % (label, SEED, NB))
        print("  块数：A %d · B %d · 交集 %d（⚠ Δ 只在交集上算 —— %d 个只在 B 的块被排除）"
              % (len(kA), len(kB), len(common), len(kB) - len(common)))
        iA = {k: i for i, k in enumerate(kA)}
        iB = {k: i for i, k in enumerate(kB)}
        ia = np.array([iA[k] for k in common])
        ib = np.array([iB[k] for k in common])
        n = len(common)
        idx = RNG.integers(0, n, size=(NB, n))
        ja = ia[idx]; jb = ib[idx]

        def mean(d, j):
            # ⚠ 参数顺序固定 = (n5, n1, s1, s5)
            nn = np.where(d[0][j].sum(1) > 0, d[0][j].sum(1), np.nan)
            mm = np.where(d[1][j].sum(1) > 0, d[1][j].sum(1), np.nan)
            return d[3][j].sum(1) / nn - d[2][j].sum(1) / mm

        tA = mean((a5, a1, A1, A5), ja)
        tB = mean((b5, b1, B1, B5), jb)
        tD = tB - tA
        for nm, v in (("A 去重", tA), ("B 不去重", tB), ("Δ = B − A", tD)):
            lo, hi = np.nanpercentile(v, [2.5, 97.5])
            print("  %-10s 点估计 %+8.4f%%  CI[%+8.4f%%, %+8.4f%%]  跨 0？%s"
                  % (nm, np.nanmean(v) * 100, lo * 100, hi * 100,
                     "是" if lo < 0 < hi else "否"))
        print("     Δ<0 的抽样比例 = %.3f" % float(np.nanmean(tD < 0)))


    print()
    print("=== ② block bootstrap 主窗口 ===")
    for h in HOR:
        boot_ci(obsA[h], obsB[h], "code", "股票 · +%d" % h)
    for h in HOR:
        boot_ci(obsA[h], obsB[h], "ym", "公告月 · +%d" % h)


if __name__ == "__main__":
    main()
