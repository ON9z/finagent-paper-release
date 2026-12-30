# -*- coding: utf-8 -*-
"""轮 104 · §6 第 1、2 项：**中性化诊断** + **市值分层基准稳健性**（主窗口 `[+1,+20]` 等）。

⭐ 出处（预注册逐字，已读原文，⛔ 非转述）：
  · §7「中性化（**诊断项，⛔ 不作闭条门**）」：变量集 = `log(total_mv)` · `log(close)` ·
    **`turnover`** · 动量 · 行业（NULL 单列组）；要求 raw 与中性化**并列报**、**层内**再跑多空。
  · §3 规则第 3 条：走 `all_market_ew` 支时，**稳健性 = 市值分层基准**。
  · §3.1 只跑过 placebo 窗口的「市值十分位内等权」⇒ ⛔ **主窗口那版没跑**（§6 第 2 项）。

⚠ 设计已过外部复核（`docs/audit-staleness-20260925/deepseek-pead-robust-20261002.md`）：
  结论 **(3)**「两个都要」：(a) 给条件 β，(b) 给非参数层内确认；
  且 ⚠「**X 必须取事件前一日**（诊断 `[-20,-1]` 时须取 −21 或上月末）」。

⚠ 纯只读 · ⛔ 不改主口径 · ⛔ 不改任何结果文件。
"""
from __future__ import annotations

