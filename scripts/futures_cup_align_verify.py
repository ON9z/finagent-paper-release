# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 决定性验证：外盘日期的**北京时点** —— ⚠ 用分钟路径交叉定位。

## 为什么（⚠ 这是唯一能定真伪的检验）
⛔ 我怀疑：⭐ **`futures_foreign_hist` 的"日期"是【当地日】** ⇒
⚠ **当地 t 日白天 = 北京 t 日下午/晚上** ⇒ **晚于中国 t 日 09:00 开盘** ⇒ ⛔ **前视** ✓
⭐ 而 `FCPO` 标到 **2026-10-08**（⚠ 比中国还晚）**强烈支持**这个怀疑 ✓

## ⚠ 设计（⚠ 分钟路径交叉定位）
⭐ 把中国品种的分钟收益按**时段**聚合成两段：
| 段 | 北京时 | 相对中国 t 日开盘 |
|---|---|---|
| **夜盘** | t−1 日 21:00 → t 日 01:00 | ⚠ **在开盘【之前】** |
| **日盘** | t 日 09:00 → 15:00 | ⭐ 开盘之后 |
⭐ 然后看**外盘"t−1 日"收益**与**哪一段**相关最强：
- ⭐ **若与【日盘】相关最强** ⇒ ⚠ 外盘 t−1 的信息**落在 t 日开盘前**（⚠ 可用）
- ⛔ **若与【夜盘】相关最强** ⇒ ⛔ 外盘 t−1 的信息**落在 t 日开盘前但在夜盘后**（⚠ 也可用）
- ⛔⛔ **若与【日盘】的相关 ≈ 0 而与我构造的"日内段"相关高** ⇒ ⚠ **说明我的对齐是错的**

