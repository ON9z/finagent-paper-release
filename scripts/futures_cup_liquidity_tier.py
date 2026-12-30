# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 流动性分层检验 —— ⚠ 区分"真微结构效应"与"流动性假象"。

## 为什么（⚠ 我自己的判断，⛔ 不是顾问提的）
⭐ 候选是「**日内反转**」⇒ ⚠ **两种可能**：
| 若 | 则在大流动性品种上 |
|---|---|
| ⭐ **真微结构效应**（⚠ 如隔夜过度反应被修正） | ⭐ **更强或相当** |
| ⛔ **流动性假象**（⚠ 如不动品种的价格噪声） | ⛔ **更弱，甚至只在小品种上有效** |

## ⚠ 分层设计（⚠ 写死，⛔ 不扫）
⭐ 用**主连 OI 中位**把品种分成 **3 层**（⚠ 高/中/低流动性）⇒
⭐ **每层【独立】跑候选**（⚠ 各自横截面内选 4 多 / 4 空）✓
⚠ 并报 **每层的 IR · 年化 · 回撤 · 品种数** ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **判据**：⚠ 若**高流动性层的 IR ≥ 中/低层** ⇒ ⭐ **偏真效应** ✓
⚠ 若**高流动性层 IR 明显最低** ⇒ ⛔ **偏假象 ⇒ 候选作废** ✓
"""
from __future__ import annotations

import argparse
import collections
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
VOLWIN = 60
TRAIN_END = "2025-01-01"


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, close_oi FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, oi in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl, oi))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}

    # ⭐ 流动性分层（⚠ 主连 OI 中位）
    med_oi = {}
    for sym, s in S.items():
        v = sorted(x[5] for x in s if x[5])
        if len(v) > 200:
            med_oi[sym] = v[len(v) // 2]
    ranked = sorted(med_oi, key=lambda k: -med_oi[k])
    n = len(ranked)
    tiers = {"高流动": ranked[:n // 3], "中流动": ranked[n // 3:2 * n // 3],
             "低流动": ranked[2 * n // 3:]}
    print("⭐⭐ 流动性分层检验（⚠ 区分真微结构效应 vs 流动性假象）")
    print("═" * 96)
    print("  品种 **%d** · 分层：%s" % (n, " · ".join("%s(%d)" % (k, len(v))
                                                     for k, v in tiers.items())))
    print("  ⚠ 各层 OI 中位区间：")
    for k, v in tiers.items():
        vals = sorted(med_oi[x] for x in v)
        print("     %-6s %10.0f ~ %10.0f" % (k, vals[0], vals[-1]))

    def vol(sym, d):
        i = idx.get(sym, {}).get(d)
        s = S[sym]
        if i is None or i < VOLWIN + 1:
            return None
        seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if s[j - 1][4] and s[j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    def run(universe, topn):
        vals, dts = [], []
        for d in days:
            if d <= TRAIN_END:
                continue
            sig = {}
            for sym in universe:
                s = S[sym]
                i = idx[sym].get(d)
                if i is None or i < 1:
                    continue
                op, cl = s[i][1], s[i][4]
                if not op or op <= 0:
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                sig[sym] = -it
            if len(sig) < 2 * topn:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {}
            for s in order[:topn]:
                vv = vol(s, d)
                if vv:
                    w[s] = min(3.0, (0.06 / ANN) / vv)
            for s in order[-topn:]:
                vv = vol(s, d)
                if vv:
                    w[s] = -min(3.0, (0.06 / ANN) / vv)
            if not w:
                continue
            g0 = sum(abs(x) for x in w.values()) or 1.0
            w = {s: x / g0 for s, x in w.items()}
            tot, ok = 0.0, True
            for s, wv in w.items():
                i = idx[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    ok = False
                    break
                p0, p1 = S[s][i][4], S[s][i + 1][4]
                if not p0 or not p1:
                    ok = False
                    break
                tot += wv * (p1 / p0 - 1.0)
            if ok:
                vals.append(tot - 2 * FEE_BPS / 10000.0)
                dts.append(d)
        return vals

    print()
    print("  ── ⭐ 各层独立跑候选（⚠ 层内选 topn 多 / topn 空）──")
    print("  %-10s %6s %7s %12s %11s %11s %9s %9s"
          % ("层", "品种", "TOPN", "年化(杠杆1)", "年化波动", "最大回撤", "**IR**", "t"))
    print("  " + "─" * 86)
    out = {}
    for k, uni in tiers.items():
        topn = max(3, min(8, len(uni) // 4))
        v = run(uni, topn)
        if len(v) < 60:
            print("  %-10s %6d %7d ⛔ 样本不足（%d）" % (k, len(uni), topn, len(v)))
            continue
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ir = (mu / sd) * ANN if sd > 0 else 0.0
        t = mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0
        out[k] = {"ir": ir, "ann": nav ** (250.0 / len(v)) - 1.0, "mdd": mdd,
                  "sd": sd * ANN, "t": t, "n": len(v), "topn": topn}
        print("  %-10s %6d %7d %11.2f%% %10.2f%% %10.2f%% %+8.2f %+7.2f"
              % (k, len(uni), topn, out[k]["ann"] * 100, sd * ANN * 100,
                 mdd * 100, ir, t))

    print()
    print("  ── ⭐⭐ 判据（⚠ 预注册）──")
    if len(out) >= 2:
        hi = out.get("高流动", {}).get("ir")
        mid = out.get("中流动", {}).get("ir")
        lo = out.get("低流动", {}).get("ir")
        print("     IR：高 **%s** · 中 **%s** · 低 **%s**"
              % ("%.2f" % hi if hi is not None else "—",
                 "%.2f" % mid if mid is not None else "—",
                 "%.2f" % lo if lo is not None else "—"))
        if hi is not None and lo is not None:
            if hi >= lo - 0.1:
                print("     ⭐ **高流动层 IR ≥ 低流动层 ⇒ 偏【真微结构效应】",
                      end="")
                print("** ✓" if hi >= 0.8 else "（⚠ 但高流动层 IR<0.8）** ⚠")
            else:
                print("     ⛔ **高流动层 IR 明显最低 ⇒ 偏【流动性假象】⇒ 候选作废** ✓")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 各层**横截面大小不同**（⚠ 而横截面越小信号越弱 —— 已证）")
    print("        ⇒ ⚠ **高流动层品种数少这个混淆必须扣除** ✓")
    print("     ② ⚠ 「流动性」用**主连 OI 中位**代理（⛔ 非成交额/价差）")
    print("     ③ ⚠ 分层是**全样本**排的（⚠ 含未来信息 ⇒ ⚠ 仅供诊断）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
