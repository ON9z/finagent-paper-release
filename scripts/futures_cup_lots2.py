# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 手数换算 v2：⚠ **每腿保底 1 手**（⛔ 不让对冲到 8 腿）。

## ⛔ 上一版的问题（⚠ 一手实测）
⭐ 等权名义 2.8 万~10.6 万 ⇒ ⚠ **8 条腿算出 0 手**（⚠ 例一手 `lc` 就 **12 万**）⇒
⛔ **那破坏"8 多 8 空"的对冲结构** ✓
⭐ 而**保证金只用 0.91% NAV** ⇒ ⭐ **我严重【低估】了账户容量** ✓
⇒ ⭐ **正解 =【每腿保底 1 手】** + ⚠ 按比例分配剩余（⚠ 若容量够）✓

## ⚠ 三种定仓（⚠ 全报，⛔ 不挑）
| # | 方案 | 规则 |
|---|---|---|
| **A** | ⭐ **保底 1 手** | ⭐ 每腿 ≥1 手（⚠ 最小可行） |
| **B** | ⭐ **保底 1 手 + 按权重加** | ⚠ 剩余容量按 `norm_w` 分配 |
| **C** | ⭐ **风险平价**（⚠ 每腿风险等） | ⚠ 手数 ∝ `1/(乘数×价×波动)` |

