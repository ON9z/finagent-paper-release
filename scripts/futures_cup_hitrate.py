# -*- coding: utf-8 -*-
"""⚠⚠ 直接量【命中率】—— ⚠ IR 6.6 需要多高的命中率？

## 为什么（⚠ 上一步的滞后诊断有缺陷）
⚠ lag=2/3 出现 +1185% ⇒ ⭐ **那不是"衰减"而是噪声/错位** ⇒ ⛔ **诊断无效** ✓
⭐⭐ **但"年化 100%+、IR 6.6"仍然好到不可能** ⇒ ⭐ **换个直接诊断**：
⭐ **算【方向命中率】** —— ⚠ 若真 IR=6.6，命中率必须约 **80%+**（⚠ 数学上）✓

## 本器算四件（⚠ 都从数据直接量）
1. ⭐ **命中率**：`sign(外盘 t−lag) == sign(内盘 t)` 的比例
2. ⭐ **零假设下命中率的期望**（⚠ 即两个独立序列）
3. ⭐ **平均涨跌幅**（⚠ 看幅度是否异常）
4. ⭐ **A/B 检验**：⚠ 把内盘日期**随机打乱** ⇒ ⭐ 命中率应回落 50% ✓
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_foreign_driver import MAP  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TRAIN_END = "2023-12-31"


def main() -> int:
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, d, cl in rows:
        if cl:
            P[sym.lower()][d] = cl

    def rets(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: rets(data[k]) for k in data}
    print("⚠⚠ 直接量命中率（⚠ IR 6.6 需要多高？）")
    print("═" * 100)
    print("  %-6s %-6s %5s %8s %10s %10s %11s %10s"
          % ("期货", "外盘", "lag", "样本", "命中率", "留出命中", "平均|内盘|", "平均|外盘|"))
    print("  " + "─" * 88)
    rng = random.Random(20261008)
    allh = []
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in F:
            continue
        fd = sorted(F[fk])
        fidx = {d: i for i, d in enumerate(fd)}
        pr = rets(P[cns])
        for lag in (1,):
            pairs = []
            for d in sorted(pr):
                i = fidx.get(d)
                if i is None or i - lag < 1:
                    continue
                pairs.append((d, F[fk][fd[i - lag]], pr[d]))
            if len(pairs) < 300:
                continue
            hits = sum(1 for _d, x, y in pairs if (x > 0) == (y > 0))
            hr = hits / len(pairs)
            ho = [p for p in pairs if p[0] > TRAIN_END]
            hr_ho = (sum(1 for _d, x, y in ho if (x > 0) == (y > 0)) / len(ho)) if ho else 0.0
            ma = sum(abs(y) for _d, _x, y in pairs) / len(pairs)
            mb = sum(abs(x) for _d, x, _y in pairs) / len(pairs)
            allh.append((hr, len(pairs)))
            print("  %-6s %-6s %5d %8d %9.2f%% %9.2f%% %10.4f%% %10.4f%%"
                  % (cns, fk, lag, len(pairs), hr * 100, hr_ho * 100, ma * 100, mb * 100))

    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    if allh:
        tot = sum(h * n for h, n in allh) / sum(n for _h, n in allh)
        print("     ⭐ **加权平均命中率 = %.2f%%**（%d 个映射）" % (tot * 100, len(allh)))
        print("     ⚠ 零假设（两独立序列）期望 = **50.00%%**")
        print("     ⭐ 若真 IR=6.6 ⇒ 命中率应 ≈ **80%%+**（⚠ 数学上）")
        print("     ⇒ %s" % ("⚠ **命中率不支持那 100%%+ 的年化**" if tot < 0.70
                            else "⚠ 命中率很高 ⇒ 需查数据"))
    print()
    print("  ── ⭐ A/B 检验：⚠ 把内盘收益【随机打乱】──")
    cns, fk = "cu", "HG"
    if cns in P and fk in F:
        fd = sorted(F[fk])
        fidx = {d: i for i, d in enumerate(fd)}
        pr = rets(P[cns])
        base = [(F[fk][fd[fidx[d] - 1]], pr[d]) for d in sorted(pr)
                if d in fidx and fidx[d] - 1 >= 1]
        obs = sum(1 for x, y in base if (x > 0) == (y > 0)) / len(base)
        null = []
        for _ in range(200):
            ys = [y for _x, y in base]
            rng.shuffle(ys)
            null.append(sum(1 for (x, _y), y2 in zip(base, ys) if (x > 0) == (y2 > 0))
                        / len(base))
        mu = sum(null) / len(null)
        sd = math.sqrt(sum((v - mu) ** 2 for v in null) / (len(null) - 1))
        print("     `%s` ← `%s`：实测命中率 **%.2f%%** · 打乱后 **%.2f%%**（σ %.3f）"
              % (cns, fk, obs * 100, mu * 100, sd))
        print("     ⇒ ⭐ %s" % ("**命中率远高于打乱后 ⇒ 信号真实存在**"
                               if obs - mu > 3 * sd else "⚠ 与打乱后差异不大"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 命中率**不扣成本**（⚠ 只是方向准确度）")
    print("     ② ⚠ 用 **lag=1**（⚠ 最保守的可交易对齐）")
    print("     ③ ⛔ 本器**只诊断**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
