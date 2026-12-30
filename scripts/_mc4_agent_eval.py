# -*- coding: utf-8 -*-
"""工具驱动选股的评测：picks → 前向收益，对**全宇宙等权**；随机 10 只做零假设。

输出 docs/mc4-agent-selection-20261212.md + logs/tmp/_mc4/_agent_eval.json
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from datetime import date

import numpy as np

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

import pandas as pd  # noqa: E402
from src.agent.factor_library import compute_factor  # noqa: E402
from _mc4_fwd_eval import prepare  # noqa: E402

RUNS = pathlib.Path("logs/tmp/_mc4/_agent_runs.jsonl")
OUT = pathlib.Path("docs/mc4-agent-selection-20261212.md")
BASE_COST, ILLIQ_COEF, COST_CAP = 0.001, 0.001, 0.0075


def tstat(x):
    if len(x) < 2 or x.std(ddof=1) == 0:
        return None
    return round(float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))), 3)


def boot(x, n=10000, seed=7):
    if len(x) < 2:
        return (None, None)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    return (round(float(np.percentile(m, 2.5)), 6),
            round(float(np.percentile(m, 97.5)), 6))


def main() -> int:
    runs = [json.loads(l) for l in RUNS.read_text(encoding="utf-8").splitlines() if l.strip()]
    last = {}
    for r in runs:
        last[r["date"]] = r
    runs = list(last.values())
    d0 = min(date.fromisoformat(r["date"]) for r in runs)
    d1 = max(date.fromisoformat(r["date"]) for r in runs)
    prep = prepare(d0, d1, freq="M", h=10, st_mode="none",
                   extra_cols=["roe_avg", "revenue_growth", "pe_ttm", "pb",
                               "total_mv", "close"])
    ret20 = pd.Series(compute_factor(prep.work, "ret", {"days": 20})
                      ).to_numpy(dtype="float64") * 100
    recs, prev = [], None
    for r in sorted(runs, key=lambda x: x["date"]):
        d = date.fromisoformat(r["date"])
        fwd = prep.fwd.get(d, {})
        codes = [c for c in (r.get("codes") or []) if c]
        rets = [fwd[c]["ret"] for c in codes if c in fwd and fwd[c]["ret"] is not None]
        uni = prep.uni_mean.get(d)
        if not r.get("valid") or len(rets) < 5 or uni is None:
            recs.append({"date": r["date"], "ok": False, "n": len(rets)})
            continue
        top = float(np.mean(rets))
        # 随机 10 只零假设
        rng = np.random.default_rng(int(d.strftime("%Y%m%d")))
        all_codes = [c for c, v in fwd.items() if v.get("ret") is not None]
        rnd = rng.choice(all_codes, size=min(10, len(all_codes)), replace=False)
        rret = [fwd[c]["ret"] for c in rnd]
        # 成本：换手 × (2×base + illiq)
        turn = None
        if prev:
            turn = 1.0 - len(set(codes) & prev) / max(1, len(codes))
        prev = set(codes)
        # 成交额（当日）
        base = prep.day_base[d]
        amt_map = dict(zip(base["code"], base["amount"]))
        amts = [amt_map[c] for c in codes if c in amt_map and np.isfinite(amt_map[c])]
        cost = 0.0
        if turn and amts and np.isfinite(prep.med_amount.get(d, np.nan)):
            illiq = np.clip(ILLIQ_COEF * prep.med_amount[d] / np.array(amts), 0, COST_CAP)
            cost = float(turn * (2 * BASE_COST + np.nanmean(illiq)))
        # 风格诊断：picks vs 宇宙（roe/rev_g/pe/pb/mv/ret20）
        day = prep.work.iloc[prep.pos_by_date[d]].copy()
        day["_ret20"] = ret20[prep.pos_by_date[d]]
        day["_mv"] = pd.to_numeric(day["total_mv"], errors="coerce") / 1e4
        cols = ["roe_avg", "revenue_growth", "pe_ttm", "pb", "_mv", "_ret20"]
        pk = day[day["code"].astype(str).str.zfill(6).isin(codes)]
        uni_rows = day.loc[prep.day_base[d]["mask"].to_numpy()]
        char = {c: round(float(pd.to_numeric(pk[c], errors="coerce").mean()), 3)
                for c in cols}
        uchar = {c: round(float(pd.to_numeric(uni_rows[c], errors="coerce").mean()), 3)
                 for c in cols}
        recs.append({"date": r["date"], "ok": True, "n": len(rets),
                     "chars_pick": char, "chars_uni": uchar,
                     "top": round(top, 6), "uni": round(float(uni), 6),
                     "excess": round(top - float(uni), 6),
                     "rand_excess": round(float(np.mean(rret)) - float(uni), 6),
                     "cost": round(cost, 6),
                     "net": round(top - float(uni) - cost, 6),
                     "turnover": None if turn is None else round(turn, 4),
                     "tools": r.get("n_tools")})
    good = [x for x in recs if x["ok"]]
    exc = np.array([x["excess"] for x in good])
    net = np.array([x["net"] for x in good])
    rnd = np.array([x["rand_excess"] for x in good])
    diff = exc - rnd
    out = {
        "n_dates": len(good), "mean_excess": round(float(exc.mean()), 6),
        "t": tstat(exc), "ci": boot(exc), "mde80": round(float(2.8 * exc.std(ddof=1)
                                                                / math.sqrt(len(exc))), 6),
        "hit": round(float((exc > 0).mean()), 3),
        "mean_net": round(float(net.mean()), 6), "t_net": tstat(net),
        "rand_mean": round(float(rnd.mean()), 6), "rand_t": tstat(rnd),
        "diff_mean": round(float(diff.mean()), 6), "diff_t": tstat(diff),
        "diff_ci": boot(diff),
        "tools_mean": round(float(np.mean([x["tools"] for x in good])), 2),
        "valid_rate": round(len(good) / len(recs), 3),
        "rows": recs,
    }
    pathlib.Path("logs/tmp/_mc4/_agent_eval.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# 工具驱动选股（LLM 直接在全宇宙上用数据工具筛）", "",
             "> 代码只给 PIT 快照与 screen/count/get_fields；模型自定条件、自取候选、选 10 只；"
             "金标=前向 10 日，基准=**全宇宙等权**；随机 10 只为零假设。", "",
             f"- 决策日：{len(good)}；平均工具调用 {out['tools_mean']}；契约有效 {out['valid_rate']}",
             f"- 毛超额/期：{out['mean_excess']}，t={out['t']}，95%CI={out['ci']}，MDE80={out['mde80']}",
             f"- 净超额/期：{out['mean_net']}，t={out['t_net']}；命中 {out['hit']}",
             f"- 随机 10 只：{out['rand_mean']}，t={out['rand_t']}",
             f"- LLM − 随机：{out['diff_mean']}，t={out['diff_t']}，CI={out['diff_ci']}", "",
             "| 日期 | picks 有效 | 毛超额 | 随机超额 | 净超额 | 工具数 |", "|---|---|---|---|---|---|"]
    for x in recs:
        if x["ok"]:
            lines.append(f"| {x['date']} | {x['n']} | {x['excess']} | {x['rand_excess']} | "
                         f"{x['net']} | {x['tools']} |")
        else:
            lines.append(f"| {x['date']} | 0 | — | — | — | — |")
    lines += ["", "## 读法", "",
              "- 这是**无预筛池**：模型自己定条件，代码不替它选股。",
              "- 只有 LLM−随机 的 CI 不含 0 且 t≥2 才算「LLM 选股有增量」。",
              "- 12 日、MDE 见上；小样本不扩样硬凑。",
              "- ⚠ 小样本教训：6 日时 LLM−随机 = −1.30%（t=−3.00），"
              "补到 12 日 = +0.05%（t=0.04）⇒ 以 12 日为准，6 日那个「显著更差」也是假阳性。"]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
