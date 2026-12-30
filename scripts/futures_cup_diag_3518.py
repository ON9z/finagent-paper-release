# -*- coding: utf-8 -*-
"""⚠⚠ 诊断：+3518% 年化是怎么来的 —— ⚠ 直接看最大的单日贡献。

## 症状
⭐ 命中率 **67%**（⚠ 合理）而年化 **+3518%**（⛔ **不可能**）⇒ 两者矛盾 ✓
## 我看的三个可能
1. ⚠ **换月跳空**：⚠ 主连的 `open` 与 `close` 可能来自**不同合约**
   ⇒ ⭐ **造出假的"日内"大波动** ✓
2. ⚠ **陈旧价/错价**：⚠ `|日内|>15%` 我已剔 ⇒ ⚠ 但 **5~10% 的假波动**仍在
3. ⚠ **复利放大**：⚠ 若日均 +1% ⇒ 年化 **1100%** ⇒ ⚠ 那**数学上就能到几千 %**
## 本器
⭐ **把单日贡献排序**（⚠ 按 |贡献|）⇒ 看**头部几笔占了多少** ✓
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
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
VOLWIN = 60


def main() -> int:
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl and cl > 0 and op and op > 0:
            P[sym.lower()].append((d, op, hi, lo, cl))

    def frets(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: frets(data[k]) for k in data}
    print("⚠⚠ 诊断：+3518% 是怎么来的")
    print("═" * 100)
    allc = []
    intra_stats = []
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in F:
            continue
        fs = F[fk]
        fd = sorted(fs)
        fz = {}
        for i in range(VOLWIN, len(fd)):
            seg = [fs[fd[j]] for j in range(i - VOLWIN, i)]
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
            if sd > 1e-9:
                fz[fd[i]] = fs[fd[i]] / sd
        for i in range(1, len(P[cns])):
            d, op, hi, lo, cl = P[cns][i]
            if d not in fz or d <= TRAIN_END:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            w = max(-3.0, min(3.0, fz[d]))
            # ⚠ 检查 open 是否在 [low, high] 内（⚠ 换月跳空的信号）
            bad_range = not (lo <= op <= hi) if (lo and hi) else False
            allc.append((abs(w * it), cns, d, w, it, bad_range))
            intra_stats.append(abs(it))
    allc.sort(reverse=True)
    intra_stats.sort()
    print("  ⭐ **日内 |收益| 分布**（%d 个样本）：" % len(intra_stats))
    for q, lab in ((0.5, "中位"), (0.9, "90%"), (0.99, "99%"), (1.0, "最大")):
        i = min(len(intra_stats) - 1, int(q * (len(intra_stats) - 1)))
        print("     %-6s **%.3f%%**" % (lab, intra_stats[i] * 100))
    print()
    print("  ⭐ **单日贡献最大的 15 笔**（⚠ |权重 × 日内收益|）：")
    print("     %-6s %-12s %8s %10s %12s %s"
          % ("品种", "日期", "权重z", "日内收益", "贡献", "open越界?"))
    tot = sum(x[0] for x in allc)
    top15 = sum(x[0] for x in allc[:15])
    for c in allc[:15]:
        print("     %-6s %-12s %+8.2f %9.2f%% %11.2f%% %s"
              % (c[1], c[2], c[3], c[4] * 100, c[3] * c[4] * 100,
                 "⛔ **是**" if c[5] else ""))
    print()
    print("     ⭐ 全部 |贡献| 合计 **%.2f**（⚠ 即平均单日 %.4f%%）"
          % (tot, tot / max(len(allc), 1) * 100))
    print("     ⭐ **头部 15 笔占 %.1f%%**" % (100.0 * top15 / tot if tot else 0.0))
    nbad = sum(1 for c in allc if c[5])
    print("     ⚠ **open 越界（不在 [low,high] 内）的样本 %d 个（%.2f%%）**"
          % (nbad, 100.0 * nbad / max(len(allc), 1)))
    print()
    print("  ── ⭐⭐⭐ 判读 ──")
    avg = tot / max(len(allc), 1)
    print("     ⭐ 平均单日贡献 **%.4f%%** ⇒ ⭐ **年化 ≈ %.0f%%**（⚠ 复利）"
          % (avg * 100, ((1 + avg) ** 250 - 1) * 100))
    print("     ⚠ 若头部 15 笔占比很高 ⇒ ⭐ **收益由极少数日主导 ⇒ 不可重复** ✓")
    print("     ⚠ 若 open 越界比例高 ⇒ ⛔ **换月跳空在造信号** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 只剔 `|日内|>15%%`（⚠ 5~10% 的假波动仍在）")
    print("     ② ⚠ `open` 越界只说明**该行可疑**（⚠ 非直接证据）")
    print("     ③ ⛔ 本器**只诊断**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
