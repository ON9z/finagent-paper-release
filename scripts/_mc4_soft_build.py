# -*- coding: utf-8 -*-
"""软层测试件：构建候选表 + 冻结提示（匿名、同日同表、PIT 字段）。

每个决策日两张表：
  F = 按冻结代码分（-z(idio_vol) + z(revenue_growth) + z(fpit_sue)）取前 50；
  R = 从过滤后宇宙随机 50（seed=日期）。
表内字段全部截至 d 收盘：行业/20d/60d 收益/20d 波动/换手 z/log 成交额/pe/pb/市值。
⛔ 名称、日期、新闻都不进表；代码匿名 C01..C50，映射单独存（不进提示）。

输出 logs/tmp/_mc4/_soft_tables/<date>_<F|R>.json + _soft_manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from src.agent.factor_library import compute_factor  # noqa: E402
from _mc4_fwd_eval import month_ends, prepare  # noqa: E402

OUT = Path("logs/tmp/_mc4/_soft_tables")
COMPOSITE = [("idio_vol", {}, -1.0), ("revenue_growth", {}, 1.0),
             ("fpit_sue", {}, 1.0)]

def prompt_head(n: int, last: str) -> str:
    return f"""你是 A 股**选股助手**。任务只有一个：在下面 {n} 个匿名候选（C01..{last}）里做**相对排序/选股**，
选出 10 个等权持有 10 个交易日。⛔ 不做资产配置、不做择时、不做交易执行。
字段均截至决策日收盘可得；只能依据下表；不得使用表外信息、不得臆造。
输出严格 JSON（不要解释、不要 markdown）：
{{"picks":["C07","C22",...共10个],"reasons":{{"C07":"≤30字，引用表中一个字段"}}}}

字段：industry=申万一级；ret20/ret60=20/60日收益(%)；vol20=20日波动(%)；
tz=换手率z；lamt=log10成交额(元)；pe/pb=估值；mv=总市值(亿)；
roe=ROE(%,未年化)；nm=净利率(%)；rev_g=营收增速(%)；np_g=净利增速(%)；dta=资产负债率(%)；sue=盈利惊喜(z)；NA=不可得。

