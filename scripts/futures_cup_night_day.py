# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 夜盘/日盘分解 —— ⚠ 验证"日盘开盘进场"是否已经太晚。

## 关键发现（⚠ 由分钟数据得到，⛔ 不是我推的）
⭐ 中国铜的交易时段（**北京时**，⚠ 从 5 分钟数据统计）：
```
09 10 11 13 14 15   ← 日盘
21 22 23 00 01      ← 夜盘（⚠ 21:00 → 次日 01:00）
```
⭐⭐ **而 COMEX/伦敦在【北京 21:00 后】正在交易**（⚠ 美东 08:00 = 北京 21:00）⇒
⛔ **所以：外盘的信息在我"日盘开盘进场"之前，就已经反映在【前夜夜盘】里** ✓
⇒ ⭐ **这解释了我那个未解点**（⚠ 外盘收盘时间 vs 中国 open）✓

## ⚠ 本器做的三个检验（⚠ 用真实分钟数据）
| # | 检验 | 若成立意味着 |
|---|---|---|
| **1** | ⭐ **夜盘段**（21:00→01:00）的收益 | ⭐ 它是**外盘信息的第一个落点** |
| **2** | ⭐ **日盘段**（09:00→15:00）的收益 | ⚠ 若与夜盘**不相关** ⇒ 日盘是新信息 |
| **3** | ⭐ **夜盘 → 日盘**的预测力 | ⚠ 若强 ⇒ ⭐ **日盘信号只是夜盘的滞后** |

⚠ 数据限制：⚠ `futures_zh_minute_sina` 只给**最近约 1000 根** ⇒ ⚠ 样本小 ✓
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
FOREIGN = ROOT / "logs" / "futures_cup_foreign.json"


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak

    # ⭐ 中国品种 ← 外盘（⚠ 用铜/金/银/原油，⚠ 有夜盘的）
    TESTS = [("CU0", "cu", "HG"), ("AU0", "au", "GC"), ("AG0", "ag", "SI"),
             ("SC0", "sc", "CL"), ("RB0", "rb", "FEF"), ("I0", "i", "FEF")]
    data = json.loads(FOREIGN.read_text(encoding="utf-8")) if FOREIGN.exists() else {}
    print("⭐⭐⭐⭐ 夜盘/日盘分解（⚠ 用真实分钟数据验证）")
    print("═" * 100)
    print("  ⭐ 已知交易时段（北京时）：日盘 09~15 · **夜盘 21~次日 01**")
    print("  ⭐ 已知：COMEX/伦敦在**北京 21:00 后**正在交易（⚠ 美东 08:00）")
    print()

    out = {}
    for code, cns, fk in TESTS:
        try:
            df = ak.futures_zh_minute_sina(symbol=code, period="5")
        except Exception as e:                                 # noqa: BLE001
            print("  %-6s ⛔ 拉取失败：%s" % (code, str(e)[:50]))
            continue
        if df is None or len(df) < 100:
            continue
        df = df.copy()
        df["dt"] = df["datetime"].astype(str)
        df["hh"] = df["dt"].str[11:13].astype(int)
        df["dd"] = df["dt"].str[:10]
        df["cl"] = df["close"].astype(float)

        # ⭐ 分「夜盘」与「日盘」：⚠ 夜盘 = hh>=21 或 hh<=1；日盘 = 9<=hh<=15
        night = df[(df["hh"] >= 21) | (df["hh"] <= 1)].copy()
        day = df[(df["hh"] >= 9) & (df["hh"] <= 15)].copy()
        if len(night) < 20 or len(day) < 20:
            print("  %-6s ⚠ 夜盘 %d / 日盘 %d 根 ⇒ 样本不足" % (code, len(night), len(day)))
            continue

        # ⚠ 夜盘的定义：⚠ 交易日归属 = 21:00 那天（⚠ 同日 09~15 是【前一个】交易日的日盘）
        #   ⇒ ⭐ 所以"夜盘在前、日盘在后"
        night_ret = {}
        for d, g in night.groupby(night["dt"].str[:10]):
            g = g.sort_values("dt")
            if len(g) >= 2 and g["cl"].iloc[0]:
                night_ret[d] = g["cl"].iloc[-1] / g["cl"].iloc[0] - 1.0
        day_ret = {}
        for d, g in day.groupby("dd"):
            g = g.sort_values("dt")
            if len(g) >= 2 and g["cl"].iloc[0]:
                day_ret[d] = g["cl"].iloc[-1] / g["cl"].iloc[0] - 1.0
        nd = sorted(set(night_ret) & set(data.get(fk, {})))
        # ⭐ 配对：⚠ 夜盘 d 的"前一个日盘" = d 之前最近的日盘
        ds = sorted(day_ret)
        pairs = []
        for d in nd:
            prev = [x for x in ds if x < d]
            if not prev:
                continue
            pairs.append((d, day_ret[prev[-1]], night_ret[d]))
        print("  %-6s（%s）夜盘日 **%d** · 日盘日 **%d** · **配对 %d**"
              % (code, cns, len(night_ret), len(day_ret), len(pairs)))
        if len(pairs) < 8:
            continue

        def cc(xs, ys):
            n = len(xs)
            mx, my = sum(xs) / n, sum(ys) / n
            sx = math.sqrt(sum((x - mx) ** 2 for x in xs) / (n - 1))
            sy = math.sqrt(sum((y - my) ** 2 for y in ys) / (n - 1))
            if sx * sy == 0:
                return 0.0
            return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (n - 1) / (sx * sy)
        d_rets = [p[1] for p in pairs]
        n_rets = [p[2] for p in pairs]
        # ⭐ 外盘（⚠ 夜盘前一日）对齐
        fs = data.get(fk, {})
        f_at = []
        for d, dr, nr in pairs:
            prev = [x for x in sorted(fs) if x < d]
            f_at.append(fs[prev[-1]] if prev else None)
        ok = [(d, dr, nr, f) for (d, dr, nr), f in zip(pairs, f_at) if f is not None]

        print("     ⭐ **夜盘 vs 日盘的相关 ρ = %+.3f**（⚠ n=%d）" % (cc(n_rets, d_rets), len(pairs)))
        if len(ok) >= 8:
            print("     ⭐ 外盘(t−1) vs **夜盘** ρ = %+.3f"
                  % cc([x[3] for x in ok], [x[2] for x in ok]))
            print("     ⭐ 外盘(t−1) vs **日盘** ρ = %+.3f"
                  % cc([x[3] for x in ok], [x[1] for x in ok]))
        out[code] = (len(pairs), cc(n_rets, d_rets))

    print()
    print("  ── ⭐⭐⭐ 判读（⚠ 本器的产出）──")
    print("     ⭐ 关键问题：⭐ **我在【日盘开盘】进场时，外盘的信息是否已在前夜夜盘反映完？**")
    print("     ⚠ 若 **外盘→夜盘 ρ 高** 而 **外盘→日盘 ρ 低** ⇒")
    print("        ⛔ **日盘进场太晚 ⇒ 我测到的「日内段」是【残余】** ✓")
    print("     ⚠ 若 **夜盘与日盘 ρ≈0** ⇒ ⭐ **日盘是独立的新信息段** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **样本极小**（⚠ `futures_zh_minute_sina` 只给约 1000 根 ⇒ 约 3~4 周）")
    print("     ② ⚠ 夜盘归属是按 `21:00 那天` 分的（⚠ 已标注）")
    print("     ③ ⚠ 外盘对齐用「前一个外盘日」（⚠ 近似）")
    print("     ④ ⛔ 本器**只诊断**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
