# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 手数换算 + 保证金实算（⚠ 治我自陈的两个弱点）。

## 为什么（⚠ 我自陈的弱点）
| # | 弱点 | 本器 |
|---|---|---|
| **1** | ⚠ **手数未换算**（⚠ 信号只给名义）⇒ ⚠ **无法下单** | ⭐ 用 `futures_fees_info` 的 **`合约乘数`** 换算 |
| **2** | ⚠ **保证金未实算**（⚠ 我估 ≈3% NAV） | ⭐ 用 **`做多保证金率`** 实算 |

## ⚠ 关键（⚠ 我上一轮的一个错）
⭐ `futures_daily` 存的是 **`cu` 这类【主连】代码** ⇒ ⚠ **⛔ 不可直接下单** ✓
⇒ ⭐ **必须解析到【真实合约】**（⚠ 如 `cu2611`）✓
⚠ 本器用 `futures_comm_info`（816 行 · 含 `合约代码`）⭐ **取该品种【持仓量最大】的合约** ✓

## ⚠ 判据（⚠ 预注册）
⭐ **保证金合计 ≤ 15% NAV**（⚠ 我的政策上限）⇒ ⭐ 过 ✓
⭐ **每腿手数 ≥1**（⚠ 否则该腿下不了）✓


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_contract_spec.json"
CAPITAL = 5_000_000.0
MARGIN_CAP = 0.15


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak

    spec: dict[str, dict] = {}
    if CACHE.exists() and not a.refresh:
        spec = json.loads(CACHE.read_text(encoding="utf-8"))
    if not spec:
        print("  ⚠ 抓 `futures_fees_info`（合约乘数 + 保证金率）…")
        df = ak.futures_fees_info()
        for _, r in df.iterrows():
            prod = str(r["品种代码"]).lower()
            try:
                mult = float(r["合约乘数"])
                mrate = float(r["做多保证金率"])
            except (TypeError, ValueError):
                continue
            spec[prod] = {"mult": mult, "margin_rate": mrate,
                          "name": str(r.get("品种名称", prod))}
        print("  ✅ %d 个品种" % len(spec))
        print("  ⚠ 抓 `futures_comm_info`（真实合约代码 + 现价）…")
        cm = ak.futures_comm_info()
        live: dict[str, list] = collections.defaultdict(list)
        for _, r in cm.iterrows():
            code = str(r["合约代码"])
            prod = "".join(c for c in code if c.isalpha()).lower()
            try:
                px = float(r["现价"])
                oi = float(r.get("持仓量", 0) or 0)
            except (TypeError, ValueError):
                continue
            if px > 0:
                live[prod].append({"code": code, "px": px, "oi": oi})
        # ⭐ 每个品种取持仓量最大的合约
        for prod, lst in live.items():
            lst.sort(key=lambda x: -x["oi"])
            if prod in spec:
                spec[prod]["contract"] = lst[0]["code"]
                spec[prod]["live_px"] = lst[0]["px"]
                spec[prod]["live_oi"] = lst[0]["oi"]
        CACHE.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  ✅ 落盘 %s（%d 个品种 · %d 个有真实合约）"
              % (CACHE.name, len(spec), sum(1 for v in spec.values() if "contract" in v)))

    print("⭐⭐⭐⭐⭐ 手数换算 + 保证金实算")
    print("═" * 104)
    print("  品种规格 **%d** 个（⚠ 有真实合约的 **%d** 个）"
          % (len(spec), sum(1 for v in spec.values() if "contract" in v)))
    files = sorted(glob.glob(str(ROOT / "logs" / "futures_cup_signal_*.json")))
    if not files:
        print("⛔ 无信号文件 ⇒ 先跑 `scripts/futures_cup_daily_signal.py`")
        return 2
    p = pathlib.Path(files[-1])
    sig = json.loads(p.read_text(encoding="utf-8"))
    print("  ⭐ 信号：`%s`（信号日 %s · 暴露 %.2f）"
          % (p.name, sig["signal_date"], sig["exposure_coef"]))
    print()
    print("  %-6s %-5s %-10s %6s %9s %10s %8s %11s %9s"
          % ("品种", "方向", "真实合约", "乘数", "现价", "名义(元)", "**手数**", "保证金率", "保证金(元)"))
    print("  " + "─" * 96)
    tot_notional = 0.0
    tot_margin = 0.0
    n_ok = n_bad = 0
    rows = []
    for lg in sig["legs"]:
        s = lg["symbol"]
        sp = spec.get(s.lower())
        if not sp or "contract" not in sp:
            print("  %-6s %-5s ⛔ **无合约规格** ⇒ ⚠ 该腿跳过" % (s, lg["side"]))
            n_bad += 1
            continue
        mult = sp["mult"]
        px = sp.get("live_px") or lg["px_hint"]
        notional = float(lg["notional"])
        lots = int(round(notional / (px * mult))) if px * mult > 0 else 0
        real_notional = lots * px * mult
        margin = real_notional * sp["margin_rate"]
        tot_notional += real_notional
        tot_margin += margin
        if lots >= 1:
            n_ok += 1
        else:
            n_bad += 1
        rows.append({"symbol": s, "side": lg["side"], "contract": sp["contract"],
                     "mult": mult, "px": px, "lots": lots,
                     "notional": real_notional, "margin": margin,
                     "margin_rate": sp["margin_rate"]})
        print("  %-6s %-5s %-10s %6.0f %9.1f %10.0f %8d %10.2f%% %9.0f%s"
              % (s, "多" if lg["side"] == "long" else "空", sp["contract"], mult, px,
                 real_notional, lots, sp["margin_rate"] * 100, margin,
                 "" if lots >= 1 else "  ⛔手数0"))
    print("  " + "─" * 96)
    print("  ⭐ **合计**：名义 **%.0f 元**（= %.2f%% NAV）· 保证金 **%.0f 元**（= **%.2f%% NAV**）"
          % (tot_notional, 100.0 * tot_notional / CAPITAL, tot_margin,
             100.0 * tot_margin / CAPITAL))
    print("  ⭐ 腿数：**%d 可下**（手数≥1）· %d 不可下（手数 0）" % (n_ok, n_bad))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     %s 保证金 %.2f%% NAV ≤ 上限 **15%%**"
          % ("✅" if tot_margin / CAPITAL <= MARGIN_CAP else "❌",
             100.0 * tot_margin / CAPITAL))
    print("     %s 全部腿手数 ≥1（%d/%d）"
          % ("✅" if n_bad == 0 else "⚠", n_ok, n_ok + n_bad))
    print()
    print("  ── ⭐ **可下单清单**（⚠ 手数已算好）──")
    print("  %-10s %-5s %6s" % ("合约", "方向", "手数"))
    print("  " + "─" * 26)
    for r in rows:
        if r["lots"] >= 1:
            print("  %-10s %-5s %6d" % (r["contract"], "多" if r["side"] == "long" else "空", r["lots"]))
    out = {"signal_file": p.name, "signal_date": sig["signal_date"],
           "total_notional": tot_notional, "total_margin": tot_margin,
           "margin_pct_nav": tot_margin / CAPITAL, "legs": rows}
    op = ROOT / "logs" / ("futures_cup_orders_%s.json" % sig["signal_date"])
    op.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 落盘 `%s`" % op.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **真实合约取【持仓量最大】的那个**（⚠ 非主力月切换规则）")
    print("     ② ⚠ 保证金率取 `futures_fees_info` 的**做多**值（⚠ 空头可能略高）")
    print("     ③ ⚠ 价格取 `futures_comm_info` 的**现价**（⚠ 非次日 09:00 价）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
