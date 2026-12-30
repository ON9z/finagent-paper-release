# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 仓单×基差交互的【完整检验】（⚠️ 新发现 · 必须过全尺子）。

## ⚠️ 初测结果（⚠️ 上一轮）
```
⭐ 交互（贴水 + 减仓 ⇒ 做多）：n=5292 · 净 **+0.0434%** · t=**+2.36** · 胜率 51.4% · ⭐ 逐年正 5/6
⚠️ 而各自单独都【无效】（只基差 t=−9.16 · 只仓单 t=−2.20）
⇒ ⚠️ **样本只 17 品种 · t=+2.36 不够强** ⇒ ⭐ **本器补全尺子** ✓
```
## ⚠️ 五把尺子
| # | 尺子 |
|---|---|
| **1** | ⭐ 置换检验（⚠️ 打乱信号）|
| **2** | ⭐ 留一法（⚠️ 剔任一品种）|
| **3** | ⭐ 分档（⚠️ 按强度）|
| **4** | ⭐ 逐段时间（⚠️ 逐年 + 前后半）|
| **5** | ⭐ 品种级成本（⚠️ 已确证费率）|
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
NP = 200


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def mapvar(ts: str, syms: set) -> str:
    base = ts.split(".")[0]
    stem = base
    for suf in ("ZL", "00"):
        if stem.upper().endswith(suf):
            stem = stem[:-2]
            break
    for c in (stem.lower(), stem.upper(), stem):
        if c in syms:
            return c
    return ""


