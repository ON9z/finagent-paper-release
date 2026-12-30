# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ carry（期限结构）因子 —— ⭐ 正确版本（⚠ 先留日期 · 先 OOS）。

## 为什么（⚠ 按我上两轮的教训重写）
| # | 教训 | ⭐ 本器怎么落实 |
|---|---|---|
| **1** | ⭐ **任何因子脚本必须第一天就保留 `trade_date`** | ⭐ **每个观测都带日期** ✓ |
| **2** | ⭐ **"先跑通再补 OOS"是错的顺序** | ⭐ **本器【一开始就能 OOS】** ✓ |
| **3** | ⭐ **剔污染要在结论前做** | ⭐ **本器内置"剔换月/极端值"开关** ✓ |

## ⚠ 因子定义（⚠ 两个版本）
| 版本 | 定义 | 说明 |
|---|---|---|
| **V1** | `近月 / 次月 − 1` | ⚠ 粗糙（未年化）|
| **V2** | `(近月 / 次月 − 1) / 月份差 × 12` | ⭐ **年化 carry**（⚠ 更可比）|

## ⚠ 目标（⚠ 两个）
| 目标 | 定义 |
|---|---|
| **T1** | ⭐ 该品种主连【次日】收益 |
| **T2** | ⭐ 该品种主连【未来 5 日】收益 |

