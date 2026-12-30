# -*- coding: utf-8 -*-
"""软层评测：把每个臂的 picks 接到同一前向仪器上，出配对统计。

单元：决策日 d × 候选集 F/R × 臂 A。
金标：Top10 等权的前向 h 日收益（同仪器执行/成本）；基准 = 同候选集 50 只等权 + 全宇宙等权。
输出：每臂/每集的净超额、t、bootstrap CI、MDE、命中率、换手、契约失败；臂间配对差。
⛔ 契约失败单列，不插补；⛔ 不用问答分数。
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import sys
from datetime import date

import numpy as np

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from _mc4_fwd_eval import prepare  # noqa: E402

TABLES = pathlib.Path("logs/tmp/_mc4/_soft_tables")
RUNS = pathlib.Path("logs/tmp/_mc4/_soft_runs.jsonl")
OUT_MD = pathlib.Path("docs/mc4-soft-selection-20261212.md")
BASE_COST, ILLIQ_COEF, COST_CAP = 0.001, 0.001, 0.0075
TOKENS = ("ret20", "ret60", "vol20", "tz", "lamt", "pe", "pb", "mv", "roe",
          "nm", "rev_g", "np_g", "dta", "sue", "industry")


def boot_ci(x: np.ndarray, n: int = 10000, seed: int = 7):
    if len(x) < 2:
        return (None, None)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    return (round(float(np.percentile(m, 2.5)), 6),
            round(float(np.percentile(m, 97.5)), 6))


def tstat(x: np.ndarray):
    if len(x) < 2 or x.std(ddof=1) == 0:
        return None
    return round(float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))), 3)


def mde80(x: np.ndarray):
    if len(x) < 2:
        return None
    return round(float(2.8 * x.std(ddof=1) / math.sqrt(len(x))), 6)


def reasons_of(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return {}
    try:
        o = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}
    r = o.get("reasons")
    return r if isinstance(r, dict) else {}


def main() -> int:
    tables = {}
    for s in ("F", "R", "W"):
        for p in TABLES.glob(f"*_{s}.json"):
            tables[(p.stem.split("_")[0], s)] = json.loads(
                p.read_text(encoding="utf-8"))
    raw_runs = [json.loads(l) for l in RUNS.read_text(encoding="utf-8").splitlines() if l.strip()]
    # 同一 (date,set,arm) 保留最后一条（重跑/重试不重复计数）
    _last = {}
    for r in raw_runs:
        k = (r["date"], r["set"], r["arm"])
        old = _last.get(k)
        # 同一 key 优先保留 valid；多个 valid 取最后
        if old is None or r.get("valid") or not old.get("valid"):
            _last[k] = r
    runs = list(_last.values())
    d0 = min(date.fromisoformat(k[0]) for k in tables)
    d1 = max(date.fromisoformat(k[0]) for k in tables)
    prep = prepare(d0, d1, freq="M", h=10, st_mode="none")

    # 逐 run 计算
    recs = []
    prev = {}
    for r in sorted(runs, key=lambda x: (x["date"], x["set"], x["arm"])):
        key = (r["date"], r["set"])
        tab = tables.get(key)
        if tab is None:
            continue
        d = date.fromisoformat(r["date"])
        fwd = prep.fwd.get(d, {})
        codes = [tab["mapping"].get(a) for a in r.get("picks") or []]
        rets = [fwd[c]["ret"] for c in codes if c and c in fwd and fwd[c]["ret"] is not None]
        cand_codes = list(tab["mapping"].values())
        cand_rets = [fwd[c]["ret"] for c in cand_codes
                     if c in fwd and fwd[c]["ret"] is not None]
        uni_mean = prep.uni_mean.get(d)
        if not rets or len(cand_rets) < 10 or uni_mean is None:
            recs.append({**r, "ok": False, "reason_eval": "thin_forward",
                         "n_ret": len(rets), "n_cand": len(cand_rets)})
            continue
        top_mean = float(np.mean(rets))
        cand_mean = float(np.mean(cand_rets))
        # 换手/成本
        pk = (r["date"], r["set"], r["arm"])
        prev_picks = prev.get((r["set"], r["arm"]))
        turn = None
        if prev_picks:
            turn = 1.0 - len(set(codes) & set(prev_picks)) / max(1, len(codes))
        prev[(r["set"], r["arm"])] = set(codes)
        amts = []
        for a in r.get("picks") or []:
            row = next((x for x in tab["rows"] if x["anon"] == a), None)
            if row and row.get("lamt") not in (None, "NA"):
                amts.append(10 ** float(row["lamt"]))
        cost = 0.0
        if turn and amts and np.isfinite(prep.med_amount.get(d, np.nan)):
            illiq = np.clip(ILLIQ_COEF * prep.med_amount[d] / np.array(amts), 0, COST_CAP)
            cost = float(turn * (2 * BASE_COST + np.nanmean(illiq)))
        exc_c = top_mean - cand_mean
        recs.append({**r, "ok": True, "n_ret": len(rets), "n_cand": len(cand_rets),
                     "top_mean": round(top_mean, 6), "cand_mean": round(cand_mean, 6),
                     "uni_mean": round(float(uni_mean), 6),
                     "excess_cand": round(exc_c, 6),
                     "excess_uni": round(top_mean - float(uni_mean), 6),
                     "cost_rate": round(cost, 6),
                     "excess_net": round(exc_c - cost, 6),
                     "turnover": None if turn is None else round(turn, 4)})

    # 聚合
    arms = sorted({x["arm"] for x in recs})
    sets = ["F", "R", "W"]
    agg = {}
    for arm in arms:
        for s in sets:
            v = [x for x in recs if x.get("ok") and x["arm"] == arm and x["set"] == s]
            if not v:
                agg[(arm, s)] = {"n": 0}
                continue
            exc = np.array([x["excess_cand"] for x in v])
            net = np.array([x["excess_net"] for x in v])
            lo, hi = boot_ci(exc)
            agg[(arm, s)] = {
                "n": len(v), "mean_excess": round(float(exc.mean()), 6),
                "t": tstat(exc), "ci": [lo, hi], "mde80": mde80(exc),
                "hit": round(float((exc > 0).mean()), 3),
                "mean_net": round(float(net.mean()), 6), "t_net": tstat(net),
                "turnover": round(float(np.mean([x["turnover"] for x in v
                                                 if x["turnover"] is not None])), 4)
                if any(x["turnover"] is not None for x in v) else None,
                "invalid": sum(1 for x in recs if x["arm"] == arm and x["set"] == s
                               and not x.get("ok")),
            }
    # 契约与理由
    contract = {}
    for arm in arms:
        v = [x for x in runs if x["arm"] == arm]
        contract[arm] = {
            "n": len(v), "valid": sum(1 for x in v if x.get("valid")),
            "invalid": sum(1 for x in v if not x.get("valid")),
            "retries": sum(x.get("retries", 0) for x in v),
        }
    # 理由可核（引用表中字段）
    reason = {}
    for arm in arms:
        ok = tot = 0
        for x in recs:
            if x["arm"] != arm or not x.get("ok"):
                continue
            rs = reasons_of(x.get("raw", ""))
            for a in x.get("picks") or []:
                txt = str(rs.get(a, ""))
                tot += 1
                if any(t in txt for t in TOKENS):
                    ok += 1
        reason[arm] = {"cited": ok, "total": tot,
                       "rate": round(ok / tot, 3) if tot else None}
    # 配对差（同 date,set）
    pairs = {}
    for i, a in enumerate(arms):
        for b in arms[i + 1:]:
            diffs = []
            for s in sets:
                da = {(x["date"], x["set"]): x for x in recs
                      if x.get("ok") and x["arm"] == a and x["set"] == s}
                db = {(x["date"], x["set"]): x for x in recs
                      if x.get("ok") and x["arm"] == b and x["set"] == s}
                for k in set(da) & set(db):
                    diffs.append(da[k]["excess_cand"] - db[k]["excess_cand"])
            if diffs:
                v = np.array(diffs)
                lo, hi = boot_ci(v)
                pairs[f"{a}-{b}"] = {"n": len(v), "mean": round(float(v.mean()), 6),
                                     "t": tstat(v), "ci": [lo, hi]}
    out = {"agg": {f"{k[0]}|{k[1]}": v for k, v in agg.items()},
           "contract": contract, "reason": reason, "pairs": pairs,
           "n_tables": len(tables), "n_runs": len(runs)}
    pathlib.Path("logs/tmp/_mc4/_soft_eval.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = ["# 软层选股消融（2026-12-12）", "",
             "> 单元：决策日 × 候选集(F/R) × 臂；金标=Top10 同仪器前向；"
             "基准=候选集 50 只等权。⛔ 契约失败单列；⛔ 问答分数。", "",
             "## 契约", "", "| 臂 | 调用 | 合法 | 失败 | 重试 |", "|---|---|---|---|---|"]
    for arm in arms:
        c = contract[arm]
        lines.append(f"| {arm} | {c['n']} | {c['valid']} | {c['invalid']} | {c['retries']} |")
    lines += ["", "## 选择超额（相对候选集等权，净额扣成本）", "",
              "| 臂 | 集 | n | 毛超额/期 | t | 95%CI | MDE80 | 命中 | 净超额 | t(净) | 换手 | 理由引字段 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm in arms:
        for s in sets:
            a = agg[(arm, s)]
            if not a.get("n"):
                lines.append(f"| {arm} | {s} | 0 | — | — | — | — | — | — | — | — | — |")
                continue
            r = reason[arm]
            lines.append(f"| {arm} | {s} | {a['n']} | {a['mean_excess']} | {a['t']} | "
                         f"{a['ci']} | {a['mde80']} | {a['hit']} | {a['mean_net']} | "
                         f"{a['t_net']} | {a['turnover']} | {r['rate']} |")
    lines += ["", "## 臂间配对差（同 date,set）", ""]
    for k, v in pairs.items():
        lines.append(f"- {k}: n={v['n']} mean={v['mean']} t={v['t']} CI={v['ci']}")
    lines += ["", "## 读法", "",
              "- `rand` 是零假设：毛超额应≈0；显著偏离说明候选表/前向有偏。",
              "- 只有 `deepseek` 等臂的 CI 不含 0 且 t≥2 才算「软层有 alpha」；"
              "全员含 0 ⇒ 本级设计下判不了/不成立。",
              "- 理由引字段率是**事实/推断**的粗略闸：不引字段的理由不计入可核。",
              "- 契约失败（无效 JSON/代码）单列，不插补。",
              "- **候选池**：F = 3 个现存因子（idio_vol/revenue_growth/fpit_sue）等权 z 的前 50；"
              "R = 全宇宙随机 50；结论条件于这两个池，⛔ 不等于「LLM 从全宇宙选不出」。",
              "- ⚠ **小样本教训**：W 在 7 个决策日曾 +4.3%/期（t=2.36），"
              "补到 12 日回归 +1.02%/期（t=0.57）⇒ 7 日那个「显著」是假阳性。",
              "- **范围**：本测试是**纯结构化**选股（表内无名称/日期/新闻）；"
              "LLM 的优势若有，更可能在信息面，不在表格横截面。",
              "- **不适用**：i问财/妙想是数据/筛选接口，不是聊天选择器；本单元不跑它们，"
              "它们的读数归检索/工具面（已另测）。",
              "- 公告/事件面的正确测试是事件研究（AR/CAR），不是本单元。"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT_MD)
    print(json.dumps({"contract": contract, "pairs": pairs}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
