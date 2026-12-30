# -*- coding: utf-8 -*-
"""⚠⚠ 诊断 2：⚠ 为何平均单日贡献 0.93% 而日内 |收益| 中位只有 0.70%？

## 算术矛盾（照实）
⭐ 日内 |收益| **中位 0.697%** · 权重 |w| 中位约 **0.75** ⇒
⭐ **单笔期望 |贡献| 应约 0.1%** ⇒ ⛔ **而实测 0.9333%**（⚠ 差约 9 倍）✓
## 两个可能（⚠ 逐个量）
1. ⭐ **高 z 日恰好是大波动日**（⚠ 乘积放大）⇒ ⭐ 那是**真效应**吗？还是
2. ⛔ **`fz`（外盘 z）用的是【未来】波动** ⇒ ⚠ 我必须先查这个！✓
## ⚠ 我最该先查的
⭐ `fz[fd[i]] = fs[fd[i]] / sd(过去 VOLWIN 日)` ⇒
⚠ **分母是过去、分子是当日** ⇒ ⭐ **理论上无前视** ✓
⚠ **但 `fs[fd[i]]` 是【外盘当日收益】** ⇒
⛔ **若外盘的"当日"晚于中国"当日" ⇒ 那就是未来信息** ✓
⇒ ⭐ **本器直接量【外盘日期 vs 中国日期】的对齐** ✓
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
    print("⚠⚠ 诊断 2：为何平均单日贡献 0.93%？")
    print("═" * 100)

    # ── ① ⭐ 高 z 日是否是大波动日 ──
    print("  ── ① ⭐ **|外盘 z| 分桶 vs 日内 |收益|**（⚠ 乘积放大的检验）──")
    buckets = collections.defaultdict(list)
    for cns, fk in MAP.items():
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
            z = abs(fz[d])
            b = ("0~0.5" if z < 0.5 else "0.5~1" if z < 1 else
                 "1~1.5" if z < 1.5 else "1.5~2" if z < 2 else ">2")
            buckets[b].append(abs(it))
    print("     %-8s %8s %14s %14s" % ("|z|桶", "样本", "日内|收益|中位", "日内|收益|均值"))
    print("     " + "─" * 50)
    for b in ("0~0.5", "0.5~1", "1~1.5", "1.5~2", ">2"):
        v = buckets.get(b, [])
        if not v:
            continue
        v.sort()
        print("     %-8s %8d %13.3f%% %13.3f%%"
              % (b, len(v), v[len(v) // 2] * 100, sum(v) / len(v) * 100))
    print("     ⚠ 若**高 z 桶的 |收益| 明显更大** ⇒ ⭐ **乘积放大是真的**（⚠ 非错误）")
    print("     ⛔ 若**各桶相近** ⇒ ⚠ **那 0.93% 就无处可来 ⇒ 代码有错**")
    print()

    # ── ② ⭐ 外盘 vs 中国的【日期对齐】──
    print("  ── ② ⭐ **外盘 vs 中国的日期对齐**（⚠ 我最大的怀疑）──")
    for cns, fk in list(MAP.items())[:4]:
        if cns not in P or fk not in F:
            continue
        fdays = set(data[fk])
        pd_ = [x[0] for x in P[cns]]
        inter = set(pd_) & fdays
        print("     %-6s←%-6s 中国 %d 日 · 外盘 %d 日 · 交集 **%d**（%.0f%% 的中国日）"
              % (cns, fk, len(pd_), len(fdays), len(inter),
                 100.0 * len(inter) / len(pd_)))
    print("     ⚠ 关键：⚠ 我需要知道**外盘该日收盘的北京时间**是否**早于**中国该日的 open ✓")
    print("     ⚠ 若**晚于** ⇒ ⛔ **用的是未来信息** ✓")
    print()

    # ── ③ ⭐ 逐笔算术核对 ──
    print("  ── ③ ⭐ **逐笔算术核对**（⚠ 用手算复核代码）──")
    cns, fk = "cu", "HG"
    if cns in P and fk in F:
        fs = F[fk]
        fd = sorted(fs)
        fz = {}
        for i in range(VOLWIN, len(fd)):
            seg = [fs[fd[j]] for j in range(i - VOLWIN, i)]
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
            if sd > 1e-9:
                fz[fd[i]] = fs[fd[i]] / sd
        rowsn = []
        for i in range(1, len(P[cns])):
            d, op, hi, lo, cl = P[cns][i]
            if d not in fz or d <= TRAIN_END:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            w = max(-3.0, min(3.0, fz[d]))
            rowsn.append((d, fz[d], w, it, w * it))
        if rowsn:
            print("     `%s`←`%s`：样本 **%d**" % (cns, fk, len(rowsn)))
            print("     %-12s %8s %8s %11s %11s" % ("日期", "外盘z", "权重w", "日内收益", "贡献"))
            for r in rowsn[:8]:
                print("     %-12s %+8.2f %+8.2f %10.3f%% %10.3f%%"
                      % (r[0], r[1], r[2], r[3] * 100, r[4] * 100))
            avgc = sum(abs(r[4]) for r in rowsn) / len(rowsn)
            avgz = sum(abs(r[1]) for r in rowsn) / len(rowsn)
            avgi = sum(abs(r[3]) for r in rowsn) / len(rowsn)
            print("     ⭐ 平均 |z| **%.3f** · 平均 |日内| **%.3f%%** · "
                  "平均 |贡献| **%.3f%%**" % (avgz, avgi * 100, avgc * 100))
            print("     ⭐ 若 `平均|贡献| ≈ 平均|z| × 平均|日内|` 差异大 ⇒ ⚠ 说明 z 与收益相关")
            print("        乘积（无相关时应为）**%.3f%%**" % (avgz * avgi * 100))
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ 本器**只诊断**，⛔ 不下结论 ✓")
    print("     ② ⚠ 口径①的桶用 **|z|**（⚠ 未区分正负）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
