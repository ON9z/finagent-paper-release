# -*- coding: utf-8 -*-
"""半衰期实测：因子/驱动的 RankIC 随持有期 h=1..60 的衰减曲线 + 半衰期。

- 决策日：月末交易日（2024-01..2026-10，34 个）；
- 宇宙/执行：与 `_mc4_fwd_eval.py` 同一口径（T+1 开盘买、h 日收盘卖、停牌/跌停顺延）；
- 半衰期：|IC(h)| 首次 ≤ 0.5×|IC 峰值| 的 h（未到则写 >max_h）；
- ⛔ 不掺方向：报告 IC 的符号；方向由后续预注册决定。
输出 docs/mc4-half-life-20261212.md + logs/tmp/_mc4/_half_life.json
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
FACTORS = [("ret5", "ret", {"days": 5}), ("ret20", "ret", {"days": 20}),
           ("idio_vol", "idio_vol", {}), ("turnover_z", "turnover_zscore", {}),
           ("sue", "fpit_sue", {}), ("pe", "pe_ttm", None), ("pb", "pb", None),
           ("roe", "roe_avg", None), ("rev_g", "revenue_growth", None),
           ("main_net", "main_net_flow", {})]


def main() -> int:
    start, end = date(2024, 1, 1), date(2026, 10, 31)
    prep = prepare(start, end, freq="M", h=10, st_mode="none",
                   extra_cols=["close", "pe_ttm", "pb", "roe_avg", "revenue_growth",
                               "fpit_sue", "main_net"])
    work = prep.work
    arrs = build_arrays(work)
    feats = {}
    for name, src, params in FACTORS:
        try:
            s = compute_factor(work, src, params) if params is not None else work[src]
            feats[name] = pd.Series(s).to_numpy(dtype="float64")
            print("feat", name, "nonnull", int(np.isfinite(feats[name]).sum()), flush=True)
        except Exception as e:  # noqa: BLE001
            print("feat FAIL", name, type(e).__name__, str(e)[:60], flush=True)
    d_ns = {d: int(np.datetime64(d, "ns").astype("int64")) for d in prep.dates}
    ic = {f: {h: [] for h in HS} for f in feats}
    for d in prep.dates:
        base = prep.day_base[d]
        pos = prep.pos_by_date[d]
        mask = base["mask"].to_numpy()
        codes = base.loc[mask, "code"].tolist()
        fwd = {h: {} for h in HS}
        for c in codes:
            for h in HS:
                r = forward_ret(arrs.get(c), d_ns[d], h, c, d)
                if r and r.get("ret") is not None:
                    fwd[h][c] = r["ret"]
        for f, arr in feats.items():
            v = arr[pos][mask]
            df = pd.DataFrame({"code": codes, "x": v})
            for h in HS:
                sub = df[df["x"].notna()]
                ys = [fwd[h].get(c) for c in sub["code"]]
                ok = [i for i, y in enumerate(ys) if y is not None and np.isfinite(sub["x"].iloc[i])]
                if len(ok) < 200:
                    continue
                x = sub["x"].iloc[ok].rank()
                y = pd.Series([ys[i] for i in ok]).rank()
                ic[f][h].append(float(x.corr(y)))
        print("date", d, "done", flush=True)
    out, lines = {}, []
    for f in feats:
        curve = {}
        for h in HS:
            v = np.array([x for x in ic[f][h] if np.isfinite(x)])
            curve[h] = None if len(v) == 0 else round(float(v.mean()), 5)
        peak_h = max((h for h in HS if curve[h] is not None),
                     key=lambda h: abs(curve[h]), default=None)
        half = None
        if peak_h is not None:
            pk = abs(curve[peak_h])
            for h in HS:
                if h >= peak_h and curve[h] is not None and abs(curve[h]) <= 0.5 * pk:
                    half = h
                    break
        out[f] = {"ic": curve, "peak_h": peak_h, "half_life_h": half,
                  "n_dates": len(ic[f][HS[0]])}
    pathlib.Path("logs/tmp/_mc4/_half_life.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# 半衰期实测（2024-01..2026-10，月末决策，RankIC(h)）", "",
             "> 半衰期 = |IC(h)| 首次 ≤ 0.5×|IC 峰值| 的 h；>60 记 >60。", "",
             "| 因子 | " + " | ".join(f"h={h}" for h in HS) + " | 峰值h | 半衰期 |",
             "|---" * (len(HS) + 3) + "|"]
    for f, v in out.items():
        row = " | ".join("—" if v["ic"][h] is None else f"{v['ic'][h]:+.4f}" for h in HS)
        lines.append(f"| {f} | {row} | {v['peak_h']} | "
                     f"{v['half_life_h'] if v['half_life_h'] is not None else '>60'} |")
    lines += ["", "## 读法", "",
              "- 这是**无条件**半衰期；冲击期（战争/制裁）需按 regime 分层重估。",
              "- IC 符号本身是读数（不全为正）；⛔ 不据此翻方向。",
              "- 样本：34 个决策日；h 越长重叠越多，显著性用 HAC。"]
    pathlib.Path("docs/mc4-half-life-20261212.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/mc4-half-life-20261212.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
