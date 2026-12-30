# -*- coding: utf-8 -*-
"""半衰期分层/单股：池化会抹平差异。

Part 1（单股）：每只股票日收益的 ACF(lag=1..60)，半衰期 = |ACF| 首次 ≤ 0.5|ACF(1)|；报分布。
Part 2（分层）：ret20 / idio_vol / pb 的 RankIC(h) 按 行业 / 市值三档 / 波动三档 分别估半衰期。
输出 docs/mc4-half-life-strat-20261212.md + logs/tmp/_mc4/_half_life_strat.json
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from src.agent.factor_library import compute_factor  # noqa: E402
from _mc4_fwd_eval import build_arrays, forward_ret, prepare  # noqa: E402

HS = [1, 2, 3, 5, 10, 20, 40, 60]
FACTORS = [("ret20", "ret", {"days": 20}), ("idio_vol", "idio_vol", {}),
           ("pb", "pb", None)]


def acf_half_life(x: np.ndarray, max_lag: int = 60):
    x = x[np.isfinite(x)]
    if len(x) < max_lag + 20 or x.std() == 0:
        return None
    x = x - x.mean()
    den = np.dot(x, x)
    acf = [abs(np.dot(x[:-k], x[k:]) / den) for k in range(1, max_lag + 1)]
    if not acf or acf[0] == 0:
        return None
    for i, v in enumerate(acf):
        if v <= 0.5 * acf[0]:
            return i + 1
    return max_lag + 1


def main() -> int:
    # ---- Part 1: 单股 ACF 半衰期 ----
    import sqlite3
    con = sqlite3.connect(r"file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    df = pd.read_sql_query(
        "SELECT code,date,close FROM stock_daily_qfq WHERE date>='2024-01-01' AND date<='2026-10-31'",
        con)
    con.close()
    df = df.sort_values(["code", "date"])
    half = {}
    for code, g in df.groupby("code", sort=False):
        r = g["close"].pct_change().to_numpy(dtype="float64")
        h = acf_half_life(r[1:])
        if h is not None:
            half[str(code).zfill(6)] = int(h)
    vals = np.array(list(half.values()))
    q = {k: round(float(np.percentile(vals, p)), 1) for k, p in
         (("p10", 10), ("p25", 25), ("p50", 50), ("p75", 75), ("p90", 90))}
    dist = {"n": len(vals), **q,
            "share<=5": round(float((vals <= 5).mean()), 3),
            "share6_20": round(float(((vals > 5) & (vals <= 20)).mean()), 3),
            "share>20": round(float((vals > 20).mean()), 3)}
    print("ACF half-life", dist, flush=True)

    # ---- Part 2: 分层 IC 半衰期 ----
    start, end = date(2024, 1, 1), date(2026, 10, 31)
    prep = prepare(start, end, freq="M", h=10, st_mode="none",
                   extra_cols=["close", "pe_ttm", "pb", "roe_avg", "fpit_sue", "industry"])
    work = prep.work
    arrs = build_arrays(work)
    feats = {}
    for name, src, params in FACTORS:
        s = compute_factor(work, src, params) if params is not None else work[src]
        feats[name] = pd.Series(s).to_numpy(dtype="float64")
    d_ns = {d: int(np.datetime64(d, "ns").astype("int64")) for d in prep.dates}
    # 记录每个 (factor, stratifier, stratum, h) 的 IC 列表
    buckets = {}
    strata_def = {}
    for d in prep.dates:
        base = prep.day_base[d]
        pos = prep.pos_by_date[d]
        mask = base["mask"].to_numpy()
        day = work.iloc[pos][mask].copy()
        day["_code"] = day["code"].astype(str).str.zfill(6)
        day["_mv"] = pd.to_numeric(day["total_mv"], errors="coerce")
        day["_vol"] = feats["idio_vol"][pos][mask]
        # 分层标签
        day["_size"] = pd.qcut(day["_mv"].rank(method="first"), 3, labels=["S", "M", "L"])
        day["_volb"] = pd.qcut(pd.Series(day["_vol"]).rank(method="first"), 3,
                               labels=["V1", "V2", "V3"])
        codes = day["_code"].tolist()
        fwd = {h: {} for h in HS}
        for c in codes:
            for h in HS:
                r = forward_ret(arrs.get(c), d_ns[d], h, c, d)
                if r and r.get("ret") is not None:
                    fwd[h][c] = r["ret"]
        for f, arr in feats.items():
            day["_x"] = arr[pos][mask]
            for strat, col in (("industry", "industry"), ("size", "_size"), ("vol", "_volb")):
                for sname, sub in day.groupby(col, observed=True):
                    if len(sub) < 60:
                        continue
                    for h in HS:
                        ys = [fwd[h].get(c) for c in sub["_code"]]
                        ok = [i for i, y in enumerate(ys) if y is not None]
                        if len(ok) < 50:
                            continue
                        x = pd.Series(sub["_x"].to_numpy()[ok]).rank()
                        y = pd.Series([ys[i] for i in ok]).rank()
                        key = (f, strat, str(sname), h)
                        buckets.setdefault(key, []).append(float(x.corr(y)))
        print("date", d, "done", flush=True)

    out = {}
    for f, _s, _p in FACTORS:
        for strat in ("industry", "size", "vol"):
            rows = {}
            names = sorted({k[2] for k in buckets if k[0] == f and k[1] == strat})
            for sname in names:
                curve = {}
                for h in HS:
                    v = np.array([x for x in buckets.get((f, strat, sname, h), [])
                                  if np.isfinite(x)])
                    curve[h] = None if len(v) == 0 else round(float(v.mean()), 5)
                peak = max((h for h in HS if curve[h] is not None),
                           key=lambda h: abs(curve[h]), default=None)
                hl = None
                if peak is not None:
                    pk = abs(curve[peak])
                    for h in HS:
                        if h >= peak and curve[h] is not None and abs(curve[h]) <= 0.5 * pk:
                            hl = h
                            break
                rows[sname] = {"ic": curve, "peak_h": peak,
                               "half_life_h": hl if hl is not None else ">60"}
            out[f"{f}|{strat}"] = rows
    pathlib.Path("logs/tmp/_mc4/_half_life_strat.json").write_text(
        json.dumps({"acf": dist, "strat": out}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    lines = ["# 半衰期：分层与单股（2024-01..2026-10）", "",
             "## 单股 ACF 半衰期（日收益，n=%d）" % dist["n"], "",
             f"- 中位 {dist['p50']} 日；p25 {dist['p25']} / p75 {dist['p75']}；"
             f"≤5 日 {dist['share<=5']*100:.0f}% · 6–20 日 {dist['share6_20']*100:.0f}% · "
             f">20 日 {dist['share>20']*100:.0f}%",
             "", "## 分层半衰期（★=该层不成立/数据不足）", ""]
    for key, rows in out.items():
        f, strat = key.split("|")
        lines.append(f"### {f} · 按{strat}")
        lines.append("")
        lines.append("| 层 | 峰值h | 半衰期 |")
        lines.append("|---|---|---|")
        for sname, v in rows.items():
            lines.append(f"| {sname} | {v['peak_h']} | {v['half_life_h']} |")
        lines.append("")
    lines += ["## 读法", "",
              "- 池化半衰期是**均值**；分层后各层可差几倍（见上表）。",
              "- 单股 ACF 半衰期分布宽 ⇒ 用一个持有期套所有股票是错的。",
              "- 这是无条件读数；冲击期（战争/制裁）需再分层。"]
    pathlib.Path("docs/mc4-half-life-strat-20261212.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/mc4-half-life-strat-20261212.md", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
