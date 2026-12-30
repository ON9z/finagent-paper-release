# -*- coding: utf-8 -*-
"""轮 104 · §6 第 4 项：**去重 vs 不去重** 的稳健性对照（先量，⛔ 不改任何口径）。

⭐ 本工具必须先在【冻结口径】上复现主脚本的数，否则没有刻度
   （本仓实伤：`pead_diag_placebo.py` 的刻度自检抓住过我两次口径打滑）。

冻结口径（`pead_event_study.main()` 逐字）：
  · `ev_kept = ev[ev["kept"]]` ⇒ **`standardize()` 是在【去重后】集合上跑**（⚠ 我一度以为在全量上）
  · 基准 = §3 机械判定分支 = 全市场当日等权 · 掩码 = V1 `car 非 NaN` / V2 再加 `¬v2_blocked_t1 ∧ nflag==0`

对照（⛔ 只读 · ⛔ 不写结果文件）：
  A 冻结口径（去重后标准化）—— 应有刻度：V1 +20 = +1.1680% / V2 +20 = +1.0571%
  B 不去重 · **重新标准化**（§4 的正牌「稳健性版」）
  C 不去重 · **复用去重后的 q5**（只加事件、信号不变）—— 用来把「样本量」与「分位重排」拆开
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

    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev, drop = P.build_events(dec, panel, st_set, None)

    # 冻结基准分支（§3 机械规则，⛔ 不许看完结果再选）
    branch = P.select_benchmark_branch(ev[ev["kept"]], panel)
    print("§3 分支 = %s（M_ev=%.4f < M_zz=%.4f ？）"
          % (branch["branch"], branch["cap_percentile_median"],
             branch["M_zz1000_rankband_median"] or float("nan")))
    ew, _ixr, used = P.build_bench(panel, branch["branch"])
    assert used == "all_market_ew", "⚠ 分支变了 ⇒ 冻结基准不是 EW ⇒ 中止"

    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))
    print("flag_r23 命中 (code,date) = %s" % format(len(flagset), ","))


    def ars(e: "P.pd.DataFrame") -> dict:
        e = e.copy()
        for h in HOR:
            c, _ = P.compute_ar(e, panel, ew, 1, h, P.MIN_WIN_FRAC, "h%d" % h, flagset)
            e = e.join(c.set_index("ei"))
        out = {}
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
        return out


    def show(nm, out, n_ev):
        print()
        print("=== %s（事件 %s）===" % (nm, format(n_ev, ",")))
        print("%5s %9s %10s %10s %11s %9s %10s %10s %11s"
              % ("h", "V1 n", "V1 Q5", "V1 Q1", "V1 价差", "V2 n", "V2 Q5", "V2 Q1", "V2 价差"))
        for h in HOR:
            a, b = out[h]["V1"], out[h]["V2"]
            print("%5d %9s %+9.4f%% %+9.4f%% %+10.4f%% %9s %+9.4f%% %+9.4f%% %+10.4f%%"
                  % (h, format(a[0], ","), a[1] * 100, a[2] * 100, a[3] * 100,
                     format(b[0], ","), b[1] * 100, b[2] * 100, b[3] * 100))


    # ── A 冻结口径 ────────────────────────────────────────────────────────────
    ev_kept, info_k = P.standardize(ev[ev["kept"]].copy())
    A = ars(ev_kept)
    show("A 冻结口径（去重后标准化，§4 主口径）", A, len(ev_kept))
    print("q5 分布: %s" % info_k["q5_counts"])

    # ── B 不去重 · 重新标准化 ─────────────────────────────────────────────────
    ev_all, info_a = P.standardize(ev.copy())
    B = ars(ev_all)
    show("B 不去重 · 重新标准化", B, len(ev_all))
    print("q5 分布: %s" % info_a["q5_counts"])

    # ── C 不去重 · 复用去重后的 q5（拆开「样本量」与「分位重排」）──────────────
    qm = ev_kept["q5"]
    ev_c = ev.copy()
    ev_c["q5"] = ev_c.index.map(qm)
    n_missing = int(ev_c["q5"].isna().sum())
    ev_c = ev_c[ev_c["q5"].notna()].copy()
    C = ars(ev_c)
    show("C 不去重 · 复用去重后 q5（q5 缺失 %s 行已剔）" % format(n_missing, ","), C, len(ev_c))

    # ── 刻度自检（⛔ 没有刻度就不许用）────────────────────────────────────────
    print()
    print("=== ⭐ 刻度自检：A vs 主脚本冻结值 ===")
    ref = {(1, "V1"): 0.8154, (5, "V1"): 0.9803, (20, "V1"): 1.1680, (60, "V1"): 2.2671,
           (1, "V2"): 0.8329, (5, "V2"): 0.9166, (20, "V2"): 1.0571, (60, "V2"): 2.1188}
    ok = True
    for h in HOR:
        for v in ("V1", "V2"):
            mine = A[h][v][3] * 100
            d = mine - ref[(h, v)]
            flag = "✅" if abs(d) < 0.0006 else "⛔"
            ok = ok and abs(d) < 0.0006
            print("  %s h=%-3d %s 本工具 %+8.4f%%  冻结 %+8.4f%%  delta %+.4f pp"
                  % (flag, h, v, mine, ref[(h, v)], d))
    print("  ⇒ %s" % ("刻度 ✅ 全对（本工具可当尺子用）" if ok else "⛔ 刻度不对 ⇒ 本工具结论⛔不可用"))

    # ── 对照摘要 ──────────────────────────────────────────────────────────────
    print()
    print("=== 去重把结果改变了多少（V2 价差）===")
    for h in HOR:
        a, b, c = A[h]["V2"][3] * 100, B[h]["V2"][3] * 100, C[h]["V2"][3] * 100
        print("  +%-3d A 冻结 %+7.4f%%  B 不去重(重标) %+7.4f%% (Δ%+.4f)  C 不去重(旧q5) %+7.4f%% (Δ%+.4f)"
              % (h, a, b, b - a, c, c - a))


if __name__ == "__main__":
    main()
