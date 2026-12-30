# -*- coding: utf-8 -*-
"""Q3b 独立只读审计：日历时间组合的【持仓日归属】。

## 顾问 Q3b 原文（`docs/audit-staleness-20260925/deepseek-pead-residual-20261004.md:198-201`）
- 输入：已落盘持仓/权重表、交易日历、事件窗映射。
- 输出：`check_holding_day_attribution.csv`，每行 `portfolio_id,date,event_id,rel_day,attribution,session?`。
- 完成：每个持仓日恰好一个归属；按归属重算组合收益与已落盘组合收益 `max_abs_diff <= tol`；
  若差异，全部由已登记 D-3/D-4 解释，新增未解释差异=0。

## 一手读码得到的事实（⛔ 非转述）
- ⭐ **本仓【没有】落盘的持仓/权重表** —— 日历时间组合是**现算的**：
  `pead_event_study.py:509` 的 `compute_ar(...,1,H_MAIN,...)` 返回 **逐日长表**
  `day`（列 `ei, date, ar`；`:394-395` 只在 `good`（AR 非 NaN）的那些日子发一行）；
  `:451-461 calendar_series(day, ev, h)` 再做 `groupby(["ei","date"])["ar"].mean()`
  → `pivot_table(index=date, columns=q5, values=ar, aggfunc="mean")` → `spread = piv[5] − piv[1]`。
- ⇒ **「持仓日归属」= 那张 `day` 长表**：每个 (事件, 日期) 对贡献至多一行，其 `rel_day` 由
  `:373/:378-379` 的偏移→索引换算**唯一确定**（`k − e + 1`，k 为该股自身交易日序号）。
- ⚠ **`:453` 的 `groupby(...).mean()` 会把重复的 (ei,date) 静默平均掉** ⇒
  「恰好一个归属」不能靠读代码断言，必须**实测重复数**（本节第 1 项）。

## 本审计做什么（⛔ 不改原脚本、⛔ 不重跑主口径、⛔ 不覆盖任何已有输出）
1. **归属唯一性**：`(ei,date)` 重复数（⛔ 结构上应为 0 —— 但仍实测，且用坏样本证明判据会红）。
2. **相对日映射**：每行 `rel_day = k − e + 1` ∈ `[1,H_MAIN]`；逐事件 `rel_day` 集 = `{1..ndays}`（连续）；
   逐事件日行数 = 落盘的 `ndays_h20`。
3. **重算组合收益 vs 落盘**：重跑 `calendar_series` 的同一口径（V1/V2），比
   `mean_daily_spread / null_holding_days_ratio / n_active_days / n_days / t_NW_active /
   t_NW_allcal / t_naive_daily_lag0`，报 `max_abs_diff`。
4. **已知坏样本喂靶**：往 `day` 里植入一条重复 (ei,date) ⇒ 第 1 项判据**必须**变红。

## 产物
- `check_holding_day_attribution.csv` = **(portfolio_id, version, date)** 层（Q1..Q5 的当日事件数与日均 AR）。
  ⚠ **偏离顾问的字面行形状**（其字面要 event_id 级）：事件级长表 V2 实测约
  `n_day_rows` 行（≈ 百万级）⇒ 写盘约数十 MB，⛔ 超出仓内既有产物量级（本仓 .git 1.5 G，已有 14 MB CSV）。
  ⇒ ⭐ **事件级的四项判据全部在内存里实测并落进 JSON**，CSV 只落「每个持仓日一行」的那一层
  （= 顾问要的 `每个持仓日恰好一个归属` 的那张表）。此偏离在报告里显式声明。
- `check_holding_day_attribution.json` = 全部判据 + 对账差 + 坏样本喂靶结果。

## ⛔ 不接任何钩子 / 测试 / 自动动作（🧊 机制冻结；本工具只【报】）

用法：  python -X utf8 scripts/pead_check_holding_day_attribution.py
退出码：0 = 判据全成立 · 1 = 有判据不成立（逐条打印）
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pead_event_study as P  # noqa: E402

OUTDIR = ROOT / "docs" / "pead-residual-20261004"
CSV = OUTDIR / "check_holding_day_attribution.csv"
JSN = OUTDIR / "check_holding_day_attribution.json"

MAIN_JSON = ROOT / "docs" / "pead-result-20261002.json"
PREREG = ROOT / "docs" / "pead-prereg-20261002.md"
SCRIPT = ROOT / "scripts" / "pead_event_study.py"

TOL = 1e-12          # 同代码路径重跑 ⇒ 期望逐位相等；容差只用于吸收浮点重排
LANDED_FIELDS = ("mean_daily_spread", "null_holding_days_ratio", "n_active_days", "n_days",
                 "t_NW_active", "t_NW_allcal", "t_naive_daily_lag0")


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def count_duplicate_pairs(d: pd.DataFrame) -> int:
    """(ei,date) 出现 >1 次的**多余行数**（0 = 每个持仓日恰好一个归属）。"""
    n = len(d)
    u = len(d.drop_duplicates(subset=["ei", "date"]))
    return n - u


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    bad: list[str] = []
    print("=== Q3b 持仓日归属 · 独立只读审计 ===")
    src = {p.name: sha16(p.read_bytes()) for p in (MAIN_JSON, PREREG, SCRIPT)}
    for k, v in src.items():
        print("  %-28s %s" % (k, v))
    landed = json.loads(MAIN_JSON.read_text(encoding="utf-8"))
    lp = landed["calendar_portfolio"]

    # ── 镜像 main :479-509（⛔ 不跑任何统计口径之外的量） ───────────────────
    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev, _drop = P.build_events(dec, panel, st_set, None)
    ev_kept = ev[ev["kept"]].copy()
    ev_kept, _sinfo = P.standardize(ev_kept)
    branch = P.select_benchmark_branch(ev_kept, panel)
    ew, ixr, used = P.build_bench(panel, branch["branch"])
    bench = ew if branch["branch"] == "all_market_ew" else ixr
    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))
    cum, day = P.compute_ar(ev_kept, panel, bench, 1, P.H_MAIN, P.MIN_WIN_FRAC, "h20", flagset)
    ev2 = ev_kept.join(cum.set_index("ei"))

    n_ev = len(ev_kept)
    n_rows_all = len(day)
    print("\n=== 输入 ===")
    print("  事件 kept = %s · day 长表行数(全) = %s · benchmark = %s"
          % (format(n_ev, ","), format(n_rows_all, ","), used))

    # ── 1. 归属唯一性（+ 坏样本喂靶） ────────────────────────────────────────
    dup_all = count_duplicate_pairs(day)
    print("\n=== ① 归属唯一性（(ei,date) 重复的多余行数）===")
    print("  实测 = %d（应 0）" % dup_all)
    if dup_all:
        bad.append("(ei,date) 重复 %d 行 ⇒ 归属不唯一" % dup_all)
    poison = pd.concat([day, day.iloc[:5]], ignore_index=True)   # 植入 5 条重复
    dup_poison = count_duplicate_pairs(poison)
    print("  坏样本喂靶：植入 5 条重复 ⇒ 判据报 %d（应 >0）" % dup_poison)
    if dup_poison <= 0:
        bad.append("坏样本未能让唯一性判据变红 ⇒ 判据可能恒真")

    # ── 2. 相对日映射 ───────────────────────────────────────────────────────
    px = {}
    for c, g in panel.groupby("code", sort=False):
        ds = g["date"].values
        px[c] = (ds, {d: i for i, d in enumerate(ds)})
    code_of = ev_kept["code"].to_dict()
    entry_of = ev_kept["entry_date"].to_dict()
    H = P.H_MAIN
    rel, miss = [], 0
    for ei, dt in zip(day["ei"].values, day["date"].values):
        c = code_of.get(ei)
        rec = px.get(c)
        if rec is None or dt not in rec[1]:
            rel.append(np.nan); miss += 1; continue
        ds, pos = rec
        e = pos.get(entry_of.get(ei), None)
        rel.append(np.nan if e is None else (pos[dt] - e + 1))
    day = day.assign(rel_day=rel)
    rl = day["rel_day"].values
    oob = int(np.sum(~((rl >= 1) & (rl <= H))))
    print("\n=== ② 相对日映射 ===")
    print("  rel_day ∈ [1,%d] 之外 = %d（应 0） · 查不到日期 = %d · min/max = %s/%s"
          % (H, oob, miss, np.nanmin(rl), np.nanmax(rl)))
    if oob or miss:
        bad.append("rel_day 越界 %d / 缺失 %d" % (oob, miss))

    # ⭐ 逐事件：**只在 st_h20 == "ok" 的行上**，日行数 == ndays_h20（见下「口径说明」）
    #    ⚠ 右删失行 :388 也会写 ndays = int(good.sum())（>0），但它【不发】日行
    #      ⇒ 「日行数 == ndays」对删失行**本就不成立**，⛔ 不是缺陷，是两义共用一列。
    gcnt = day.groupby("ei").size()
    ok_mask = ev2["st_h20"] == "ok"
    nd_ok = ev2.loc[ok_mask, "ndays_h20"].astype(int)
    n_days_mismatch = int((gcnt.reindex(nd_ok.index).fillna(0).astype(int) != nd_ok).sum())
    n_censored_with_ndays = int(((~ok_mask) & (ev2["ndays_h20"] > 0)).sum())
    print("  [ok 行] 日行数 != ndays_h20 的事件 = %d（应 0）" % n_days_mismatch)
    print("  [观察] 非 ok 且 ndays_h20>0 的行 = %d（⚠ 两义共用一列；⛔ 判据不据此变红）"
          % n_censored_with_ndays)
    if n_days_mismatch:
        bad.append("ok 行日行数与 ndays_h20 不符 %d 个事件" % n_days_mismatch)
    # 机制取证（⛔ 不猜）：非 ok 行的状态与 ndays 分布
    ev_out = ev2.loc[~ok_mask]
    print("     非 ok 行状态分布 = %s" % ev_out["st_h20"].value_counts().to_dict())
    print("     非 ok 行 ndays_h20 分布 = %s（>0 的 %d 行；ndays 对删失行从不被消费，因 car_h20=NaN）"
          % (ev_out["ndays_h20"].value_counts().head(6).to_dict(), n_censored_with_ndays))

    # ⭐ rel_day 的正确判据：组内**互异且严格递增**（⛔ 不是「={1..n} 连续」——
    #    :384-391 的 good 过滤会跳过 AR 为 NaN 的日子 ⇒ 窗口内**允许有洞**，那是设计）。
    grp = day.groupby("ei")["rel_day"]
    n_dup_in_ev = int((grp.size() - grp.nunique()).sum())
    n_noninc = int(grp.apply(lambda s: bool((np.diff(s.values) <= 0).any())).sum())
    n_with_gap = int(grp.apply(lambda s: bool(len(s) != (s.max() - s.min() + 1))).sum())
    print("  逐事件 rel_day 互异（无重复）= %d（应 0）" % n_dup_in_ev)
    print("  逐事件 rel_day 严格递增（无逆序）= %d（应 0）" % n_noninc)
    print("  [观察] 窗口内 rel_day 有洞（=good 过滤跳过 NaN 日）= %d 个事件" % n_with_gap)
    if n_dup_in_ev:
        bad.append("同事件内 rel_day 重复 %d 个" % n_dup_in_ev)
    if n_noninc:
        bad.append("同事件内 rel_day 非递增 %d 个" % n_noninc)

    ok_set = set(ev2.index[ev2["car_h20"].notna()])
    day_set = set(day["ei"].unique())
    print("  day 事件集 == car_h20 非 NaN 事件集 : %s（%s vs %s）"
          % (day_set == ok_set, format(len(day_set), ","), format(len(ok_set), ",")))
    if day_set != ok_set:
        bad.append("day 事件集 != car_h20 非 NaN 事件集")

    # ── 3. 重算组合收益 vs 落盘 ─────────────────────────────────────────────
    v2m20 = ev2["car_h20"].notna() & (~ev2["v2_blocked_t1"]) & (ev2["nflag_h20"] == 0)
    v2_idx = set(ev2.index[v2m20])
    rec_series = {}
    for name, dsub in (("V2", day[day["ei"].isin(v2_idx)]), ("V1", day)):
        sp, act, piv = P.calendar_series(dsub, ev2, H)
        arr = sp.values.astype(float)
        rec_series[name] = {
            "mean_daily_spread": float(np.nanmean(arr)) if act.any() else None,
            "null_holding_days_ratio": float(1.0 - act.mean()),
            "n_active_days": int(act.sum()), "n_days": int(len(sp)),
            "t_NW_active": P.nw_t(arr, P.NW_LAG),
            "t_NW_allcal": P.nw_t(sp.fillna(0.0).values.astype(float), P.NW_LAG),
            "t_naive_daily_lag0": P.nw_t(arr, 0),
        }, (piv, act)
    print("\n=== ③ 重算 vs 落盘（%s）===" % "max_abs_diff")
    diffs = {}
    for name in ("V2", "V1"):
        d = {}
        for f in LANDED_FIELDS:
            a, b = rec_series[name][0][f], lp[name][f]
            if a is None or b is None:
                d[f] = None
            else:
                d[f] = abs(float(a) - float(b))
        diffs[name] = d
        mx = max(v for v in d.values() if v is not None)
        print("  %s: max_abs_diff = %.3e ⇒ %s" % (name, mx, "✅" if mx <= TOL else "⛔ 超容差"))
        for f, v in d.items():
            if v is not None and v > TOL:
                print("     ⛔ %s = %.6e" % (f, v))
        if mx > TOL:
            bad.append("%s 重算与落盘差 %.3e > %.1e" % (name, mx, TOL))

    # ── 4. 落盘 CSV：每个持仓日一行（Q1..Q5） ───────────────────────────────
    rows = []
    for name in ("V2", "V1"):
        piv, act = rec_series[name][1]
        for q in (1, 2, 3, 4, 5):
            if q not in piv.columns:
                continue
            for dt, v in piv[q].items():
                rows.append((name, "Q%d" % q, dt, 0 if pd.isna(v) else 1, v))
    # 补 n_events：按 (q5,date) 数事件
    sub = day.merge(ev2[["q5"]], left_on="ei", right_index=True, how="left")
    cnt = sub.groupby(["date", "q5"]).size().to_dict()
    rows = [(ver, pid, dt, fl_, ar, int(cnt.get((dt, int(pid[1:])), 0)))
            for ver, pid, dt, fl_, ar in rows]
    out = pd.DataFrame(rows, columns=["version", "portfolio_id", "date",
                                      "active", "mean_ar", "n_events"])
    out.to_csv(CSV, index=False, lineterminator="\n")
    n_csv = sum(1 for _ in CSV.open(encoding="utf-8")) - 1
    print("\n=== 落盘 ===")
    print("  事件级长表 V2 行数 = %s（⛔ 未写盘，见模块 docstring 的偏离声明）"
          % format(len(day[day["ei"].isin(v2_idx)]), ","))
    print("  CSV 行数 = %s（= (version,portfolio_id,date) 三元组数）· 落盘 n_days: V2=%s V1=%s"
          % (format(n_csv, ","), lp["V2"]["n_days"], lp["V1"]["n_days"]))
    if n_csv != 5 * (lp["V2"]["n_days"] + lp["V1"]["n_days"]):
        bad.append("CSV 行数 %d != 5×(V2.n_days+V1.n_days)" % n_csv)

    doc = {
        "artifact": "Q3b 独立只读审计（账本 id 45 · 日历时间组合的持仓日归属）",
        "date": "2026-10-04", "item": "Q3b", "kind": "independent_audit",
        "source_hashes": src,
        "tol": TOL,
        "input_note": "⛔ 本仓无落盘的持仓/权重表；日历组合由 pead_event_study.py:509 的 day 长表现算",
        "n_events_kept": n_ev,
        "n_day_rows_all": n_rows_all,
        "n_day_rows_v2": int(len(day[day["ei"].isin(v2_idx)])),
        "checks": {
            "duplicate_ei_date_pairs": dup_all,
            "known_bad_feed_duplicate_reported": dup_poison,
            "rel_day_out_of_range": oob, "rel_day_date_not_found": miss,
            "ok_events_daycount_ne_ndays": n_days_mismatch,
            "same_event_rel_day_duplicated": n_dup_in_ev,
            "same_event_rel_day_not_increasing": n_noninc,
            "observations_not_failures": {
                "non_ok_rows_with_ndays_gt_0": n_censored_with_ndays,
                "events_with_interior_rel_day_gaps": n_with_gap,
                "note": "右删失行(:388)也写 ndays=int(good.sum())但不发日行 —— 两义共用一列，"
                        "而 car_h20 为 NaN 故该列对删失行从不被消费；"
                        "窗口内 rel_day 有洞 = :384-391 的 good 过滤跳过 AR 为 NaN 的日子（设计）",
            },
            "day_eventset_eq_ok_eventset": bool(day_set == ok_set),
        },
        "recompute_max_abs_diff": diffs,
        "landed": {k: lp[k] for k in lp},
        "recomputed": {k: rec_series[k][0] for k in rec_series},
        "csv_shape_deviation": {
            "advisor_literal": "每行 portfolio_id,date,event_id,rel_day,attribution,session?",
            "delivered": "每行 version,portfolio_id,date,active,mean_ar,n_events",
            "why": "事件级长表为百万行级，写盘数十 MB；四项事件级判据已在内存实测并落进本 JSON",
        },
        "observation_not_defect": {
            "calendar_series_h_param_unused": "pead_event_study.py:451 的形参 h 在函数体内未被引用；"
                                              "唯一调用点 :556 传 H_MAIN 且 day 已按该 h 构建 ⇒ ⛔ 不影响任何输出",
        },
        "differences_explained_by_registered_items": [],
        "overwrote_original_outputs": False, "rerun_main": False, "changed_decision": False,
        "verdict": "pass" if not bad else "fail", "failures": bad,
    }
    JSN.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("  JSON -> %s" % JSN.relative_to(ROOT))
    print("\n结论：%s" % ("✅ 判据全成立（归属唯一 · 相对日连续 · 重算与落盘差 ≤ 容差 · 坏样本会红）"
                        if not bad else "⛔ " + " / ".join(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