def main() -> int:
    print("⭐⭐⭐⭐⭐ 仓单×基差交互的完整检验")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
    bas = list(bc.execute(
        "SELECT thscode, date, close_basis_rate FROM futures_basis "
        "WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
    rec = list(bc.execute(
        "SELECT thscode, date, amount_change FROM futures_receipt "
        "WHERE amount_change IS NOT NULL ORDER BY thscode, date"))
    bc.close()
    basd = collections.defaultdict(dict)
    for ts, d, br in bas:
        v = mapvar(ts, syms)
        if v and v not in DEAD:
            basd[v][d] = br
    recd = collections.defaultdict(dict)
    for ts, d, ch in rec:
        v = mapvar(ts, syms)
        if v and v not in DEAD:
            recd[v][d] = ch
    common = [v for v in basd if v in recd]
    print("  ⭐ 交集品种 = %d：%s" % (len(common), " ".join(common)))
    print()

    def cost_of(v, p):
        fee = spec.get(v.lower(), (None, 10, 1))[0]
        tick = spec.get(v.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 建观测（⚠️ 带基差与仓单的原值 ⇒ 供分档）
    obs = []
    for v in common:
        ds = sorted(px[v])
        for i in range(1, len(ds) - 1):
            d = ds[i]
            if d not in basd[v] or d not in recd[v]:
                continue
            n = ds[i + 1]
            o, c = px[v][n]
            o2, c2 = px[v][d]
            if not o or not c:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.20:
                continue
            br, ch = basd[v][d], recd[v][d]
            # ⭐ 强度 = |br| 的标准化 + |ch| 的标准化（⚠️ 用简单量纲）
            sgn_br = -1.0 if br > 0 else 1.0      # ⭐ 贴水 ⇒ 做多
            sgn_ch = -1.0 if ch > 0 else 1.0      # ⭐ 减仓 ⇒ 做多
            # ⭐ 只在【方向一致】时入场
            if sgn_br != sgn_ch:
                continue
            obs.append((n, v, sgn_br, abs(br), seg - cost_of(v, c)))
    print("  ⭐ 观测 = %d · 品种 = %d" % (len(obs), len({x[1] for x in obs})))
    ys = [x[2] * x[4] for x in obs]
    m, t, n = tstat(ys)
    win = sum(1 for y in ys if y > 0) / n if n else 0
    print("  ⭐ 基准：净 %+.4f%% · t=**%+.2f** · 胜率 %.1f%%" % (m * 100, t, win * 100))
    print()
    # ══ ① 置换检验
    print("  ── ① ⭐⭐ 置换检验（⚠ 打乱信号方向 · %d 次）──" % NP)
    real = t
    sg = [x[2] for x in obs]
    rng = random.Random(20261009)
    null = []
    for _ in range(NP):
        rng.shuffle(sg)
        null.append(tstat([sg[i] * obs[i][4] for i in range(len(obs))])[1])
    null.sort()
    ge = sum(1 for x in null if abs(x) >= abs(real))
    p = (ge + 1) / (NP + 1)
    print("     ⭐ 真实 |t| = **%.2f** · 置换 |t| 范围 %.2f~%.2f（95%% %.2f）"
          % (abs(real), abs(null[0]), abs(null[-1]), abs(null[int(0.95 * len(null))])))
    print("     ⭐ **p = %.4f**（%d/%d）⇒ %s"
          % (p, ge, NP, "⭐⭐ **过**" if p < 0.01 else ("⚠ 边缘" if p < 0.05 else "⛔ **不过**")))
    print()
    # ══ ② 留一法
    print("  ── ② ⭐ 留一法（⚠ 剔任一品种）──")
    res = []
    for v in {x[1] for x in obs}:
        sub = [x for x in obs if x[1] != v]
        m2, t2, n2 = tstat([x[2] * x[4] for x in sub])
        res.append((v, t2))
    res.sort(key=lambda r: r[1])
    print("     ⭐ 剔后 t 范围：**%+.2f ~ %+.2f**（⚠ 跨 0 ⇒ 不稳）" % (res[0][1], res[-1][1]))
    print("     ⭐ 剔后最正 3：%s" % " ".join("%s(%+.2f)" % r for r in res[-3:]))
    print("     ⭐ 剔后最负 3：%s" % " ".join("%s(%+.2f)" % r for r in res[:3]))
    print()
    # ══ ③ 分档
    print("  ── ③ ⭐ 分档（⚠ 按 |基差| 升序）──")
    obs_sorted = sorted(obs, key=lambda x: x[3])
    nq = len(obs_sorted) // 4
    for k, lab in enumerate(("Q1 最小", "Q2", "Q3", "Q4 最大")):
        sub = obs_sorted[k * nq:(k + 1) * nq]
        if len(sub) < 50:
            continue
        m2, t2, n2 = tstat([x[2] * x[4] for x in sub])
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "⛔")
        print("     ⭐ %-8s n=%-5d 净 %+.4f%% · t=%+.2f %s" % (lab, n2, m2 * 100, t2, vd))
    print()
    # ══ ④ 逐段
    print("  ── ④ ⭐ 逐段 ──")
    byy = collections.defaultdict(list)
    for d, v, sg2, ab, y in obs:
        byy[d[:4]].append(sg2 * y)
    pos = 0
    for y in sorted(byy):
        m2, t2, n2 = tstat(byy[y])
        if m2 > 0:
            pos += 1
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t=%+.2f %s" % (y, n2, m2 * 100, t2, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (pos, len(byy)))
    # ⭐ 前后半
    ds_all = sorted({x[0] for x in obs})
    mid = ds_all[len(ds_all) // 2]
    for lab, sub in (("前半", [x for x in obs if x[0] < mid]),
                     ("后半", [x for x in obs if x[0] >= mid])):
        m2, t2, n2 = tstat([x[2] * x[4] for x in sub])
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t=%+.2f" % (lab, n2, m2 * 100, t2))
    print()
    # ══ ⑤ 逐品种
    print("  ── ⑤ ⭐ 逐品种 ──")
    byv = collections.defaultdict(list)
    for d, v, sg2, ab, y in obs:
        byv[v].append(sg2 * y)
    rws = [(v, *tstat(x)) for v, x in byv.items() if len(x) >= 50]
    rws.sort(key=lambda r: -r[2])
    posv = sum(1 for _, m2, _, _ in rws if m2 > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）**" % (len(rws), posv,
          100.0 * posv / len(rws) if rws else 0))
    for r in rws:
        print("        ⭐ %-5s n=%-5d 净 %+.4f%% · t=%+.2f" % (r[0], r[3], r[1] * 100, r[2]))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    ok = (p < 0.05) and (res[0][1] * res[-1][1] > 0) and (posv / max(1, len(rws)) > 0.5)
    print("     ⭐ 置换 p=%.4f · 留一法跨 0=%s · 逐品种正 %.0f%%"
          % (p, "是" if res[0][1] * res[-1][1] < 0 else "否",
             100.0 * posv / max(1, len(rws))))
    print("     ⭐ **%s**" % ("⭐⭐ **过全尺子 ⇒ 新因子**" if ok else "⛔ **未过全尺子 ⇒ 不成立**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只 17 品种**（⚠️ 交集小）")
    print("     ② ⚠ **基差与仓单都是【日频】**（⚠️ 发布有延迟）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