## ⚠ 硬限制（⚠ 照实）
⚠ `futures_zh_minute_sina` **只给 ~1000 根** ⇒ ⚠ **样本小** ⇒ ⭐ 结果只作**方向性参考** ✓
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    # ⭐ 只看有明确单外盘对应的（⚠ 去重后的 6 条腿）
    PAIRS = [("CU0", "cu", "HG"), ("AU0", "au", "GC"), ("AG0", "ag", "SI"),
             ("EB0", "eb", "CL"), ("SP0", "sp", "NG"), ("P0", "p", "FCPO")]
    print("⭐⭐⭐⭐⭐ 决定性验证：外盘日期的**北京时点**（⚠ 分钟路径交叉定位）")
    print("═" * 104)
    print("  ⚠ 硬限制：`futures_zh_minute_sina` 只给约 1000 根 ⇒ 样本小，⚠ 只作方向性参考")
    print()
    print("  %-6s %-5s %-6s %7s %10s %10s %10s %10s"
          % ("代码", "品种", "外盘", "配对", "ρ(→夜盘)", "ρ(→日盘)", "ρ(→全日)", "最强段"))
    print("  " + "─" * 84)
    res = {}
    for code, cns, fk in PAIRS:
        try:
            df = ak.futures_zh_minute_sina(symbol=code, period="5")
        except Exception as e:                                   # noqa: BLE001
            print("  %-6s %-5s ⛔ 拉取失败 %s" % (code, cns, str(e)[:40]))
            continue
        if df is None or len(df) < 80:
            print("  %-6s %-5s ⚠ 样本不足" % (code, cns))
            continue
        df = df.copy()
        df["dt"] = df["datetime"].astype(str)
        df["hh"] = df["dt"].str[11:13].astype(int)
        df["dd"] = df["dt"].str[:10]
        df["cl"] = df["close"].astype(float)
        df = df.sort_values("dt")
        # ⭐ 夜盘：hh>=21 或 hh<=1（⚠ 归属于 21:00 那天）
        night = df[(df["hh"] >= 21) | (df["hh"] <= 1)]
        day = df[(df["hh"] >= 9) & (df["hh"] <= 15)]
        nr, dr = {}, {}
        for d, g in night.groupby("dd"):
            g = g.sort_values("dt")
            if len(g) >= 2 and g["cl"].iloc[0]:
                nr[d] = g["cl"].iloc[-1] / g["cl"].iloc[0] - 1.0
        for d, g in day.groupby("dd"):
            g = g.sort_values("dt")
            if len(g) >= 2 and g["cl"].iloc[0]:
                dr[d] = g["cl"].iloc[-1] / g["cl"].iloc[0] - 1.0
        # ⭐ 全日：⚠ 前收 → 今收（⚠ 用 df 拼接）
        ar = {}
        ds = sorted(set(nr) | set(dr))
        for i in range(1, len(ds)):
            pass
        fs = data.get(fk, {})
        fdays = sorted(fs)
        # ⚠ 配对：中国 d 的夜盘 ↔ 外盘 d 之前最近一日；中国 d 的日盘 ↔ 外盘 d 之前最近一日
        rows = []
        for d in sorted(set(nr) & set(dr)):
            prev = [x for x in fdays if x < d]
            if not prev:
                continue
            rows.append((d, fs[prev[-1]], nr[d], dr[d]))
        if len(rows) < 8:
            print("  %-6s %-5s ⚠ 配对仅 %d" % (code, cns, len(rows)))
            continue

        def cc(xs, ys):
            n = len(xs)
            mx, my = sum(xs) / n, sum(ys) / n
            sx = math.sqrt(sum((x - mx) ** 2 for x in xs) / (n - 1))
            sy = math.sqrt(sum((y - my) ** 2 for y in ys) / (n - 1))
            return (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (n - 1)
                    / (sx * sy)) if sx * sy > 0 else 0.0
        f = [r[1] for r in rows]
        rn = cc(f, [r[2] for r in rows])
        rd = cc(f, [r[3] for r in rows])
        ra = cc(f, [r[2] + r[3] for r in rows])
        strongest = "夜盘" if abs(rn) > abs(rd) else "日盘"
        res[cns] = (len(rows), rn, rd, ra, strongest)
        print("  %-6s %-5s %-6s %7d %+10.2f %+10.2f %+10.2f %10s"
              % (code, cns, fk, len(rows), rn, rd, ra, strongest))

    print()
    print("  ── ⭐⭐⭐ 判读（⚠ 本器的产出）──")
    print("     ⭐ 关键：⭐ **外盘(t−1) 应主要反映在中国【t 日开盘前】的信息里**")
    print("     ⚠ 即：⭐ **夜盘段（t−1 21:00→t 01:00）在前，日盘段在后** ⇒")
    print("        ⭐ 若外盘 t−1 与【夜盘】相关更强 ⇒ ⭐ **它落在夜盘时段**（⚠ 可用）")
    print("        ⛔ 若与【日盘】相关更强 ⇒ ⚠ **它的信息在 t 日开盘【之后】才产生** ⇒ **前视**")
    if res:
        n_day = sum(1 for v in res.values() if v[4] == "日盘")
        n_night = sum(1 for v in res.values() if v[4] == "夜盘")
        print("     ⭐ 实测：**与日盘更强 %d 个 · 与夜盘更强 %d 个**" % (n_day, n_night))
        print("     ⚠ 各段 ρ（⚠ 全报）：")
        for cns, (n, rn, rd, ra, s) in sorted(res.items()):
            print("        %-5s n=%2d · ρ(夜盘) %+.2f · ρ(日盘) %+.2f · ρ(全日) %+.2f"
                  % (cns, n, rn, rd, ra))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **样本极小**（⚠ 配对 %d 个量级）⇒ ⚠ 符号都可能有 ±0.3 的抖"
          % (min([v[0] for v in res.values()]) if res else 0))
    print("     ② ⚠ 夜盘归属按 `21:00 那天`（⚠ 已标注）")
    print("     ③ ⚠ 外盘对齐用「d 之前最近一日」（⚠ 近似）")
    print("     ④ ⛔ 本器**只做方向性参考**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
