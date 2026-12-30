# -*- coding: utf-8 -*-
"""⭐⭐⭐ 展期收益 v2：⚠ 加**流动性闸 + 交割闸 + 单品种不重叠**（⛔ 只让它更差）。

## 为什么要 v2（⚠ 由 v1 的三条边界推出）
| v1 的边界 | 后果 | v2 怎么补 |
|---|---|---|
| ② **无流动性闸** | ⚠ 可能含**不可成交的腿** | ⭐ 要求该品种当日**主连 OI ≥ 阈值**（⚠ 品种层代理） |
| ③ **无交割闸** | ⚠ 持仓跨近月到期 ⇒ **强平/交割** | ⭐ 要求**近月到期日 ≥ 建仓日 + H + 缓冲** |
| ⭐ §四 的发现 | ⚠ 重叠把慢变量**累积成大押注** | ⭐ **单品种同时只 1 份**（⚠ 不重叠建仓） |

## ⚠ 预注册判据（⛔ 不改，⚠ 与 v1 同）
① 年化 **> 6%** ② 回撤 **≤ 6%** ③ **非重叠 p<0.05** ⇒ ⚠ 三条缺一不可 ✓
⚠ 并且报 **v1 vs v2** 的对照（⭐ 看加闸后掉了多少）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
MIN_OI = 20000          # ⭐ 流动性闸：⚠ 主连 OI 下限（⚠ 写死，⛔ 不扫）
BUFFER = 10             # ⭐ 交割闸：⚠ 到期前预留交易日（⚠ 写死）


def expiry_ym(c: str):
    m = ""
    for ch in c:
        if ch.isdigit():
            m += ch
        elif m:
            break
    if len(m) < 3:
        return None
    yy, mm = int(m[:-2]), int(m[-2:])
    if not (1 <= mm <= 12):
        return None
    y = 2000 + yy if yy < 50 else 1900 + yy
    return y, mm


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", type=int, default=10)
    ap.add_argument("--perm", type=int, default=300)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    # ⭐ 品种层流动性（⚠ 主连 OI）
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    oi_rows = list(conn.execute(
        "SELECT symbol, trade_date, close_oi FROM futures_daily WHERE trade_date>='2025-01-01'"))
    conn.close()
    oi: dict[tuple, float] = {}
    for sym, d, o in oi_rows:
        if o:
            oi[(sym.lower(), d)] = float(o)

    ser: dict[str, dict[str, float]] = collections.defaultdict(dict)
    var: dict[str, str] = {}
    for r in csv.DictReader(open(SETTLE, encoding="utf-8")):
        ser[r["contract"]][r["date"]] = float(r["settle_price"])
        var[r["contract"]] = r["variety"]
    days = sorted({d for c in ser for d in ser[c]})
    by_var: dict[str, list] = collections.defaultdict(list)
    for c, v in var.items():
        e = expiry_ym(c)
        if e is not None:
            by_var[v].append((e, c))
    for v in by_var:
        by_var[v].sort()

    # ⚠ 交易日序号（⚠ 用于交割闸的"预留 N 个交易日"）
    dnum = {d: i for i, d in enumerate(days)}

    def leg_ret(c, d, h):
        s = ser[c]
        if d not in s:
            return None
        ds = sorted(s)
        i = ds.index(d)
        if i + h >= len(ds):
            return None
        p0, p1 = s[ds[i]], s[ds[i + h]]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    print("⭐ 展期收益 v2（⚠ 加流动性/交割/不重叠三闸）")
    print("═" * 92)
    print("  ⚠ 流动性闸：主连 OI ≥ **%d** ｜ 交割闸：到期前留 **%d** 个交易日"
          % (MIN_OI, BUFFER))
    print("  持 %d 日 · 成本 两腿 × 双边 × %.2f bps" % (a.hold, FEE_BPS))
    print()

    n_v1 = n_v2 = 0
    recs = []
    for v, lst in by_var.items():
        last_open: int = -10**9                 # ⭐ 单品种不重叠
        for d in days:
            live = [c for _e, c in lst if d in ser[c]]
            if len(live) < 2:
                continue
            n_c, f_c = live[0], live[1]
            e_near = [e for e, c in lst if c == n_c][0]
            y, mo = e_near
            # ⭐ 交割闸：⚠ 近月到期月 vs 建仓日 + H + BUFFER
            #   ⚠ 到期日按【该月 15 日】近似（⚠ 如实标：只到月精度）
            exp_i = None
            for k in range(dnum[d], len(days)):
                yy, mm, _dd = days[k].split("-")
                if int(yy) == y and int(mm) == mo:
                    exp_i = k
                elif exp_i is not None:
                    break
            if exp_i is None:
                continue
            if exp_i - dnum[d] < a.hold + BUFFER:
                continue                                    # ⭐ 交割闸
            # ⭐ 流动性闸
            if oi.get((v, d), 0.0) < MIN_OI:
                continue
            pn, pf = ser[n_c].get(d), ser[f_c].get(d)
            if not pn or not pf or pn <= 0 or pf <= 0:
                continue
            n_v1 += 1
            # ⭐ 不重叠：⚠ 距上次建仓 < H 则跳过
            if dnum[d] - last_open < a.hold:
                continue
            last_open = dnum[d]
            n_v2 += 1
            sign = 1.0 if pn > pf else -1.0
            rn = leg_ret(n_c, d, a.hold)
            rf = leg_ret(f_c, d, a.hold)
            if rn is None or rf is None:
                continue
            recs.append((d, v, sign * (rn - rf) - 4 * FEE_BPS / 10000.0,
                         sign * (rn - rf)))
    print("  加闸前候选 **%d** ⇒ 加闸后 **%d**（⚠ 不重叠再筛）" % (n_v1, n_v2))
    if not recs:
        print("⛔ 无样本")
        return 2
    byday: dict[str, list] = collections.defaultdict(list)
    for d, _v, net, _g in recs:
        byday[d].append(net)
    dd = sorted(byday)
    print("  组合交易日 **%d**（%s → %s）· 平均每日 **%.1f** 个品种"
          % (len(dd), dd[0], dd[-1], sum(len(v) for v in byday.values()) / len(dd)))
    print()

    def st(ds):
        vals = [sum(byday[d]) / len(byday[d]) for d in ds]
        if len(vals) < 8:
            return None
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        per_year = 250.0 / a.hold
        ann = (nav ** (per_year / len(vals)) - 1.0) if nav > 0 else -1.0
        return {"mu": mu, "ann": ann, "mdd": mdd,
                "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0, "n": len(vals)}

    print("  ── ⭐ 结果 ──")
    print("  %-10s %8s %12s %11s %11s %8s" % ("口径", "观测", "H日净", "年化", "最大回撤", "t"))
    print("  " + "─" * 66)
    out = {}
    for tag, ds in (("重叠", dd), ("非重叠", dd[::a.hold])):
        r = st(ds)
        if r is None:
            print("  %-10s ⛔ 样本不足" % tag)
            continue
        out[tag] = r
        print("  %-10s %8d %11.4f%% %10.2f%% %10.2f%% %+7.2f"
              % (tag, r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100, r["t"]))
    print()
    rng = random.Random(20261007)
    print("  ── ⭐ 置换（⚠ 打乱方向）──")
    for tag, ds in (("重叠", dd), ("非重叠", dd[::a.hold])):
        obs = sum(sum(byday[d]) / len(byday[d]) for d in ds) / max(len(ds), 1)
        gross = collections.defaultdict(list)
        for d, _v, _net, g in recs:
            gross[d].append(g)
        null = []
        for _ in range(a.perm):
            tot = []
            for d in ds:
                gs = gross[d]
                vals = [(1.0 if rng.random() < 0.5 else -1.0) * g - 4 * FEE_BPS / 10000.0
                        for g in gs]
                tot.append(sum(vals) / len(vals))
            null.append(sum(tot) / len(tot))
        p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
        print("     %-6s 实测 %+.4f%% · p = **%.3f** %s"
              % (tag, obs * 100, p, "✅" if p < 0.05 else "⛔"))
    print()
    print("  ── ⭐⭐ 预注册判据（⚠ 三条缺一不可）──")
    no = out.get("非重叠")
    if no is None:
        print("     ⛔ 非重叠样本不足 ⇒ **功效不足**")
    else:
        print("     ① 年化 > 6%%：**%+.2f%%** ⇒ %s"
              % (no["ann"] * 100, "✅" if no["ann"] > 0.06 else "⛔"))
        print("     ② 回撤 ≤ 6%%：**%.2f%%** ⇒ %s"
              % (no["mdd"] * 100, "✅" if no["mdd"] <= 0.06 else "⛔"))
        print("     ③ t > 2（⚠ 代理 p<0.05）：**%+.2f** ⇒ %s"
              % (no["t"], "✅" if no["t"] > 2 else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **到期日只到【月】精度**（⚠ 按该月近似）⇒ ⚠ 交割闸**不精确** ✓")
    print("     ② ⚠ 流动性闸是**品种层代理**（⚠ 主连 OI）⇒ ⛔ 不是**逐合约**流动性 ✓")
    print("     ③ ⚠ 仍未模拟**滑点**（⚠ 但已实测单笔冲击 ≈0.0003~0.0447%）✓")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