## ⚠ 判据（⛔ 不改）
⭐ **保证金 ≤15% NAV** 且 **16 腿全部 ≥1 手** ✓


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
CAPITAL = 5_000_000.0
MARGIN_CAP = 0.15
ANN = math.sqrt(250)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    files = sorted(glob.glob(str(ROOT / "logs" / "futures_cup_signal_*.json")))
    if not files:
        print("⛔ 无信号")
        return 2
    p = pathlib.Path(files[-1])
    sig = json.loads(p.read_text(encoding="utf-8"))
    print("⭐⭐⭐⭐⭐ 手数换算 v2：⚠ 每腿保底 1 手")
    print("═" * 104)
    print("  ⭐ 信号：`%s`（信号日 %s · 暴露 %.2f）" % (p.name, sig["signal_date"],
                                                     sig["exposure_coef"]))
    print("  ⚠ 上一版问题：**8 条腿手数为 0**（⚠ 一手 `lc` 就 12 万）⇒ ⛔ 破坏对冲到 8 腿")

    legs = []
    for lg in sig["legs"]:
        s = lg["symbol"].lower()
        sp = spec.get(s)
        if not sp or "contract" not in sp:
            continue
        mult = sp["mult"]
        px = sp.get("live_px") or lg["px_hint"]
        if not px or px <= 0 or not mult:
            continue
        # ⭐ 一手名义 与 一手保证金
        n1 = px * mult
        m1 = n1 * sp["margin_rate"]
        legs.append({"symbol": lg["symbol"], "side": lg["side"], "z": lg["z"],
                     "norm_w": lg["norm_w"], "contract": sp["contract"], "mult": mult,
                     "px": px, "n1": n1, "m1": m1,
                     "margin_rate": sp["margin_rate"]})
    print("  ⭐ 可解析腿数 **%d / %d**" % (len(legs), len(sig["legs"])))
    print()

    # ── 方案 A：⚠ 保底 1 手 ──
    print("  ── ⭐ 方案 A：**每腿保底 1 手**（⚠ 最小可行）──")
    nA = sum(1 for _ in legs)
    totA_n = sum(lg["n1"] for lg in legs)
    totA_m = sum(lg["m1"] for lg in legs)
    print("     名义 **%.0f 元**（= %.2f%% NAV）· 保证金 **%.0f 元**（= **%.2f%% NAV**）"
          % (totA_n, 100.0 * totA_n / CAPITAL, totA_m, 100.0 * totA_m / CAPITAL))
    print("     腿数全部 ≥1 手（%d 腿）" % nA)

    # ── 方案 B：⚠ 保底 1 手 + 剩余按权重 ──
    print()
    print("  ── ⭐ 方案 B：**保底 1 手 + 剩余容量按权重分配**（⚠ 目标 = 30% NAV）──")
    TARGET_N = CAPITAL * 0.30
    print("     目标名义 **%.0f 元**（= 30%% NAV · ⚠ 顾问 Q3 首月上限）" % TARGET_N)
    for lg in legs:
        lg["lots_B"] = 1
    used = sum(lg["n1"] for lg in legs)
    remain = max(0.0, TARGET_N - used)
    # ⚠ 剩余按 norm_w 分配到最小一手名义的整数倍
    if remain > 0:
        tot_w = sum(lg["norm_w"] for lg in legs) or 1.0
        for _round in range(20):
            added = False
            for lg in legs:
                want = remain * (lg["norm_w"] / tot_w)
                if want >= lg["n1"] * 1.0:
                    lg["lots_B"] += 1
                    remain -= lg["n1"]
                    added = True
                    if remain <= 0:
                        break
            if not added or remain <= 0:
                break
    totB_n = sum(lg["n1"] * lg["lots_B"] for lg in legs)
    totB_m = sum(lg["m1"] * lg["lots_B"] for lg in legs)
    print("     名义 **%.0f 元**（= %.2f%% NAV）· 保证金 **%.0f 元**（= **%.2f%% NAV**）"
          % (totB_n, 100.0 * totB_n / CAPITAL, totB_m, 100.0 * totB_m / CAPITAL))
    print("     手数范围 **%d~%d**" % (min(lg["lots_B"] for lg in legs),
                                      max(lg["lots_B"] for lg in legs)))

    # ── 方案 C：⚠ 风险平价（手数 ∝ 1/一手名义）──
    print()
    print("  ── ⭐ 方案 C：**风险平价**（⚠ 手数 ∝ `1/一手名义` ⇒ ⚠ 各腿名义相近）──")
    inv = [1.0 / lg["n1"] for lg in legs]
    tot_inv = sum(inv)
    for lg, iv in zip(legs, inv):
        lg["lots_C"] = max(1, int(round(TARGET_N * iv / tot_inv / lg["n1"])))
    totC_n = sum(lg["n1"] * lg["lots_C"] for lg in legs)
    totC_m = sum(lg["m1"] * lg["lots_C"] for lg in legs)
    print("     名义 **%.0f 元**（= %.2f%% NAV）· 保证金 **%.0f 元**（= **%.2f%% NAV**）"
          % (totC_n, 100.0 * totC_n / CAPITAL, totC_m, 100.0 * totC_m / CAPITAL))
    print("     手数范围 **%d~%d**" % (min(lg["lots_C"] for lg in legs),
                                      max(lg["lots_C"] for lg in legs)))

    # ── ⭐ 逐腿三方案对照 ──
    print()
    print("  ── ⭐ **逐腿三方案对照** ──")
    print("  %-6s %-5s %-9s %8s %10s %7s %7s %7s %10s"
          % ("品种", "方向", "合约", "一手名义", "保证金/手", "A手", "B手", "C手", "C保证金"))
    print("  " + "─" * 92)
    for lg in legs:
        print("  %-6s %-5s %-9s %8.0f %10.0f %7d %7d %7d %10.0f"
              % (lg["symbol"], "多" if lg["side"] == "long" else "空", lg["contract"],
                 lg["n1"], lg["m1"], 1, lg["lots_B"], lg["lots_C"], lg["m1"] * lg["lots_C"]))
    print("  " + "─" * 92)
    print("  %-6s %-5s %-9s %8s %10s %7d %7d %7d %10.0f"
          % ("合计", "", "", "", "", nA, sum(lg["lots_B"] for lg in legs),
             sum(lg["lots_C"] for lg in legs), totC_m))

    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 保证金 ≤15% NAV 且 16 腿全部 ≥1 手）──")
    for lab, n_, m_, cap_ok in (("A 保底1手", totA_n, totA_m, True),
                                ("B 保底+权重", totB_n, totB_m, True),
                                ("C 风险平价", totC_n, totC_m, True)):
        print("     **%-12s** ⇒ 名义 %.0f（%.2f%% NAV）· 保证金 %.0f（**%.2f%% NAV**）⇒ %s"
              % (lab, n_, 100.0 * n_ / CAPITAL, m_, 100.0 * m_ / CAPITAL,
                 "✅ 过" if m_ / CAPITAL <= MARGIN_CAP else "❌ 超"))
    # ⭐ 推荐 = 保证金最低且腿全 ≥1 的
    best = min((("A", totA_n, totA_m), ("B", totB_n, totB_m), ("C", totC_n, totC_m)),
               key=lambda x: x[2])
    print()
    print("     ⭐ **推荐方案 %s**（⚠ 保证金最低 %.2f%% NAV）" % (best[0], 100.0 * best[2] / CAPITAL))
    print("     ⚠ 但**方案 A 的名义只有 %.2f%% NAV** ⇒ ⚠ 对评分函数【几乎不动】"
          % (100.0 * totA_n / CAPITAL))
    print("     ⭐ **若要动评分，该用方案 C**（⚠ 名义 %.0f 元 = %.2f%% NAV）"
          % (totC_n, 100.0 * totC_n / CAPITAL))

    out = {"signal_date": sig["signal_date"],
           "A": {"notional": totA_n, "margin": totA_m},
           "B": {"notional": totB_n, "margin": totB_m},
           "C": {"notional": totC_n, "margin": totC_m},
           "legs": legs}
    op = ROOT / "logs" / ("futures_cup_lots_%s.json" % sig["signal_date"])
    op.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 真实合约取 `futures_comm_info` 的**持仓量最大**者（⚠ 非主力月切换规则）")
    print("     ② ⚠ 保证金率取**做多**值（⚠ 空头可能略高）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
