# -*- coding: utf-8 -*-
"""⭐⭐⭐ 真实手续费 → 单边 bps ⇒ 与各族的【成本平衡点】直接对照（⚠ 只读）。

## 为什么这是决定性的（⚠ 本轮最该补的缺口）
我先前测出的**成本平衡点**（⚠ 都是"拍的/扫的"之外的实测）：
| 族 | 单边平衡点 |
|---|---|
| **carry 多空** | **2.03 bps** |
| **F2 短期反转** | **5.43 bps** |
⚠ **若真实单边费率 > 平衡点 ⇒ 那个族直接作废** ✓
⇒ ⭐ 本器把「**真实费率**」量出来 ⇒ ⛔ 不再靠拍 ✓

## 数据源（⚠ 一手实测）
`ak.futures_fees_info()` ⇒ **870 个合约 × 38 列**，含
`开仓费率` · `平仓费率` · `平今费率` · `1手开仓费用` · `1手市值` · 保证金率 ·
⭐ 甚至 `1Tick平仓净利`（⚠ 官方给好的"一跳够不够付手续费"）✓

## 口径（⚠ 写死）
- **单边 bps** = `1手开仓费用 ÷ 1手市值 × 10000`
  ⚠ 用**金额比**而不是"费率"列 —— ⭐ 因为费率列的**单位不明**（⚠ 实测
  `开仓费率=0.000001` 而 `1手开仓费用=5.01`、`1手市值=78000` ⇒ ⚠ 两者不自洽，
  ⭐ 故**以金额为准**，⛔ 不猜费率列的量纲）✓
- ⭐ **赛制加价**：**× 1.5**（规则逐字「交易所标准 1.5 倍」）✓
- ⚠ **平今**（当日开平）另算 ⇒ ⭐ 单独报（⚠ 它常更贵）✓
"""
from __future__ import annotations

import collections
import pathlib
import statistics
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_fees.csv")
# ⚠ 各族的单边平衡点（⚠ 来自我先前的实测，⛔ 不是我拍的）
BREAKEVEN = {"carry 多空": 2.03, "F2 短期反转": 5.43}


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    df = ak.futures_fees_info()
    print("⭐ 真实手续费 → 单边 bps（⚠ 只读）")
    print("═" * 78)
    print("  源：ak.futures_fees_info() ⇒ %d 行 × %d 列" % df.shape)
    need = ["品种代码", "合约代码", "1手开仓费用", "1手市值", "1手平今费用", "交易所"]
    miss = [c for c in need if c not in df.columns]
    if miss:
        print("⛔ 缺列 %s" % miss)
        return 2

    rows = []
    for _, r in df.iterrows():
        try:
            fee = float(r["1手开仓费用"])
            mv = float(r["1手市值"])
            feej = float(r["1手平今费用"]) if r["1手平今费用"] == r["1手平今费用"] else None
        except (TypeError, ValueError):
            continue
        if mv <= 0:
            continue
        rows.append({"prod": str(r["品种代码"]), "contract": str(r["合约代码"]),
                     "ex": str(r["交易所"]), "fee": fee, "mv": mv, "feej": feej,
                     "bps": fee / mv * 10000.0,
                     "bps_x15": fee / mv * 10000.0 * 1.5,
                     "bps_j": (feej / mv * 10000.0) if feej is not None else None})
    print("  可用合约 %d 个 · 品种 %d 个" % (len(rows), len(set(r["prod"] for r in rows))))
    print()
    bps = sorted(r["bps"] for r in rows)
    b15 = sorted(r["bps_x15"] for r in rows)
    print("  ⭐ **单边费率（占成交额，bps）** 分布：")
    for q, lab in ((0, "最小"), (0.25, "25%"), (0.5, "**中位**"), (0.75, "75%"),
                   (0.9, "90%"), (0.99, "99%"), (1.0, "最大")):
        i = min(len(bps) - 1, int(q * (len(bps) - 1)))
        print("     %-8s 交易所口径 **%.2f bps** ｜ ×1.5（赛制） **%.2f bps**"
              % (lab, bps[i], b15[i]))
    print()
    print("  ⭐⭐ 与各族的【成本平衡点】对照（⚠ 平衡点来自我先前实测）：")
    print("     %-16s %10s %12s %12s %s" % ("族", "平衡点", "中位×1.5", "90分位×1.5", "判定"))
    print("     " + "─" * 62)
    med15 = b15[len(b15) // 2]
    p90 = b15[int(0.9 * (len(b15) - 1))]
    for fam, be in BREAKEVEN.items():
        verdict = ("✅ 平衡点高于中位费率 ⇒ 理论可行" if be > med15
                   else "⛔ **中位费率已超平衡点 ⇒ 作废**")
        print("     %-16s %9.2f %11.2f %12.2f  %s" % (fam, be, med15, p90, verdict))
    print()
    # 逐品种：按 90 分位费率排（⚠ 哪些品种便宜）
    by_prod: dict[str, list] = collections.defaultdict(list)
    for r in rows:
        by_prod[r["prod"]].append(r["bps_x15"])
    pm = sorted(((statistics.median(v), k) for k, v in by_prod.items()))
    print("  ⭐ **最便宜的 12 个品种**（⚠ 中位 ×1.5 bps）：")
    for v, k in pm[:12]:
        print("     %-8s %.2f bps" % (k, v))
    print()
    print("  ⭐ **最贵的 8 个品种**（⚠ 中位 ×1.5 bps）：")
    for v, k in pm[-8:]:
        print("     %-8s %.2f bps" % (k, v))
    print()
    # 平今
    fj = sorted(r["bps_j"] * 1.5 for r in rows if r["bps_j"] is not None)
    if fj:
        print("  ⚠ **平今**（当日开平）×1.5 中位 = **%.2f bps**（⚠ 与平昨可能不同）" % fj[len(fj) // 2])
    print()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("contract,prod,ex,fee_per_lot,market_value,bps,bps_x15,bps_jin_x15\n" +
                   "\n".join("%s,%s,%s,%.4f,%.2f,%.4f,%.4f,%s" % (
                       r["contract"], r["prod"], r["ex"], r["fee"], r["mv"], r["bps"],
                       r["bps_x15"], "" if r["bps_j"] is None else "%.4f" % (r["bps_j"] * 1.5))
                       for r in rows), encoding="utf-8")
    print("  产物 = %s" % OUT.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ **费率列的单位不明**（⚠ 实测它与金额不自洽）⇒ ⭐ 本器**只用金额比** ✓")
    print("     ② ⚠ 赛制加价 ×1.5 已含在 `bps_x15` 里；⚠ 交易所口径是 `bps`")
    print("     ③ ⛔ **不含冲击成本**（⚠ 那个我已另测：单笔 5 万 ⇒ 0.0003~0.0447%）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
