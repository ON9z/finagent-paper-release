# -*- coding: utf-8 -*-
"""回归子集构建器 —— 让下一臂**不必跑两遍全量**就能同时量「A 轴修好了」与「没弄坏别的轴」。

来源：2026-10-26 夜的外部顾问咨询（`logs/tmp/_mc4/advisor_20261026/A1_deepseek.md` §4）。
顾问的式子（⭐ 我采纳，但**分母改用实测**，⛔ 不用顾问举例的 82）：

    K_hat = 744 + F − B_A − B_O
    B_O   ≈ (N_nonA_correct / n_canary) × B_canary      ← 把 canary 上的回归外推到全体

四个子集（每个都只由**基线那一次的判定**划分，⛔ 不用待评模型的输出划分 —— 否则是循环）：
  1. `A_fail`       基线在 A 轴（industry 参数）上错的 K 层题      → 量 F（修好几道）
  2. `A_control`    基线在 A 轴上**对**的 K 层题                  → 量 B_A（别把对的改坏）
  3. `Competitor`   期望值**就是竞争桶那一级名**且基线对的题       → 量竞争桶被压剂量后的回归
  4. `NonA_canary`  非 A 轴、基线对的 K 层题，按 pair 分层抽 200     → 外推 B_O

⚠ 口径（⛔ 事后不改）：
  · 「A 轴题」= 该题 `criteria.args`/`args_any` 里**出现 industry 键**。
  · 「基线对/错」只读 `--res` 那一个臂的 `ok` 字段。
  · canary 的抽样用**固定 seed**，且把 seed 与分层的键一起写进产物，保证可复现。

跑法：
  python -X utf8 scripts/_regression_subset_builder_20261026.py \
     --res  logs/holdout/tc1095_run_20261026/s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json \
     --ks   logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json \
     --tasks logs/holdout/tc1095_run_20261026/tasks.jsonl \
     --out  logs/tmp/_mc4/SUBSETS_v6_20261026.json [--canary 200] [--seed 20261026]

退出码：0 = 正常；2 = 输入缺失 / 结构不符 / 子集为空（⚠ 空子集**必须红**：
      一个空子集会让「回归 0 道」看起来像「没有回归」—— 那是 fail-open）。
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import random
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]

# 从判分器 why 里抓「模型实得的 industry 值」（三种措辞都覆盖，见 _a_axis_census_20261026.py）
GOT = re.compile(r"'industry': '([^']+)'|参数 'industry' 值错: 期望 '[^']+' 实得 '([^']+)'"
                 r"|参数 industry='([^']+)' 不可执行")


def jloadl(p: pathlib.Path):
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def expected_industries(criteria: dict) -> set[str]:
    """该题接受的全部 industry 取值（args 与 args_any 并）。"""
    out: set[str] = set()
    a = criteria.get("args") or {}
    if isinstance(a, dict) and "industry" in a:
        out.add(str(a["industry"]))
    for alt in (criteria.get("args_any") or []):
        if isinstance(alt, dict) and "industry" in alt:
            out.add(str(alt["industry"]))
    return out


def sha_ids(ids) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", required=True)
    ap.add_argument("--ks", required=True)
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--canary", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261026)
    # ⚠ 全量的 A_control(426) 让「四子集」合计 916 ≈ 全量 906 —— 便宜的路径其实不便宜。
    #   它真正省时的地方是**多 checkpoint 扫描**（每 epoch 一次）：那时用 --subsample-controls 150
    #   ⇒ 每次 82+150+150+200 = 582（≈40 min vs 全量 ≈1h）。⛔ 最终判决仍须跑全量。
    ap.add_argument("--subsample-controls", type=int, default=0)
    a = ap.parse_args()

    for p in (a.res, a.ks, a.tasks):
        if not pathlib.Path(p).exists():
            print("⛔ 输入不存在：%s ⇒ 判不了（⛔ 不是「子集为空」）" % p)
            return 2

    res = json.loads(pathlib.Path(a.res).read_text(encoding="utf-8"))
    if "detailed" not in res:
        print("⛔ 结果件无 detailed 段")
        return 2
    arm = next(iter(res["detailed"]))
    okmap = {r["id"]: bool(r.get("ok")) for r in res["detailed"][arm]}
    kids = set(json.loads(pathlib.Path(a.ks).read_text(encoding="utf-8"))["ids"])
    tasks = {t["id"]: t for t in jloadl(pathlib.Path(a.tasks))}

    A_fail, A_ctrl = [], []
    wrong_got: set[str] = set()      # 基线在 A_fail 上**实际吐错**的 industry 值
    nonA_pool = collections.defaultdict(list)
    for tid in kids:
        t = tasks.get(tid)
        if t is None:
            continue
        inds = expected_industries(t.get("criteria") or {})
        ok = okmap.get(tid)
        if ok is None:
            continue
        if inds:
            if ok:
                A_ctrl.append(tid)
            else:
                A_fail.append(tid)
                why = next((r.get("why") or "" for r in res["detailed"][arm] if r["id"] == tid), "")
                for m in GOT.finditer(why):
                    v = next((g for g in m.groups() if g), None)
                    if v and v not in inds:
                        wrong_got.add(v)
        elif ok:
            nonA_pool[t.get("pair") or "?"].append(tid)

    # ⭐ 竞争桶必须**从基线实际误吐的值反推**，⛔ 不是「所有含 industry 的题」。
    #   第一版写成后者 ⇒ Competitor_control 与 A_control 的 sha 完全相同（426 = 426），
    #   这个子集就退化成了 A_control 的副本，量不到「压低剂量那一侧的回归」。
    comp_ctrl = []
    for tid in kids:
        t = tasks.get(tid)
        if t is None or not okmap.get(tid):
            continue
        if expected_industries(t.get("criteria") or {}) & wrong_got:
            comp_ctrl.append(tid)

    # 分层抽 canary：按 pair 比例分配，至少 1 题/层
    rng = random.Random(a.seed)
    total_pool = sum(len(v) for v in nonA_pool.values())
    canary: list[str] = []
    if total_pool:
        for pair, ids in sorted(nonA_pool.items()):
            k = max(1, round(a.canary * len(ids) / total_pool))
            canary += rng.sample(sorted(ids), min(k, len(ids)))
        canary = sorted(canary)[: a.canary]

    ac, cc = sorted(A_ctrl), sorted(set(comp_ctrl))
    sub_factors = {}
    if a.subsample_controls:
        n = a.subsample_controls
        if len(ac) > n:
            sub_factors["A_control"] = len(ac) / n
            ac = sorted(rng.sample(ac, n))
        if len(cc) > n:
            sub_factors["Competitor_control"] = len(cc) / n
            cc = sorted(rng.sample(cc, n))

    subsets = {
        "A_fail": sorted(A_fail),
        "A_control": ac,
        "Competitor_control": cc,
        "NonA_canary": canary,
    }
    empty = [k for k, v in subsets.items() if not v]
    if empty:
        print("⛔ 子集为空：%s ⇒ 判不了（⚠ 空子集会让「0 道回归」看起来像「没回归」）" % empty)
        return 2

    n_nonA_correct = total_pool
    doc = {
        "_what": "v6 回归子集（顾问 §4 的四子集设计）",
        "_source_result": pathlib.Path(a.res).name,
        "_arm": arm,
        "_baseline_K_ok": sum(1 for t in kids if okmap.get(t)),
        "_rule": "按**基线那一次**的判定划分；⛔ 不用待评模型的输出划分（否则循环）",
        "seed": a.seed, "canary_target": a.canary,
        "sizes": {k: len(v) for k, v in subsets.items()},
        "total_cost_n": sum(len(v) for v in subsets.values()),
        "subsample_factors": sub_factors,   # ⚠ 抽样时，子集上的回归数 × 此因子 = 该轴回归估计
        "wrong_got_values": sorted(wrong_got),
        "sha256": {k: sha_ids(v) for k, v in subsets.items()},
        "Estimator": {
            "formula": "K_hat = K_base + F - B_A - B_O，其中 B_O ≈ (n_nonA_correct / n_canary) * B_canary",
            "K_base": sum(1 for t in kids if okmap.get(t)),
            "n_nonA_correct": n_nonA_correct,
            "n_canary": len(canary),
            "extrapolation_factor": (n_nonA_correct / len(canary)) if canary else None,
            "go_no_go": {
                "F_min": 60, "B_A_max": 5, "B_competitor_max": 5, "B_canary_pp_max": 3.0,
                "note": "⚠ 阈值照抄顾问给的经验值（⛔ 非本仓实测标定）；进全量前再复核一次",
            },
        },
        "ids": subsets,
    }
    pathlib.Path(a.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    print("基线 K 层对：%d/%d" % (doc["_baseline_K_ok"], len(kids)))
    for k in ("A_fail", "A_control", "Competitor_control", "NonA_canary"):
        print("  %-20s %4d  sha %s" % (k, len(subsets[k]), doc["sha256"][k][:12]))
    print("外推因子 B_O ≈ %.3f × B_canary" % doc["Estimator"]["extrapolation_factor"])
    print("→ %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