import sqlite3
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
    MOM_LO, MOM_HI = -140, -21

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

    ev, _info = P.standardize(ev_all[ev_all["kept"]].copy())
    ev = ev.copy()
    for h in HOR:
        c, _ = P.compute_ar(ev, panel, ew, 1, h, P.MIN_WIN_FRAC, "h%d" % h, flagset)
        ev = ev.join(c.set_index("ei"))
    v2 = ev["car_h20"].notna() & (~ev["v2_blocked_t1"]) & (ev["nflag_h20"] == 0)
    print("=== 刻度自检 ===")
    print("  V2 +20 价差 = %+.4f%%（冻结 +1.0571%%；V1 %+.4f%%，冻结 +1.1680%%）"
          % ((ev.loc[v2 & (ev.q5 == 5), "car_h20"].mean()
              - ev.loc[v2 & (ev.q5 == 1), "car_h20"].mean()) * 100,
             (ev.loc[ev["car_h20"].notna() & (ev.q5 == 5), "car_h20"].mean()
              - ev.loc[ev["car_h20"].notna() & (ev.q5 == 1), "car_h20"].mean()) * 100))

    # ── 事件前一日（= bench_date）的暴露量（PIT 安全）──────────────────────────
    con = sqlite3.connect("file:%s?mode=ro" % P.DB.replace("\\", "/"), uri=True)
    tn = pd.read_sql_query("SELECT code, date, turnover FROM stock_daily_qfq", con,
                           dtype={"code": str})
    con.close()
    tn = tn.dropna(subset=["turnover"])
    print("  turnover 载入 %s 行" % format(len(tn), ","))

    # 面板上的 close（bench_date）与动量
    px = {}
    for c, g in panel.groupby("code", sort=False):
        px[c] = (g["date"].values, g["r"].values, g["close"].values)

    rows = []
    for r in ev.itertuples():
        c = r.code
        if c not in px:
            continue
        ds, rs, cs = px[c]
        e = int(np.searchsorted(ds, r.entry_date, side="left"))
        if e >= len(ds) or ds[e] != r.entry_date:
            continue
        b = int(np.searchsorted(ds, r.bench_date, side="left"))
        close_b = float(cs[b]) if b < len(ds) and ds[b] == r.bench_date else np.nan
        a1, b1 = e + MOM_LO, e + MOM_HI
        mom = (float(np.prod(1.0 + np.nan_to_num(rs[a1:b1 + 1], nan=0.0)) - 1.0)
               if a1 >= 0 and b1 > a1 else np.nan)
        rows.append((r.Index, close_b, mom))
    # ⚠ ex 只带【ev 里没有的】两列 —— `cap_pct`/`ind`/`pub_ym`/`yr` ev 本来就有
    #   （`cap_pct` = `bench_date` 当日市值分位，`pead_event_study.py:277` ⇒ 本就是事件前一日 ⇒ PIT 安全）
    ex = pd.DataFrame(rows, columns=["ei", "close_b", "mom"]).set_index("ei")
    ev = ev.join(ex)
    # ⚠ 用【merge】而不是 11M 项的 dict（dict 会吃掉数 GB；本仓有逃逸子进程吃 9.7GB 的实伤）
    # ⚠⚠ join 前必须确认 (code,bench_date) 唯一 —— 否则 join 会【静默乘行】（⛔ 不许静默）
    tn_u = tn.rename(columns={"date": "bench_date"})
    _n0 = len(tn_u)
    tn_u = tn_u.drop_duplicates(subset=["code", "bench_date"])
    assert len(tn_u) == _n0, ("⚠ (code,bench_date) 不唯一 ⇒ join 会乘行 ⇒ 中止：%d -> %d"
                              % (_n0, len(tn_u)))
    ev = ev.join(tn_u.set_index(["code", "bench_date"]).rename(columns={"turnover": "turn"}),
                 on=["code", "bench_date"])
    print("  暴露量覆盖：cap_pct %s · close_b %s · turnover %s · mom %s（总 %s）"
          % tuple([format(int(ev[k].notna().sum()), ",") for k in
                   ("cap_pct", "close_b", "turn", "mom")] + [format(len(ev), ",")]))

    # ── (b) 层内多空（非参数确认）──────────────────────────────────────────────
    def welch_t(a, b):
        a = np.asarray(a, dtype=float); b = np.asarray(b, dtype=float)
        a = a[~np.isnan(a)]; b = b[~np.isnan(b)]
        if len(a) < 3 or len(b) < 3:
            return float("nan")
        se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        return float((a.mean() - b.mean()) / se) if se > 0 else float("nan")


    def layers(sub, key, labels, title):
        print()
        print("=== %s ===" % title)
        print("%-8s %8s %11s %11s %11s %9s" % ("层", "n", "Q5", "Q1", "价差", "Welch t"))
        for t in sorted(sub[key].dropna().unique()):
            s = sub[sub[key] == t]
            a = s.loc[s.q5 == 5, "car_h20"].values
            b = s.loc[s.q5 == 1, "car_h20"].values
            print("%-8s %8s %+10.4f%% %+10.4f%% %+10.4f%% %+9.2f"
                  % (labels(t), format(len(s), ","), np.nanmean(a) * 100,
                     np.nanmean(b) * 100, (np.nanmean(a) - np.nanmean(b)) * 100,
                     welch_t(a, b)))


    sub = ev[v2].copy()
    sub["size_q"] = pd.qcut(sub["cap_pct"], 5, labels=False, duplicates="drop")
    layers(sub, "size_q",
           lambda t: "最小" if t == 0 else "最大" if t == 4 else "第%d" % (t + 1),
           "(b) 层内多空：按【市值分位 cap_pct】分层，层内 Q5-Q1（V2 掩码，+20）")
    sub["px_q"] = pd.qcut(np.log(sub["close_b"].where(sub["close_b"] > 0)), 5,
                          labels=False, duplicates="drop")
    layers(sub, "px_q",
           lambda t: "最低价" if t == 0 else "最高价" if t == 4 else "第%d" % (t + 1),
           "(b') 层内多空：按【价格 log(close)】分层（同口径）")

    # ── (a) 截面回归：car_h20 ~ SUE秩 + 暴露量（月固定效应 + 行业已由秩内消化）──
    print()
    print("=== (a) 截面回归（V2 掩码）：car_h20 ~ SUE秩(+暴露量) ===")


    def zs(s):
        return (s - s.mean()) / s.std(ddof=0) if s.std(ddof=0) else s * 0.0


    def ols_cluster(df, xcols, ycol, gcol):
        d = df.dropna(subset=xcols + [ycol, gcol]).copy()
        X = np.column_stack([np.ones(len(d))] + [zs(d[c]).values for c in xcols])
        y = d[ycol].values
        b, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ b
        XtXi = np.linalg.pinv(X.T @ X)
        gs = d[gcol].values
        meat = np.zeros((X.shape[1], X.shape[1]))
        for g in np.unique(gs):
            m = gs == g
            u = (X[m] * resid[m, None]).sum(axis=0)
            meat += np.outer(u, u)
        V = XtXi @ meat @ XtXi
        se = np.sqrt(np.diag(V))
        return b, b / se, len(d), len(np.unique(gs))


    d0 = ev[v2].copy()
    d0["sue_rk"] = d0.groupby("pub_ym")["z_main"].rank(pct=True)
    d0["cell"] = d0["yr"].astype(str) + "|" + d0["pub_ym"] + "|" + d0["ind"]
    for tag, cols in (("raw（只有 SUE 秩）", ["sue_rk"]),
                      ("+ 市场暴露（mcap/price/turnover/mom）",
                       ["sue_rk", "cap_pct", "close_b", "turn", "mom"])):
        b, t, n, ng = ols_cluster(d0, cols, "car_h20", "cell")
        print("  %-38s β_SUE %+8.5f  t=%.3f  n=%s  聚类=%s"
              % (tag, b[1], t[1], format(n, ","), format(ng, ",")))
        if len(cols) > 1:
            for nm, bi, ti in zip(cols[1:], b[2:], t[2:]):
                print("      %-14s β %+10.6f  t=%+.3f" % (nm, bi, ti))

    print()
    print("  ⚠ 读法（§7 措辞规则 + DeepSeek (3)）：raw 显著 ∧ 中性化弱但【同号】⇒"
          "「与 size/price 纠缠」；层内仍显著 ⇒ 才叫「正交」；消失 ⇒ 「代理候选」，"
          "⛔ 但**都不是闭条门**。")

    # ── 第 2 项：市值分层基准（主窗口）────────────────────────────────────────
    print()
    print("=== §6-2 市值分层基准（主窗口，逐日=事件股自己所在十分位的等权均值）===")
    gg = panel.dropna(subset=["r", "total_mv"]).copy()
    gg = gg[gg["total_mv"] > 0]
    gg["dec"] = np.clip(gg.groupby("date")["total_mv"].rank(pct=True) * 10, 0, 9)
    szm = {(d, int(k)): float(v) for (d, k), v in
           gg.groupby(["date", "dec"])["r"].mean().items()}
    pdec = {}
    for c, g in panel.groupby("code", sort=False):
        pdec[c] = (g["date"].values, g["r"].values)
    # 事件股的十分位（bench_date 当日）—— ⚠ 用 merge（⛔ 不建 11M 项的 dict）
    ev = ev.join(gg[["code", "date", "dec"]].rename(columns={"date": "bench_date"})
                 .set_index(["code", "bench_date"]).rename(columns={"dec": "dec_b"}),
                 on=["code", "bench_date"])
    print("  事件股 bench_date 十分位可算 = %s / %s"
          % (format(int(ev["dec_b"].notna().sum()), ","), format(len(ev), ",")))

    # ⚠⚠ 复刻 `compute_ar` 的**全部**口径（我上一版漏了两处，见下），只把基准换成十分位：
    #   ① `thr` 按【未裁剪的窗口长度】`hi-lo+1` 算（⛔ 不是裁剪后的长度）
    #   ② `nflag` 只数**【非 NaN 的那些日子】**（`compute_ar` 的 `gi`）
    #   ⚠ 漏 ① ② ⇒ 我这一列用的是【更松的掩码】，与「全市场等权」那列【不同批行】⇒ 比出来是假的
    def manual_ar(c, entry_date, lo, hi, dec):
        if c not in pdec or not np.isfinite(dec):
            return np.nan, -1
        ds, rs = pdec[c]
        e = int(np.searchsorted(ds, entry_date, side="left"))
        if e >= len(ds) or ds[e] != entry_date:
            return np.nan, -1
        s = e + lo - 1 if lo >= 1 else e + lo
        t = e + hi - 1 if hi >= 1 else e + hi
        s_c, t_c = max(s, 0), min(t, len(ds) - 1)
        if t_c < s_c:
            return np.nan, -1
        ars = np.array([rs[k] - szm.get((ds[k], int(dec)), np.nan)
                        for k in range(s_c, t_c + 1)])
        good = ~np.isnan(ars)
        if int(good.sum()) < int(np.ceil(P.MIN_WIN_FRAC * (hi - lo + 1))):
            return np.nan, -1
        gi = np.nonzero(good)[0]
        nf = sum(1 for k in gi if (c, ds[k]) in flagset)
        return float(np.prod(1.0 + ars[gi]) - 1.0), nf


    # 全市场等权的 placebo 也在这里补算一次（⭐ 既当刻度，又让两列落在【同一批行】上）
    cp, _ = P.compute_ar(ev, panel, ew, P.PLACEBO_WIN[0], P.PLACEBO_WIN[1],
                         P.MIN_WIN_FRAC, "plac", flagset)
    ev = ev.join(cp.set_index("ei"))

    print()
    print("=== §6-2 市值分层基准（V2 口径：car 非 NaN ∧ ¬v2_blocked_t1 ∧ nflag==0，两列同批行）===")
    for tag, lo, hi in ([( "h%d" % h, 1, h) for h in HOR]
                        + [("plac", P.PLACEBO_WIN[0], P.PLACEBO_WIN[1])]):
        csz, nsz = "car_sz_" + tag, "nflag_sz_" + tag
        cew, new = "car_" + tag, "nflag_" + tag
        acc = [(r.Index,) + manual_ar(r.code, r.entry_date, lo, hi, r.dec_b)
               for r in ev.itertuples()]
        ev = ev.join(pd.DataFrame(acc, columns=["ei", csz, nsz]).set_index("ei"))
        # ⭐ 同一批行：两列都算得出 ∧ 两列都无 flag ∧ ¬v2_blocked_t1
        m = (ev[csz].notna() & ev[cew].notna() & (ev[nsz] == 0) & (ev[new] == 0)
             & (~ev["v2_blocked_t1"]))
        out = []
        for col in (csz, cew):
            out.append((ev.loc[m & (ev.q5 == 5), col].mean(),
                        ev.loc[m & (ev.q5 == 1), col].mean()))
        print("  %-5s 市值分层: Q5 %+7.4f%% Q1 %+7.4f%% 价差 %+7.4f%%  |  "
              "全市场等权: Q5 %+7.4f%% Q1 %+7.4f%% 价差 %+7.4f%%  | n=%s"
              % (tag, out[0][0] * 100, out[0][1] * 100, (out[0][0] - out[0][1]) * 100,
                 out[1][0] * 100, out[1][1] * 100, (out[1][0] - out[1][1]) * 100,
                 format(int(m.sum()), ",")))
        if tag == "plac":
            print("     ⚠ 刻度：全市场等权这一列应 ≈ 冻结 +4.1187%%（§3.1 的市值十分位内等权 = +3.8810%% 是"
                  "【另一份工具、另一批行】的对照，⛔ 不要求逐字相等）")


if __name__ == "__main__":
    main()