| anon | industry | ret20 | ret60 | vol20 | tz | lamt | pe | pb | mv | roe | nm | rev_g | np_g | dta | sue |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
"""


def _z(s: pd.Series) -> pd.Series:
    v = pd.to_numeric(s, errors="coerce")
    lo, hi = v.quantile([0.01, 0.99])
    v = v.clip(lo, hi)
    sd = v.std(ddof=0)
    return (v - v.mean()) / sd if sd and np.isfinite(sd) and sd > 0 else v * 0.0


def _fmt(x, nd=2):
    try:
        f = float(x)
    except (TypeError, ValueError):
        return "NA"
    return "NA" if not np.isfinite(f) else f"{f:.{nd}f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-11-01")
    ap.add_argument("--end", default="2026-10-31")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--sets", default="F,R")
    ap.add_argument("--top-w", type=int, default=200)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    prep = prepare(date.fromisoformat(a.start), date.fromisoformat(a.end),
                   extra_cols=["close", "revenue_growth", "profit_growth", "fpit_sue",
                               "industry", "pe_ttm", "pb", "roe_avg", "net_margin",
                               "debt_to_asset"],
                   freq="M", h=10, st_mode="none")
    work = prep.work
    feats = {}
    for name, params, _w in COMPOSITE:
        feats[name] = pd.Series(compute_factor(work, name, params)
                                ).to_numpy(dtype="float64")
    feats["ret20"] = pd.Series(compute_factor(work, "ret", {"days": 20})
                               ).to_numpy(dtype="float64")
    feats["ret60"] = pd.Series(compute_factor(work, "ret", {"days": 60})
                               ).to_numpy(dtype="float64")
    feats["vol20"] = pd.Series(compute_factor(work, "idio_vol", {})
                               ).to_numpy(dtype="float64")
    feats["tz"] = pd.Series(compute_factor(work, "turnover_zscore", {})
                            ).to_numpy(dtype="float64")

    dates = prep.dates[:a.limit] if a.limit else prep.dates
    manifest = []
    rng0 = np.random.default_rng(a.seed)
    for d in dates:
        base = prep.day_base[d]
        mask = base["mask"].to_numpy()
        pos = prep.pos_by_date[d]
        day = work.iloc[pos].copy()
        day["_pos"] = pos
        u = day.loc[mask].copy()
        if len(u) < a.top:
            print("SKIP", d, "universe", len(u))
            continue
        sub = {}
        for k in feats:
            sub[k] = feats[k][u["_pos"].to_numpy()]
        # 冻结代码分（F）：每项横截面 z 后等权
        comp = np.zeros(len(u))
        ok = np.zeros(len(u), dtype=int)
        for name, _p, w in COMPOSITE:
            z = _z(pd.Series(sub[name])).to_numpy()
            good = np.isfinite(sub[name])
            comp += np.where(good, z * (-1.0 if name == "idio_vol" else 1.0), 0.0)
            ok += good.astype(int)
        u = u.assign(_comp=np.where(ok >= 2, comp, np.nan))
        for set_name in [x.strip() for x in a.sets.split(",") if x.strip()]:
            if set_name == "F":
                cand = u[np.isfinite(u["_comp"])].sort_values(
                    "_comp", ascending=False).head(a.top)
            elif set_name == "W":
                # 中性池：只按可交易性过滤后的随机 200，不用任何 alpha 因子
                seed = int(hashlib.sha256(f"{d}-W-{a.seed}".encode()).hexdigest()[:8], 16)
                rng = np.random.default_rng(seed)
                cand = u.iloc[rng.choice(len(u), size=min(a.top_w, len(u)), replace=False)]
            else:
                seed = int(hashlib.sha256(f"{d}-{a.seed}".encode()).hexdigest()[:8], 16)
                rng = np.random.default_rng(seed)
                cand = u.iloc[rng.choice(len(u), size=a.top, replace=False)]
            cand = cand.sample(frac=1.0, random_state=int(hashlib.sha256(
                f"{d}-{set_name}-{a.seed}".encode()).hexdigest()[:8], 16)).reset_index(drop=True)
            rows, mapping = [], {}
            for i, r in cand.iterrows():
                anon = f"C{i + 1:02d}"
                mapping[anon] = str(r["code"]).zfill(6)
                rows.append({
                    "anon": anon, "industry": str(r.get("industry") or "NA"),
                    "ret20": _fmt(feats["ret20"][int(r["_pos"])] * 100.0, 1),
                    "ret60": _fmt(feats["ret60"][int(r["_pos"])] * 100.0, 1),
                    "vol20": _fmt(feats["vol20"][int(r["_pos"])], 1),
                    "tz": _fmt(feats["tz"][int(r["_pos"])], 2),
                    "lamt": _fmt(np.log10(max(1.0, float(r["amount"]))), 2),
                    "pe": _fmt(r.get("pe_ttm"), 1),
                    "pb": _fmt(r.get("pb"), 2),
                    "mv": _fmt(float(r["total_mv"]) / 1e4 if pd.notna(r.get("total_mv")) else np.nan, 1),
                    "roe": _fmt(r.get("roe_avg"), 1),
                    "nm": _fmt(r.get("net_margin"), 1),
                    "rev_g": _fmt(r.get("revenue_growth"), 1),
                    "np_g": _fmt(r.get("profit_growth"), 1),
                    "dta": _fmt(r.get("debt_to_asset"), 1),
                    "sue": _fmt(feats["fpit_sue"][int(r["_pos"])], 2),
                    "_score": None if not np.isfinite(r["_comp"]) else round(float(r["_comp"]), 4),
                })
            lines = [f"| {x['anon']} | {x['industry']} | {x['ret20']} | {x['ret60']} | "
                     f"{x['vol20']} | {x['tz']} | {x['lamt']} | {x['pe']} | {x['pb']} | "
                     f"{x['mv']} | {x['roe']} | {x['nm']} | {x['rev_g']} | {x['np_g']} | "
                     f"{x['dta']} | {x['sue']} |" for x in rows]
            prompt = prompt_head(len(rows), rows[-1]["anon"]) + "\n".join(lines) + "\n"
            rec = {
                "date": d.isoformat(), "set": set_name, "rows": rows,
                "mapping": mapping, "prompt": prompt,
                "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest()[:16],
                "table_hash": hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16],
            }
            fn = OUT / f"{d.isoformat()}_{set_name}.json"
            fn.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            manifest.append({"date": d.isoformat(), "set": set_name,
                             "path": str(fn), "prompt_hash": rec["prompt_hash"],
                             "table_hash": rec["table_hash"], "n": len(rows)})
            print("WROTE", fn, "n", len(rows), flush=True)
    (OUT / "_soft_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("MANIFEST", len(manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