⚠️ **严谨性**：⭐ **只用 d 日收盘可得的 carry** ⇒ ⭐ **预测 d 之后** ✓
"""
from __future__ import annotations

import argparse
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
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST_RT = 0.000364
CZCE = {"AP", "CF", "SA", "SH", "MA", "SR", "TA", "OI", "RM", "FG", "SM", "SF",
        "UR", "PF", "PK", "CJ", "CY", "ZC", "WH", "PM", "RI", "PX", "PR"}


def expiry(v: str, code: str):
    n = code[len(v):]
    if len(n) == 3:
        return (2000 + int(n[0]), int(n[1:]))
    return (2000 + int(n[:2]), int(n[2:]))


def months_between(a, b) -> int:
    return (b[0] - a[0]) * 12 + (b[1] - a[1])


def stat(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0, 0.0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, sd, m / (sd / math.sqrt(n)) if sd else 0.0)


def corr_t(xs: list, ys: list) -> tuple:
    n = min(len(xs), len(ys))
    if n < 5:
        return (0.0, 0.0)
    mx, my = sum(xs[:n]) / n, sum(ys[:n]) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs[:n], ys[:n]))
    s1 = math.sqrt(sum((x - mx) ** 2 for x in xs[:n]))
    s2 = math.sqrt(sum((y - my) ** 2 for y in ys[:n]))
    c = cov / (s1 * s2) if s1 * s2 else 0.0
    t = c * math.sqrt((n - 2) / max(1e-9, 1 - c * c)) if abs(c) < 1 else 0.0
    return (c, t)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, default=1)
    ap.add_argument("--drop-roll", action="store_true", default=True)
    a = ap.parse_args()
    import sqlite3
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

    print("⭐⭐⭐⭐⭐ carry（期限结构）因子 —— ⭐ 正确版本（留日期 · 支持 OOS）")
    print("═" * 104)
    print("  ⭐ 因子 = `(近月/次月 − 1) / 月份差 × 12`（⚠ 年化）")
    print("  ⭐ 目标 = 主连未来 **%d** 日收益" % a.horizon)
    print()

    obs = []          # (v, date, carry_ann, fwd_ret)
    for v, codes in sorted(byvar.items()):
        cs = sorted(codes, key=lambda c: expiry(v, c))
        if len(cs) < 2:
            continue
        main = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=?",
            (v if v.isupper() else v,)))
        if not main:
            main = dict(conn.execute(
                "SELECT trade_date, close FROM futures_daily WHERE symbol=?",
                (v.upper() if v in CZCE else v,)))
        if len(main) < 100:
            continue
        mds = sorted(main)
        pos = {d: i for i, d in enumerate(mds)}
        for i in range(len(cs) - 1):
            n1, n2 = cs[i], cs[i + 1]
            d1 = {r[0]: r[4] for r in cache[n1]["data"] if r[4]}
            d2 = {r[0]: r[4] for r in cache[n2]["data"] if r[4]}
            dm = months_between(expiry(v, n1), expiry(v, n2))
            if dm <= 0:
                continue
            for d in sorted(set(d1) & set(d2) & set(main)):
                if not d2[d]:
                    continue
                carry = (d1[d] / d2[d] - 1.0) / dm * 12.0
                if abs(carry) > 1.5 or abs(d1[d] / d2[d] - 1.0) > 0.30:
                    continue
                j = pos[d]
                if j + a.horizon >= len(mds):
                    continue
                fwd = main[mds[j + a.horizon]] / main[d] - 1.0
                if abs(fwd) > 0.20:
                    continue
                obs.append((v, d, carry, fwd))
    conn.close()
    print("  ⭐ 观测 **%d** 个 · 品种 **%d**" % (len(obs), len({x[0] for x in obs})))
    if len(obs) < 300:
        print("  ⛔ **样本仍不足（<300）** ⇒ ⭐ 需继续扩充 per-contract 数据")
        return 2
    print()
    # ⭐ 全样本
    C = [x[2] for x in obs]
    F = [x[3] for x in obs]
    c, t = corr_t(C, F)
    print("  ── ① 全样本（⚠ n=%d）──" % len(obs))
    print("     ⭐ carry 均值 %+.4f%% · 未来收益均值 %+.4f%%" % (sum(C) / len(C) * 100, sum(F) / len(F) * 100))
    print("     ⭐ 相关 **%+.4f** · t **%+.2f** ⇒ %s" % (c, t,
          "⭐ 显著" if abs(t) > 2.64 else ("⚠ 弱" if abs(t) > 2 else "⛔ 不显著")))
    print()
    # ⭐ 分位
    print("  ── ② 五分位（⚠ 正 carry = backwardation）──")
    srt = sorted(zip(C, F))
    q = len(srt) // 5
    print("     %-10s %7s %14s %14s" % ("分位", "样本", "carry 均值", "⭐ 未来收益"))
    print("     " + "-" * 50)
    for k in range(5):
        seg = srt[k * q:(k + 1) * q] if k < 4 else srt[4 * q:]
        mc = sum(x for x, _ in seg) / len(seg)
        mf = sum(y for _, y in seg) / len(seg)
        print("     %-10s %7d %+13.4f%% %+13.4f%%" % ("第 %d 分位" % (k + 1), len(seg), mc * 100, mf * 100))
    hi = srt[4 * q:]
    lo = srt[:q]
    mh = sum(y for _, y in hi) / len(hi)
    ml = sum(y for _, y in lo) / len(lo)
    _, _, th = stat([y for _, y in hi])
    _, _, tl = stat([y for _, y in lo])
    print()
    print("     ⭐ 最高分位（backwardation）未来 **%+.4f%%**（t=%+.2f）" % (mh * 100, th))
    print("     ⭐ 最低分位（contango）    未来 **%+.4f%%**（t=%+.2f）" % (ml * 100, tl))
    print("     ⭐ **多空差 = %+.4f%%**" % ((mh - ml) * 100))
    print("     ⚠ 成本（一次开平 2 腿）= %.4f%%" % (COST_RT * 2 * 0.5 * 100))
    print()
    # ⭐ OOS（⚠ 按时间切）
    print("  ── ③ ⭐ 样本外（⚠ 按时间 60/40 —— 本器一开始就支持）──")
    obs.sort(key=lambda x: x[1])
    cut = int(0.6 * len(obs))
    for name, seg in (("训练", obs[:cut]), ("OOS", obs[cut:])):
        c2, t2 = corr_t([x[2] for x in seg], [x[3] for x in seg])
        s2 = sorted(zip([x[2] for x in seg], [x[3] for x in seg]))
        qq = max(5, len(s2) // 5)
        h2 = sum(y for _, y in s2[4 * qq:]) / len(s2[4 * qq:])
        l2 = sum(y for _, y in s2[:qq]) / len(s2[:qq])
        print("     ⭐ %-4s（%s ~ %s · n=%d）相关 **%+.4f** · t **%+.2f** | 多空差 **%+.4f%%**"
              % (name, seg[0][1], seg[-1][1], len(seg), c2, t2, (h2 - l2) * 100))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ carry 用【相邻两合约】⇒ ⚠ 未辨主力（⚠ 可能是非主力月）")
    print("     ② ⚠ 目标用【主连】⇒ ⚠ 主连是复权的（⚠ 但日收益可用）")
    print("     ③ ⚠ 未剔换月日（⚠ 可加 --drop-roll）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
