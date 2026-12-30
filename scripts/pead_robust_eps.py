# -*- coding: utf-8 -*-
"""轮 104 · §6 第 3 项：**备选分子 `sue_raw_eps`** 的稳健性对照
+ DeepSeek 复核第 (5) 条要求的前置量：**秩相关**（`raw` 与 `z` 两档）。

## 出处（预注册逐字）
  · §6 第 3 项：备选分子 `Δ摊薄EPS / (期初总资产/1e8)`（主口径 = `Δ扣非净利 / 期初总资产`）。
  · `pead_event_study.standardize()` **已经算了 `z_eps`**（`:307` 的循环第二支），
    但 `q5` **只按 `z_main` 分**（`:334`）⇒ 备选分子**从未进过分位、也就从未进过结果表**。

## DeepSeek 复核（`docs/audit-staleness-20260925/deepseek-pead-robust-20261002.md`）第 (5) 条逐字
  「Δ扣非净利 与 Δ摊薄EPS **不是独立信号，但也不是纯缩放**；后者含股本变化、摊薄与扣非口径差。
    先报**秩相关/标准化后相关**。若 rank corr >0.9 且结论同向 ⇒ **只能算一条敏感性**；
    若 <0.7 ⇒ 才可**并列**，但仍不构成独立证据。」
  ⇒ ⭐ 所以本工具**先量相关，再决定它是「一条敏感性」还是「并列第二条口径」**（⛔ 不许先宣称「不同信号」）。

⚠ 纯只读 · ⛔ 不改主口径 · ⛔ 不改任何结果文件。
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

    HOR = (1, 5, 20, 60)

    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev_all, _drop = P.build_events(dec, panel, st_set, None)
    kept = ev_all[ev_all["kept"]].copy()
    print("事件 %s · 去重后 %s" % (format(len(ev_all), ","), format(len(kept), ",")))

    branch = P.select_benchmark_branch(kept, panel)
    assert branch["branch"] == "all_market_ew", "⚠ 分支变了 ⇒ 中止"
    ew, _ixr, _used = P.build_bench(panel, branch["branch"])
    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))

    ev, info = P.standardize(kept)
    ev = ev.copy()


    def _q5(s):
        n = len(s)
        if n < 5:
            return pd.Series(np.nan, index=s.index)
        return np.ceil(s.rank(method="first") / n * 5.0).clip(1, 5)


    ev["q5_main"] = ev["q5"].astype(float)
    ev["q5_eps"] = ev.groupby("pub_ym")["z_eps"].transform(_q5)


    def ar_table(e, qcol):
        e = e.copy()
        e["q5"] = e[qcol].astype(float)
        for h in HOR:
            c, _ = P.compute_ar(e, panel, ew, 1, h, P.MIN_WIN_FRAC, "h%d" % h, flagset)
            e = e.join(c.set_index("ei"))
        cp, _ = P.compute_ar(e, panel, ew, P.PLACEBO_WIN[0], P.PLACEBO_WIN[1],
                             P.MIN_WIN_FRAC, "plac", flagset)
        e = e.join(cp.set_index("ei"))
        out = {"_ev": e}
        for h in HOR:
            col, nf = "car_h%d" % h, "nflag_h%d" % h
            base = e[col].notna()
            v2 = base & (~e["v2_blocked_t1"]) & (e[nf] == 0)
            r = {}
            for name, m in (("V1", base), ("V2", v2)):
                q5 = float(e.loc[m & (e.q5 == 5), col].mean())
                q1 = float(e.loc[m & (e.q5 == 1), col].mean())
                r[name] = (int(m.sum()), q5, q1, q5 - q1)
            out[h] = r
        pmask = e["car_plac"].notna() & (~e["v2_blocked_t1"]) & (e["nflag_plac"] == 0)
        pm = e.loc[pmask].groupby("q5")["car_plac"].mean().reindex([1, 2, 3, 4, 5])
        out["plac"] = (int(pmask.sum()), float(pm.get(5, np.nan) - pm.get(1, np.nan)),
                       [float(v) for v in pm.values])
        return out


    A = ar_table(ev, "q5_main")
    print()
    print("=== ⭐ 刻度自检（A = 主口径）===")
    print("  V2 +20 价差 %+.4f%%（冻结 +1.0571%%）· placebo %+.4f%%（冻结 +4.1187%%）"
          % (A[20]["V2"][3] * 100, A["plac"][1] * 100))
    _ok = (abs(A[20]["V2"][3] * 100 - 1.0571) < 0.0006
           and abs(A["plac"][1] * 100 - 4.1187) < 0.0006)
    print("  ⇒ 刻度 %s" % ("✅ 对（本工具可当尺子）" if _ok else "⛔ 不对 ⇒ 下面全部结论不可用"))
    assert _ok, "⚠ 刻度不对 ⇒ 中止"

    # ── 第 (5) 条前置：秩相关（⛔ 先量再宣称）──────────────────────────────────
    print()
    print("=== ⭐ DeepSeek(5) 前置量：两个分子的相关 ===")
    d = ev.dropna(subset=["sue_raw", "sue_raw_eps"])
    sp_raw = float(d["sue_raw"].corr(d["sue_raw_eps"], method="spearman"))
    sp_z = float(d["z_main"].corr(d["z_eps"], method="spearman"))
    pe_raw = float(d["sue_raw"].corr(d["sue_raw_eps"], method="pearson"))
    agree = float((ev["q5_main"] == ev["q5_eps"]).mean())
    ex = float(((ev["q5_main"] == ev["q5_eps"]) & ev["q5_main"].isin([1, 5])).mean())
    ex2 = float(((ev["q5_main"] == ev["q5_eps"]) & ev["q5_eps"].isin([1, 5])).mean())
    print("  n = %s（两列都非空）" % format(len(d), ","))
    print("  Spearman(sue_raw,        sue_raw_eps) = %.4f" % sp_raw)
    print("  Spearman(标准化后 z_main, z_eps)      = %.4f" % sp_z)
    print("  Pearson (raw)                         = %.4f" % pe_raw)
    print("  分位完全同档比例 = %.4f（主口径极端档内 = %.4f · 备选极端档内 = %.4f）"
          % (agree, ex, ex2))
    print("  ⇒ 判读（DeepSeek 逐字）：>0.9 ⇒【只能算一条敏感性】；<0.7 ⇒ 才可【并列】")

    # ── 备选分子的结果表 ──────────────────────────────────────────────────────
    B = ar_table(ev, "q5_eps")
    print()
    print("=== A 主口径（q5 按 z_main）vs B 备选分子（q5 按 z_eps）===")
    print("%5s %10s %11s %11s %11s | %10s %11s %11s %11s"
          % ("h", "A V2 n", "A V2 Q5", "A V2 Q1", "A V2 价差",
             "B V2 n", "B V2 Q5", "B V2 Q1", "B V2 价差"))
    for h in HOR:
        a, b = A[h]["V2"], B[h]["V2"]
        print("%5d %10s %+10.4f%% %+10.4f%% %+10.4f%% | %10s %+10.4f%% %+10.4f%% %+10.4f%%"
              % (h, format(a[0], ","), a[1] * 100, a[2] * 100, a[3] * 100,
                 format(b[0], ","), b[1] * 100, b[2] * 100, b[3] * 100))
    print()
    print("  placebo 五档 A: %s" % ["%+.4f%%" % (v * 100) for v in A["plac"][2]])
    print("  placebo 五档 B: %s" % ["%+.4f%%" % (v * 100) for v in B["plac"][2]])
    print("  placebo Q5-Q1  A %+.4f%%  B %+.4f%%  Δ %+.4f pp"
          % (A["plac"][1] * 100, B["plac"][1] * 100,
             (B["plac"][1] - A["plac"][1]) * 100))


    def _mono(v, tol=0.02):
        v = [x * 100 for x in v]
        return all(v[i] < v[i + 1] + tol for i in range(4))


    print("  严格单调？  A %s（容差 0.02pp 的弱版：%s）· B %s（%s）"
          % (A["plac"][2] == sorted(A["plac"][2]), _mono(A["plac"][2]),
             B["plac"][2] == sorted(B["plac"][2]), _mono(B["plac"][2])))

    print()
    print("=== V1/V2 两版的点估计（备选分子）===")
    for h in HOR:
        print("  +%-3d V1 n=%s 价差 %+8.4f%%（主口径 %+8.4f%%，Δ %+.4f）"
              % (h, format(B[h]["V1"][0], ","), B[h]["V1"][3] * 100, A[h]["V1"][3] * 100,
                 (B[h]["V1"][3] - A[h]["V1"][3]) * 100))


if __name__ == "__main__":
    main()
