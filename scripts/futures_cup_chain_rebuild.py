# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 真链重建：⭐ 用【无复权链】量"边是否还在"。

## 为什么（⚠ 这是唯一正确的路）
⛔ 主连是前向复权 ⇒ ⚠ **段收益与真链逐日差 0.055%~0.106%（中位）** ⇒ ⛔ **信噪比 ≈1** ✓
⇒ ⭐⭐ **所以必须用【无复权链】重算"边"** ✓

## ⚠ 口径（⚠ 与主连版的关键差别）
| 项 | 主连版 | ⭐ **真链版** |
|---|---|---|
| 品种池 | 一手名义 ≤40 万 + 成交额前 70% | ⭐ **同样的池，⚠ 但只用【有链数据】的品种** |
| 信号 | `−(close/open − 1)` 的 z 分 | ⭐ **同一公式，⚠ 但用【链价】** |
| 收益 | 主连 `close_{d+1}/close_d` | ⭐ **链价 `close_{d+1}/close_d`** |
| ⚠ 换月 | ⚠ **主连已抹平** | ⛔ **链里保留（⚠ 真实）** |

## ⚠ 判据（⛔ 不改）
⭐ **"边" = 每日 `mean(前K) − mean(后K)` 的【段收益】差**（⚠ 即轮 4 的锚点）✓
⭐ **对照锚点 = +0.0972%/日**（⚠ 主连版）⇒ ⭐ **看真链版差多少** ✓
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
TOPK = 4          # ⚠ 品种少 ⇒ 用 top4/bottom4（⚠ 与 16 腿版不同）


def key_of(v: str, c: str):
    n = c[len(v):]
    if len(n) == 3:
        return (2000 + int(n[0]), int(n[1:]))
    return (2000 + int(n[:2]), int(n[2:]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topk", type=int, default=TOPK)
    a = ap.parse_args()
    if not CACHE.exists():
        print("⛔ 无缓存 ⇒ ⭐ 先跑 `futures_cup_percontract_db.py --emit`")
        return 2
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    # ⭐ 按品种归组
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        v = "".join(ch for ch in c if ch.isalpha())
        byvar[v.lower()].append(c)
    print("⭐⭐⭐⭐⭐ 真链重建：⭐ 用【无复权链】量 边是否还在")
    print("═" * 100)
    print("  ⭐ 缓存 **%d** 个合约 · 覆盖 **%d** 个品种" % (len(cache), len(byvar)))

    # ⭐ 建链 + 算段收益
    chain_seg = {}         # ⭐ v -> {date: (seg_return, close)}
    for v, codes in sorted(byvar.items()):
        cs = sorted(codes, key=lambda c: key_of(v, c))
        rows = {}
        last = None
        for c in cs:
            ds = [r for r in cache[c]["data"] if last is None or r[0] > last]
            for r in ds:
                rows[r[0]] = (r[1], r[4])       # ⭐ (open, close)
            if ds:
                last = ds[-1][0]
        seg = {}
        for d, (o, cl) in rows.items():
            if o and o > 0 and cl:
                seg[d] = (cl / o - 1.0, cl)
        if len(seg) > 100:
            chain_seg[v] = seg
    print("  ⭐ 建链成功 **%d** 个品种：%s"
          % (len(chain_seg), " ".join(sorted(chain_seg))))
    if len(chain_seg) < 2 * a.topk:
        print("  ⚠ **品种不足**（%d < %d）⇒ ⚠ 无法做横截面（⚠ 继续抓）"
              % (len(chain_seg), 2 * a.topk))
        return 3

    # ⭐ 逐日横截面
    alld = sorted({d for s in chain_seg.values() for d in s})
    daily = []
    for d in alld:
        vals = {v: chain_seg[v][d][0] for v in chain_seg if d in chain_seg[v]}
        if len(vals) < 2 * a.topk:
            continue
        vv = list(vals.values())
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
        z = {v: -(x - mu) / sd for v, x in vals.items()}
        order = sorted(z, key=lambda v: -z[v])
        L = order[:a.topk]
        S_ = order[-a.topk:]
        daily.append((d, L, S_, chain_seg))
    print("  ⭐ 有效横截面日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    # ⭐ ① 段收益的边（⚠ = 轮 4 的锚点口径）
    tot, n = 0.0, 0
    for d, L, S_, cs in daily:
        a_ = sum(cs[v][d][0] for v in L) / len(L)
        b_ = sum(cs[v][d][0] for v in S_) / len(S_)
        tot += (a_ - b_)
        n += 1
    edge = tot / n
    print()
    print("  ── ① ⭐ **段收益的边**（⚠ 与锚点同口径）──")
    print("     ⭐ 真链版 **%+.4f%% / 日**" % (edge * 100))
    print("     ⭐ 主连锚点 **+0.0972%% / 日** ⇒ ⚠ 差 **%+.4f%%**"
          % ((edge - 0.000972) * 100))
    if edge > 0:
        print("     ⇒ ⭐ **边【存在】（同号）** ✓")
    else:
        print("     ⇒ ⛔ **边【消失或反号】** ⇒ ⚠ 主连版的边是复权假象")

    # ⭐ ② 全日收益的边（⚠ 即策略实际持有的那一段）
    print()
    print("  ── ② ⭐ **全日收益的边**（⚠ `close_{d+1}/close_d − 1`，⭐ 策略实际持有）──")
    cl = {v: {d: chain_seg[v][d][1] for d in chain_seg[v]} for v in chain_seg}
    ds = sorted({d for s in cl.values() for d in s})
    idx = {v: sorted(cl[v]) for v in cl}
    pos = {v: {d: i for i, d in enumerate(idx[v])} for v in cl}
    tot2, n2 = 0.0, 0
    for d, L, S_, _cs in daily:
        a_, b_ = 0.0, 0.0
        okL, okS = 0, 0
        for v in L:
            i = pos[v].get(d)
            if i is not None and i + 1 < len(idx[v]):
                a_ += cl[v][idx[v][i + 1]] / cl[v][d] - 1.0
                okL += 1
        for v in S_:
            i = pos[v].get(d)
            if i is not None and i + 1 < len(idx[v]):
                b_ += cl[v][idx[v][i + 1]] / cl[v][d] - 1.0
                okS += 1
        if okL == len(L) and okS == len(S_):
            tot2 += (a_ / okL - b_ / okS)
            n2 += 1
    if n2:
        e2 = tot2 / n2
        print("     ⭐ 真链版 **%+.4f%% / 日**（⚠ n=%d）" % (e2 * 100, n2))
        print("     ⭐ 主连版（N=1 正确核）毛 **+0.0473%% / 日** ⇒ ⚠ 差 **%+.4f%%**"
              % ((e2 - 0.000473) * 100))
    else:
        print("     ⚠ 样本不足")
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若【同号且量级相近】⇒ ⭐ 边是真的（⚠ 主连复权未毁掉它）")
    print("     ⛔ 若【反号或消失】⇒ ⛔ 主连版的边是复权假象")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **品种只有 %d 个**（⚠ 远少于主连版的 60+）⇒ ⚠ 统计力弱" % len(chain_seg))
    print("     ② ⚠ **只 ~2.5 年**（⚠ 新浪逐合约的极限）")
    print("     ③ ⚠ **TOPK=%d**（⚠ 因为品种少，⛔ 不是 8）" % a.topk)
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
