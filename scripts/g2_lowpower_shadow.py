# -*- coding: utf-8 -*-
"""G-2 **shadow**：把「统计不可测」从 FAIL 里拆出来 —— 只统计影响面，⛔ 不改任何判决。

用户 2026-10-18 批准逐字：「`INCONCLUSIVE_LOW_POWER` 先以 shadow 模式统计影响面
（只记录、不改判决），再决定是否引入。」

═══ 它算的是什么 ═══
顾问（`docs/gate-layering-design-20261018.md` §12.3）给的公式：

    MDE80 ≈ (z_{1-α} + z_{0.80}) · s_NW / sqrt(T_eff)

本仓的结果件里没有 `s_NW` / `T_eff`，但有 `net_per_horizon` 与 `net_t_nw`，且
`t = net / SE` ⇒ **SE = net / t** ⇒ `MDE80 = z · SE`。⇒ ⛔ 不需要另估 `T_eff`。

⭐ 判据（顾问原文的三态）：
  · `MDE80 > δ_econ`                        ⇒ `INCONCLUSIVE_LOW_POWER`（无判别力）
  · `CI 上界 U < δ_econ`                    ⇒ `FAIL_NO_ALPHA`（真的没有）
  · `CI 下界 L > 0` 且 `点估计 > δ_econ`     ⇒ `PASS`
  · 其余（含 `t` 缺失/为 0 ⇒ SE 不可算）      ⇒ `UNDECIDABLE`（⚠ 判不了 ≠ 通过）

═══ ⚠ 三条口径，⛔ 不藏 ═══
1. **δ_econ 本仓没有标定值**（设计件 §10 逐字：L1 参数「人工 + 预注册」）。⇒ 本件**不给结论**，
   只给**曲面**：δ_econ ∈ {0.1%, 0.2%, 0.3%, 0.5%, 1.0%} 各算一遍。⛔ 不许事后挑一个好看的。
2. **样本是「失败集」**：`scripts/_nw_t_rerun_results.jsonl` 的 99 行 = 33 个族 × 3 horizon，
   **全部是 FAIL**（`Counter({'FAIL': 99})`）。⇒ 本件只能说「**在这 99 条 FAIL 里**有多少条无判别力」，
   ⛔ 不能说「全部因子里」。
3. **z 取哪一版**：闸①用的是**双侧** `|t| >= 2` ⇒ 主判用双侧
   `z_{0.975}+z_{0.80}=1.9600+0.8416=2.8016`；单侧 `z_{0.95}+z_{0.80}=2.4865` 并列印出
   （单侧更松 ⇒ 低功效条数更少）。⛔ 两版都给，不许只报对我有利的那一版。

用法：
  python -X utf8 scripts/g2_lowpower_shadow.py
  python -X utf8 scripts/g2_lowpower_shadow.py --selftest
  python -X utf8 scripts/g2_lowpower_shadow.py --json logs/tmp/_g2_shadow_20261018.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "_nw_t_rerun_results.jsonl"

Z_TWO_SIDED = 1.9599639845400540 + 0.8416212335729143   # 2.80159
Z_ONE_SIDED = 1.6448536269514722 + 0.8416212335729143   # 2.48647
Z_CI = 1.9599639845400540
DELTA_GRID = [0.001, 0.002, 0.003, 0.005, 0.010]


def classify(net, t, delta, z_mde):
    """纯函数：单行的 shadow 分类。⛔ 不写库、⛔ 不改任何 verdict。"""
    if net is None or t is None or t == 0:
        return {"state": "UNDECIDABLE", "se": None, "mde80": None,
                "why": "t 缺失或为 0 ⇒ SE=net/t 不可算"}
    se = abs(net / t)
    mde = z_mde * se
    lo, hi = net - Z_CI * se, net + Z_CI * se
    if mde > delta:
        state, why = "INCONCLUSIVE_LOW_POWER", "MDE80 高于 δ_econ ⇒ 该样本本就测不出这个量级"
    elif hi < delta:
        state, why = "FAIL_NO_ALPHA", "CI 上界低于 δ_econ ⇒ 真的没有"
    elif lo > 0 and net > delta:
        state, why = "PASS", "CI 下界>0 且点估计>δ_econ"
    else:
        state, why = "UNDECIDABLE", "三态都不满足（区间跨 δ_econ 或点估计不足）"
    return {"state": state, "se": se, "mde80": mde, "ci": [lo, hi], "why": why}


def load():
    rows = []
    with SRC.open(encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                rows.append(json.loads(ln))
    return rows


def run(as_json: str | None) -> int:
    rows = load()
    print(f"输入：{SRC.relative_to(ROOT).as_posix()}  n={len(rows)}  "
          f"verdict 分布={ {v: sum(1 for r in rows if r['verdict'] == v) for v in {r['verdict'] for r in rows} } }")
    print("⚠ 分母 = 【失败集】的 99 条（33 族 × 3 horizon，全部 FAIL）⇒ 只在这里面谈影响面")
    out = {"as_of_src": SRC.name, "n": len(rows), "delta_grid": DELTA_GRID,
           "z": {"two_sided": Z_TWO_SIDED, "one_sided": Z_ONE_SIDED}, "grid": {}}

    for zname, zval in (("two_sided", Z_TWO_SIDED), ("one_sided", Z_ONE_SIDED)):
        print(f"\n═══ z = {zname}（{zval:.4f}） ═══")
        print(f"{'δ_econ':>8} | {'低功效':>6} {'无α':>5} {'判不了':>6} {'PASS候选':>8} | 低功效占比")
        for d in DELTA_GRID:
            cls = [classify(r.get("net_per_horizon"), r.get("net_t_nw"), d, zval) for r in rows]
            c = {k: sum(1 for x in cls if x["state"] == k)
                 for k in ("INCONCLUSIVE_LOW_POWER", "FAIL_NO_ALPHA", "UNDECIDABLE", "PASS")}
            print(f"{d*100:7.1f}% | {c['INCONCLUSIVE_LOW_POWER']:6d} {c['FAIL_NO_ALPHA']:5d} "
                  f"{c['UNDECIDABLE']:6d} {c['PASS']:8d} | {c['INCONCLUSIVE_LOW_POWER']/len(rows):.1%}")
            out["grid"][f"{zname}@{d}"] = c

    # ── 明细：主口径（双侧 · δ=0.5%）──
    main_d = 0.005
    print(f"\n═══ 明细（z=two_sided · δ_econ={main_d:.1%}）—— 低功效的按 MDE 降序 ═══")
    detail = []
    for r in rows:
        c = classify(r.get("net_per_horizon"), r.get("net_t_nw"), main_d, Z_TWO_SIDED)
        detail.append({"factor": r["factor"], "h": r["h"], "net": r.get("net_per_horizon"),
                       "t": r.get("net_t_nw"), **c})
    detail.sort(key=lambda x: -(x["mde80"] or 0))
    for x in detail:
        if x["state"] != "INCONCLUSIVE_LOW_POWER":
            continue
        print(f"  {x['factor']:<24} h={x['h']:>2} net={x['net']:+.5f} t={x['t']:+.3f} "
              f"SE={x['se']:.5f} MDE80={x['mde80']:.4f}  ⇒ 低功效")
    low = [x for x in detail if x["state"] == "INCONCLUSIVE_LOW_POWER"]
    print(f"\n合计低功效 {len(low)}/{len(rows)}（δ=0.5%）· 其中 3 个 horizon 全低功效的因子：", end="")
    by = {}
    for x in detail:
        by.setdefault(x["factor"], []).append(x["state"] == "INCONCLUSIVE_LOW_POWER")
    full = sorted(k for k, v in by.items() if len(v) == 3 and all(v))
    print(f"{len(full)} 个 → {full}")
    out["detail_delta_0.5pct"] = detail
    out["all3_low_power"] = full

    if as_json:
        p = pathlib.Path(as_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n落盘 {as_json}")
    print("\n⛔ 本件不改任何判决；`INCONCLUSIVE_LOW_POWER` 目前**不是**判决值，只是 shadow 标签。")
    return 0


def selftest() -> int:
    """准则 10/18：两个方向都喂 —— 既证明「会判低功效」，也证明「不会把真·无 alpha 判成低功效」。"""
    cases = [
        # (net,   t,      delta,  期望)
        (0.0001, 0.05,   0.005, "INCONCLUSIVE_LOW_POWER"),   # SE 巨大 ⇒ 测不出 0.5%
        (-0.0030, -5.0,  0.005, "FAIL_NO_ALPHA"),            # SE 小 + 上界远低于 δ
        (0.0100, 6.0,    0.005, "PASS"),                     # 点估计>δ 且下界>0
        (None,   1.0,    0.005, "UNDECIDABLE"),              # 缺 net
        (0.0010, 0.0,    0.005, "UNDECIDABLE"),              # t=0 ⇒ SE 不可算
        (0.0040, 2.0,    0.005, "INCONCLUSIVE_LOW_POWER"),   # SE=0.002 ⇒ MDE=0.0056>δ ⇒ 低功效
    ]
    bad = 0
    for net, t, d, want in cases:
        got = classify(net, t, d, Z_TWO_SIDED)["state"]
        ok = got == want
        print(f"  [{'PASS' if ok else 'FAIL'}] net={net} t={t} δ={d} ⇒ {got:24s} 期望 {want}")
        bad += 0 if ok else 1
    # 双向夹逼：同一行在 δ 放大 100 倍后必须翻成低功效（证明 δ 真的在起作用，⛔ 不是恒真）
    a = classify(0.0100, 6.0, 0.005, Z_TWO_SIDED)["state"]
    b = classify(0.0100, 6.0, 0.020, Z_TWO_SIDED)["state"]
    ok = (a == "PASS" and b == "FAIL_NO_ALPHA")
    print(f"  [{'PASS' if ok else 'FAIL'}] δ 扫描双向：δ=0.5% ⇒ {a} · δ=2.0% ⇒ {b}")
    bad += 0 if ok else 1
    # 入口条件：全空输入不能报绿
    n_und = sum(1 for _ in [classify(None, None, 0.005, Z_TWO_SIDED)] if _["state"] == "UNDECIDABLE")
    ok = n_und == 1
    print(f"  [{'PASS' if ok else 'FAIL'}] 入口：全缺字段 ⇒ UNDECIDABLE（⛔ 不是 PASS）")
    bad += 0 if ok else 1
    print(f"SELFTEST {'PASS' if bad == 0 else 'FAIL'}（{len(cases)+2-bad}/{len(cases)+2}）")
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    return selftest() if a.selftest else run(a.json)


if __name__ == "__main__":
    sys.exit(main())
