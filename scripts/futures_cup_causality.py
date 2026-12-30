# -*- coding: utf-8 -*-
"""⚠⚠⚠ 方向性诊断：⚠ **中国能否预测外盘**？—— ⚠ 若【互为因果】⇒ 必有隐藏前视。

## 逻辑（⚠ 决定性）
⭐ 若「外盘 t−1 → 中国 t」年化 **91%** 是真的 ⇒
⚠️ 那**反向**「中国 t−1 → 外盘 t」**应当【接近 0】**（⚠ 因为信息单向流动）✓
⭐⭐ **但若反向【也】显著** ⇒ ⛔ **说明是【共同信息 / 日期对齐错误】**，
⛔ **而不是"外盘驱动中国"** ✓

## 本器（⚠ 六个方向都算）
| # | 信号源 | 目标 | 期望 |
|---|---|---|---|
| **A** | 外盘 t−1 | 中国 t（日内段） | ⭐ 若真 ⇒ 高 |
| **B** | 中国 t−1 | 外盘 t | ⚠ **应接近 0** |
| **C** | 外盘 t−1 | 中国 t（**收盘→收盘**） | ⚠ 含隔夜 ⇒ 更高 |
| **D** | 中国 t−1 | 外盘 t（**收盘→收盘**） | ⚠ **应接近 0** |
| **E** | 外盘 t−1 | **中国 t−1**（⚠ 同日错配） | ⚠ 若高 ⇒ 对齐错 |
| **F** | 中国 t | 外盘 t（⚠ **同日**） | ⚠ 若高 ⇒ 同日强相关（⚠ 正常） |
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


def main() -> int:
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, cl in rows:
        if cl and cl > 0 and op and op > 0:
            P[sym.lower()].append((d, op, cl))

    def cr(ser):
        ds = sorted(ser)
        return {ds[i]: (ser[ds[i]] / ser[ds[i - 1]] - 1.0, ser[ds[i]])
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: cr(data[k]) for k in data}
    PC = {}
    PI = {}
    for k, v in P.items():
        ds = [x[0] for x in v]
        CC = {ds[i]: v[i][2] / v[i - 1][2] - 1.0 for i in range(1, len(v)) if v[i - 1][2]}
        II = {ds[i]: v[i][2] / v[i][1] - 1.0 for i in range(1, len(v)) if v[i][1]}
        PC[k] = CC
        PI[k] = II

    print("⚠⚠⚠ 方向性诊断：⚠ **中国能否预测外盘**？")
    print("═" * 104)
    print("  ⭐ 判据：**若 A 高而 B 也高 ⇒ 必有隐藏前视**（⚠ 信息应单向流动）")
    print()
    print("  %-6s %-6s %-28s %9s %9s %10s %10s"
          % ("品种", "外盘", "方向", "样本", "命中率", "净日均", "年化(×250)"))
    print("  " + "─" * 92)
    rowsets = []
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in F:
            continue
        fs = F[fk]
        fd = sorted(fs)
        fidx = {d: i for i, d in enumerate(fd)}
        cc = PC[cns]
        ii = PI[cns]
        pdd = sorted(cc)
        # ⭐ 六个方向
        defs = [
            ("A 外盘_{t−1} → 中国_t 日内", lambda d: fs[fd[fidx[d] - 1]][0] if
             (d in fidx and fidx[d] - 1 >= 0) else None,
             lambda d: ii.get(d)),
            ("B 中国_{t−1} → 外盘_t", lambda d: cc.get(pdd[pdd.index(d) - 1]) if
             (d in cc and pdd.index(d) - 1 >= 0) else None,
             lambda d: fs.get(d, (None, None))[0]),
            ("C 外盘_{t−1} → 中国_t 收盘", lambda d: fs[fd[fidx[d] - 1]][0] if
             (d in fidx and fidx[d] - 1 >= 0) else None,
             lambda d: cc.get(d)),
            ("D 中国_{t−1} → 外盘_t 收盘", lambda d: cc.get(pdd[pdd.index(d) - 1]) if
             (d in cc and pdd.index(d) - 1 >= 0) else None,
             lambda d: fs.get(d, (None, None))[0]),
            ("E 外盘_t → 中国_t 日内（同日）", lambda d: fs.get(d, (None, None))[0],
             lambda d: ii.get(d)),
        ]
        common = sorted(set(cc) & set(fs))
        for lab, sigf, tgf in defs:
            v, hit = [], 0
            n = 0
            for d in common:
                if d <= TRAIN_END:
                    continue
                sg = sigf(d)
                tg = tgf(d)
                if sg is None or tg is None:
                    continue
                w = 1.0 if sg > 0 else -1.0
                v.append(w * tg - 2 * 0.70 / 10000.0)
                if w * tg > 0:
                    hit += 1
                n += 1
            if n < 100:
                continue
            mu = sum(v) / len(v)
            rowsets.append((lab, mu, hit / n, n))
            print("  %-6s %-6s %-28s %9d %8.2f%% %9.4f%% %9.1f%%"
                  % (cns, fk, lab, n, 100.0 * hit / n, mu * 100, mu * 250 * 100))

    print()
    print("  ── ⭐⭐⭐ 按方向汇总（⚠ 关键判读）──")
    bydir = collections.defaultdict(list)
    for lab, mu, hr, n in rowsets:
        bydir[lab[:1]].append((mu, hr, n))
    for k in sorted(bydir):
        v = bydir[k]
        wm = sum(m * n for m, _h, n in v) / sum(n for _m, _h, n in v)
        wh = sum(h * n for _m, h, n in v) / sum(n for _m, _h, n in v)
        lab = {"A": "外盘_{t−1} → 中国_t 日内", "B": "中国_{t−1} → 外盘_t",
               "C": "外盘_{t−1} → 中国_t 收盘", "D": "中国_{t−1} → 外盘_t 收盘",
               "E": "外盘_t → 中国_t 日内（同日）"}[k]
        print("     %-32s 加权净日均 **%+.4f%%** · 命中率 **%.2f%%** · 年化×250 **%+.1f%%**"
              % (lab, wm * 100, wh * 100, wm * 250 * 100))
    print()
    print("  ⭐⭐ 判读（⚠ 预注册）：")
    A = bydir.get("A", [])
    B = bydir.get("B", [])
    if A and B:
        wmA = sum(m * n for m, _h, n in A) / sum(n for _m, _h, n in A)
        wmB = sum(m * n for m, _h, n in B) / sum(n for _m, _h, n in B)
        print("     ⭐ A（外盘→中国）净日均 **%+.4f%%** · B（中国→外盘）净日均 **%+.4f%%**"
              % (wmA * 100, wmB * 100))
        if wmB > 0.5 * wmA and wmB > 0.0005:
            print("     ⛔⛔ **B 也显著为正 ⇒ 互为因果 ⇒ 必有隐藏前视/对齐错误** ✓")
        else:
            print("     ⭐ **B 明显弱于 A ⇒ 信息单向 ⇒ A 可能真实**（⚠ 但仍需查时区）✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 方向 B/D 里 **中国 t−1 的信息在外盘 t 之前**（⚠ 时序上成立）")
    print("     ② ⚠ 未含滑点（⚠ 只有 0.70 bps × 2）")
    print("     ③ ⛔ 本器**只诊断**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
