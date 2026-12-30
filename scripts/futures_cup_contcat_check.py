# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 主连拼接检验：⭐ 找"零滞后"的日子（⚠ 未复权拼接的特征）。

## 为什么（⚠ 这是仍未建模的那件事）
⛔ 我回测用的是【主连价】⇒ ⚠ **若它是【未复权】拼接** ⇒
⛔ **换月当日的收益是【假】的**（⚠ 合约价差被当成价格变动）✓

## ⭐ 关键洞见（⚠ 找一个数据内生的指纹）
⭐ 主连是"每天选主力合约"拼出来的 ⇒ ⭐ **换月当天，主连的 OHLC 会整体跳到新合约** ✓
⭐ 而新合约的价差 ⇒ ⭐ **表现为一个【零滞后的阶跃】** ✓
⭐ **但还有一个更强的指纹**：
```
⭐ 主连的 open/close 是【不同合约】的价 ⇒
⭐ 换月当日，主连的 (close_d/open_d − 1) 会包含【合约价差】
⇒ ⭐ 而那个价差与【真实日内波动】无关
⇒ ⭐⭐ 所以：⭐ 换月日的（close/open − 1）会【异常大】
```
⭐⭐ **本器就找这些日子，并检验**：
| # | 检验 |
|---|---|
| **1** | ⭐ **`close/open − 1` 的极端尾部**（⚠ 找异常值）|
| **2** | ⭐ **这些日子是否【集中在月初/月中】**（⚠ 换月时间的特征）|
| **3** | ⭐ **剔除它们后 A 路线的年化掉多少**（⚠ 敏感性）|
"""
from __future__ import annotations

import argparse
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl))
    print("⭐⭐⭐⭐⭐ 主连拼接检验（⚠ 找未复权拼接的指纹）")
    print("═" * 104)

    # ⭐ ① 段收益分布的极端尾部
    seg = []
    for s, arr in S.items():
        for i, (_d, op, _h, _l, cl) in enumerate(arr):
            if op and op > 0 and cl:
                v = cl / op - 1.0
                if abs(v) < 0.60:
                    seg.append((v, _d, s))
    seg.sort()
    n = len(seg)
    print("  ── ① ⭐ **`close/open − 1` 的分布**（⚠ %d 个样本）──" % n)
    for q in (0.0001, 0.001, 0.01, 0.05, 0.5, 0.95, 0.99, 0.999, 0.9999):
        print("     %8.4f%% 分位 ⇒ **%+.3f%%**" % (q * 100, seg[int(q * (n - 1))][0] * 100))

    # ⭐ ② 极端值的日期分布（⚠ 换月应在月初/月中）
    thr = 0.06
    big = [(v, d, s) for v, d, s in seg if abs(v) > thr]
    print()
    print("  ── ② ⭐ **|段收益| > %.0f%% 的日子分布**（⚠ %d 个 · %.3f%%）──"
          % (thr * 100, len(big), 100.0 * len(big) / n))
    byday = collections.Counter()
    for _v, d, _s in big:
        byday[int(d[8:10])] += 1
    tot_byday = collections.Counter()
    for _v, d, _s in seg:
        tot_byday[int(d[8:10])] += 1
    print("     %-8s %8s %8s %10s" % ("日", "极端数", "总数", "占比"))
    print("     " + "─" * 38)
    for dd in range(1, 32):
        if tot_byday[dd] == 0:
            continue
        r = 100.0 * byday[dd] / tot_byday[dd]
        if r > 0.20 or byday[dd] > 200:
            print("     %-8d %8d %8d %9.3f%% %s"
                  % (dd, byday[dd], tot_byday[dd], r, "⚠ 偏高" if r > 0.20 else ""))

    # ⭐ ③ 剔除后对 A 路线的影响
    print()
    print("  ── ③ ⭐ **剔除极端段收益后 A 路线的年化**（⚠ N=20 · 含换月）──")
    spec = json.loads((ROOT / "logs" / "futures_cup_contract_spec.json").read_text(encoding="utf-8"))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    CAP = 5_000_000.0
    FEE, SLIP, ANN = 0.70, 2.0, math.sqrt(250)
    TOPN, NH = 8, 20

    def run(max_seg):
        perday, pos = [], None
        for idx, d in enumerate(days):
            if pos is None:
                t = {}
                for s, arr in S.items():
                    i = IDX[s].get(d)
                    spy = spec.get(s)
                    if i is None or not spy or not spy.get("mult"):
                        continue
                    if arr[i][4] * spy["mult"] > 400_000:
                        continue
                    v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0) \
                        if False else None
                    # ⚠ 库里这次没取 volume ⇒ ⭐ 用价格中位数代理（⚠ 近似）
                    v = sorted(x[4] for x in arr if x[0] < d)
                    if len(v) >= 200:
                        t[s] = v[len(v) // 2]
                if len(t) < 2 * TOPN:
                    continue
                rk = sorted(t, key=lambda k: -t[k])
                UNIV = rk[:int(len(rk) * 0.7)]
                sig, n1 = {}, {}
                for s in UNIV:
                    arr = S[s]
                    i = IDX[s].get(d)
                    if i is None or i < 62:
                        continue
                    _dd, op, _h, _l, cl = arr[i]
                    if not op or op <= 0:
                        continue
                    it = cl / op - 1.0
                    if max_seg is not None and abs(it) > max_seg:
                        continue
                    sig[s] = -it
                    n1[s] = cl * spec[s]["mult"]
                if len(sig) < 2 * TOPN:
                    continue
                vv = list(sig.values())
                mu = sum(vv) / len(vv)
                sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
                zz = {s: (sig[s] - mu) / sd for s in sig}
                order = sorted(zz, key=lambda s: -zz[s])
                legs, ok = [], True
                for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
                    for s in names:
                        if s not in n1:
                            ok = False
                            break
                        legs.append({"s": s, "side": side, "n1": n1[s]})
                    if not ok:
                        break
                if not ok or len(legs) != 2 * TOPN:
                    continue
                pos = {"legs": legs, "left": NH}
                tots = sum(l["n1"] for l in legs)
                c = tots * (FEE + SLIP) / 10000.0
                d1 = days[min(idx + NH, len(days) - 1)]
                if d[:7] != d1[:7]:
                    c += tots * 2 * (FEE + SLIP) / 10000.0
                perday.append(-c)
                pos["left"] -= 1
                if pos["left"] <= 0:
                    pos = None
                continue
            p = 0.0
            for lg in pos["legs"]:
                arr = S[lg["s"]]
                i = IDX[lg["s"]].get(d)
                if i is None or i < 1:
                    continue
                c0, c1 = arr[i - 1][4], arr[i][4]
                if not c0 or not c1 or c0 <= 0:
                    continue
                p += (1 if lg["side"] == "long" else -1) * lg["n1"] * (c1 / c0 - 1.0)
            pos["left"] -= 1
            c = 0.0
            if pos["left"] <= 0:
                c = sum(l["n1"] for l in pos["legs"]) * (FEE + SLIP) / 10000.0
            perday.append(p - c)
            if pos["left"] <= 0:
                pos = None
        v = perday
        nav = CAP + sum(v)
        if nav <= 0 or len(v) < 100:
            return None
        ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
        nvp, pk, mdd = CAP, CAP, 0.0
        for x in v:
            nvp += x
            pk = max(pk, nvp)
            mdd = max(mdd, 1.0 - nvp / pk)
        return ann, mdd

    print("     %-14s %12s %11s" % ("段收益上限", "真实年化", "回撤"))
    print("     " + "─" * 40)
    base = run(None)
    for ms, lab in ((None, "无剔除"), (0.15, "≤15%"), (0.10, "≤10%"),
                    (0.06, "≤6%"), (0.04, "≤4%")):
        r = run(ms)
        if r is None:
            print("     %-14s ⛔ 样本不足" % lab)
            continue
        print("     %-14s %+11.2f%% %10.2f%% %s"
              % (lab, r[0] * 100, r[1] * 100,
                 ("⚠ 掉 %.0f%%" % (100 * (1 - r[0] / base[0]))) if base and r[0] < base[0] else ""))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若剔除极端段收益后年化【掉一半以上】⇒ ⛔ 收益来自拼接假象")
    print("     ⭐ 若【基本不变】⇒ ⭐ 拼接不是问题")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **本器这次没取 volume** ⇒ ⚠ 品种池用价格中位数代理（⚠ 与三件套不同）")
    print("     ② ⚠ 极端段收益也可能是**真实极端行情**（⛔ 无法区分）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
