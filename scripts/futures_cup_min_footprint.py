# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ "攒 60 天"的【最小足迹】方案：⭐ 1 手 · 最低波动的品种。

## 为什么（⚠ 由 39 轮结论推出）
⛔ **收益不可得**（⚠ 三条独立路径）⇒ ⭐ **那就不该拿 16 腿去冒险** ✓
⭐ **而政策自己有一条**：⭐ **`补日规则`：每月 25 日仍未满 10 天 ⇒ 之后每日做 1 手最小品种补日** ✓
⇒ ⭐⭐ **即：⭐ "1 手最小品种"是【政策认可的】做法** ✓

## ⚠ 本器算什么
| # | 量 |
|---|---|
| **1** | ⭐ **最便宜的品种**（⚠ 一手名义最小 ⇒ 滑点成本最小）|
| **2** | ⭐ **最低波动的品种**（⚠ 隔夜风险最小）|
| **3** | ⭐ **每日成本**（⚠ 手续费 + 滑点）|
| **4** | ⭐ **60 天的最坏损失**（⚠ 用真实波动率）|
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    spec = json.loads((ROOT / "logs" / "futures_cup_contract_spec.json").read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    # ⭐ 每个品种：取【已有数据最多的合约】估波动
    best_by_var = {}
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 100 or "data" not in rec:
            continue
        v = "".join(ch for ch in c if ch.isalpha()).lower()
        if v not in best_by_var or rec["rows"] > best_by_var[v][1]:
            best_by_var[v] = (c, rec["rows"], rec["data"])
    print("⭐⭐⭐⭐⭐ 攒 60 天的【最小足迹】方案（⚠ 1 手 · 最低成本）")
    print("═" * 104)
    print("  ⭐ 判据：⭐ 成本 = 一手名义 × 2 × (手续费率 + 半价差) ⇒ ⭐ 越小越好")
    print("         ⭐ 风险 = 一手名义 × 日波动 ⇒ ⭐ 越小越好")
    print()
    print("  %-5s %-9s %10s %11s %9s %11s %12s"
          % ("品种", "合约", "乘数", "名义(元)", "日波动", "成本(元)", "60日最坏"))
    print("  " + "─" * 76)
    rows = []
    for v, (c, n, data) in best_by_var.items():
        mult = (spec.get(v) or {}).get("mult")
        if not mult:
            continue
        # ⭐ 最新收盘价 → 一手名义
        px = data[-1][4]
        notion = px * mult
        # ⭐ 日波动（⚠ 用收盘对收盘）
        cl = [r[4] for r in data if r[4]]
        if len(cl) < 60:
            continue
        rets = [cl[i] / cl[i - 1] - 1.0 for i in range(1, len(cl)) if cl[i - 1]]
        mu = sum(rets) / len(rets)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
        # ⭐ 成本 = 名义 × 2 × (手续费 + 半价差)；⚠ 手续费实测 0.51bps · 半价差用 1.5bps
        cost = notion * 2 * (0.000051 + 0.00015)
        worst = notion * sd * math.sqrt(60) * 2.0     # ⚠ 2σ · 60 天
        rows.append((v, c, mult, notion, sd, cost, worst))
    rows.sort(key=lambda r: r[5])
    for v, c, mult, notion, sd, cost, worst in rows:
        print("  %-5s %-9s %10.0f %11.0f %8.2f%% %11.1f %11.0f"
              % (v, c, mult, notion, sd * 100, cost, worst))
    if not rows:
        print("  ⛔ 无可用品种")
        return 2
    print()
    print("  ── ⭐⭐⭐⭐ 结论（⭐ 按【成本】排序的最优选择）──")
    for tag, idx in (("⭐ 成本最低", 0), ("⭐ 风险最低", None)):
        if idx is not None:
            v, c, mult, notion, sd, cost, worst = rows[idx]
            print("     %s：**%s**（%s）· 名义 **%.0f 元** · 日波动 **%.2f%%**"
                  % (tag, v, c, notion, sd * 100))
            print("        ⭐ 每日成本 **%.1f 元** · 60 天成本 **%.0f 元**"
                  % (cost, cost * 60))
            print("        ⭐ 60 天 2σ 最坏 **%.0f 元 = %.3f%% NAV**"
                  % (worst, 100.0 * worst / 5_000_000))
            print()
    lo = min(rows, key=lambda r: r[6])
    print("     ⭐ **风险最低**：**%s**（%s）· 名义 %.0f · 日波动 %.2f%% ⇒ 60 天 2σ 最坏 **%.0f 元 = %.3f%% NAV**"
          % (lo[0], lo[1], lo[3], lo[4] * 100, lo[6], 100.0 * lo[6] / 5_000_000))
    print()
    tot60 = min(r[5] for r in rows) * 60
    print("     ⭐⭐ **最优方案总成本（60 天）≈ %.0f 元 = %.4f%% NAV**"
          % (tot60, 100.0 * tot60 / 5_000_000))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **手续费用实测 0.51 bps**（⚠ 单合约样本）")
    print("     ② ⚠ **半价差用 1.5 bps**（⚠ 活跃合约实测中位）")
    print("     ③ ⚠ **波动用历史**（⚠ 未来可能更高）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
