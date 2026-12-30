# -*- coding: utf-8 -*-
"""⭐⭐⭐ 日内反转【板块层 + 组合信号】—— ⚠ 降噪的两个标准手段。

## 为什么做这一件（⚠ 由前面 9 项精炼全败推出）
⭐ `intraday_rev` 在**单品种层**处处"方向一致但 p 过不去"（⚠ 9 项精炼 0 过）✓
⚠ 而**降噪有两条标准路**，⭐ **我都没试过**：
| # | 手段 | 为什么降噪 |
|---|---|---|
| **1** | ⭐ **板块层聚合**（⚠ 同板块品种取平均） | ⚠ 单品种噪声**互相抵消** ⇒ ⭐ 信噪比↑ |
| **2** | ⭐ **板块横截面**（⚠ 板块间排序而非品种间） | ⚠ 降维（⚠ 13 个板块 vs 87 品种）⇒ ⚠ 更稳 |

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **板块**：用我已建的 `futures_cup_sector_map.py`（⚠ 88 品种 → 13+2 板块）✓
- ⭐ **信号 A（板块层择时）**：`−Σ(板块内品种日内收益)` ⇒ ⚠ 做多/做空**整个板块**
- ⭐ **信号 B（板块横截面）**：`−板块日内收益` 排序 ⇒ ⚠ 多前 N 板块、空后 N 板块
- ⭐ **持有 H=1**（⚠ 拆分的意义在短周期）
- ⭐ **成本**：⚠ 换手 × 双边 × 实测费率 0.70 bps ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **非重叠 `p<0.05`** 且 **年化 >6%** 且 **回撤 ≤6%** ⇒ ⚠ 三条缺一不可 ✓
"""
from __future__ import annotations

import argparse
import collections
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
SEC_SRC = ROOT / "logs" / "futures_cup_sectors.csv"
FEE_BPS = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=300)
    ap.add_argument("--train-end", default="2025-01-01")
    ap.add_argument("--topn", type=int, default=3)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    sec: dict[str, str] = {}
    # ⚠⚠ 2026-10-08 自查修掉的两个错（照实）：
    #   ① 文件名写错：真名是 `futures_cup_sectors.csv`（⛔ 不是 `_sector_map`）✓
    #   ② 我没按【列名】取，而按**位置** ⇒ ⚠ 拿到 `exchange` 当板块 ⇒ 结果全空 ✓
    #   ⭐ 正解：**按列名** `symbol` / `sectors`（⚠ `sectors` 用 `|` 分隔，取第一段）✓
    if SEC_SRC.exists():
        import csv
        for r in csv.DictReader(open(SEC_SRC, encoding="utf-8")):
            sym = str(r.get("symbol", "")).strip().lower()
            sc = str(r.get("sectors", "")).strip()
            if sym and sc:
                sec[sym] = sc.split("|")[0].strip()
    print("⭐ 日内反转【板块层 + 板块横截面】（⚠ 降噪）")
    print("═" * 96)
    print("  板块表：**%d** 个品种有板块" % len(sec))
    if sec:
        cnt = collections.Counter(sec.values())
        print("  板块分布：%s" % " · ".join("%s(%d)" % (k, v)
                                            for k, v in cnt.most_common(8)))

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, cl in rows:
        if cl is not None and op is not None and op > 0 and sym.lower() not in deny:
            S.setdefault(sym.lower(), []).append((d, op, cl))
    days = sorted({d for s in S.values() for d, _o, _c in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("  品种 **%d** · 交易日 **%d**（%s → %s）" % (len(S), len(days),
                                                      days[0], days[-1]))

    def fwd(sym, d):
        i = idx.get(sym, {}).get(d)
        if i is None or i + 1 >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][2], S[sym][i + 1][2]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    # ⭐ 逐日逐板块的日内收益（⚠ 板块内等权平均）
    sec_intra: dict[str, dict[str, float]] = collections.defaultdict(dict)
    sec_fwd: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, s in S.items():
        b = sec.get(sym)
        if b is None:
            continue
        for i in range(1, len(s)):
            d, op, cl = s[i]
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            r = fwd(sym, d)
            if r is None:
                continue
            sec_intra[b].setdefault(d, 0.0)
            sec_fwd[b].setdefault(d, 0.0)
    acc_i: dict[str, dict[str, list]] = collections.defaultdict(lambda: collections.defaultdict(list))
    acc_f: dict[str, dict[str, list]] = collections.defaultdict(lambda: collections.defaultdict(list))
    for sym, s in S.items():
        b = sec.get(sym)
        if b is None:
            continue
        for i in range(1, len(s)):
            d, op, cl = s[i]
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            r = fwd(sym, d)
            if r is None:
                continue
            acc_i[b][d].append(it)
            acc_f[b][d].append(r)
    for b in acc_i:
        for d, v in acc_i[b].items():
            sec_intra[b][d] = sum(v) / len(v)
            sec_fwd[b][d] = sum(acc_f[b][d]) / len(acc_f[b][d])
    print("  可用板块 **%d**" % len(sec_intra))

    def zs(m):
        if len(m) < 5:
            return {}
        v = list(m.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        return {k: (x - mu) / sd for k, x in m.items()}

    def run(mode: str):
        """⭐ A=板块层择时（⚠ 空/多整个板块）· B=板块横截面（⚠ 多前N空后N）"""
        vals, dates = [], []
        for d in days:
            m = {b: sec_intra[b][d] for b in sec_intra if d in sec_intra[b]}
            if len(m) < 5:
                continue
            if mode == "A":
                # ⭐ 板块层择时：⚠ 昨日日内涨 ⇒ 今日空该板块
                pos = {b: -1.0 if v > 0 else 1.0 for b, v in m.items()}
                rs = [pos[b] * sec_fwd[b][d] for b in m if d in sec_fwd.get(b, {})]
                if not rs:
                    continue
                gross = sum(rs) / len(rs)
                cost = 2 * FEE_BPS / 10000.0
            else:
                z = zs({b: -v for b, v in m.items()})
                if len(z) < 2 * a.topn:
                    continue
                order = sorted(z, key=lambda b: -z[b])
                lo_, sh_ = order[:a.topn], order[-a.topn:]
                rl = [sec_fwd[b][d] for b in lo_ if d in sec_fwd.get(b, {})]
                rs_ = [sec_fwd[b][d] for b in sh_ if d in sec_fwd.get(b, {})]
                if not rl or not rs_:
                    continue
                gross = sum(rl) / len(rl) - sum(rs_) / len(rs_)
                cost = 2 * 2 * FEE_BPS / 10000.0
            vals.append(gross - cost)
            dates.append(d)
        return vals, dates

    print()
    print("  ── ⭐ 两种构造（⚠ 全报）──")
    print("  %-22s %8s %12s %11s %11s %9s %9s"
          % ("构造", "观测", "日均(净)", "年化", "最大回撤", "t", "p"))
    print("  " + "─" * 84)
    rng = random.Random(20261007)
    res = {}
    for mode, lab in (("A", "板块层择时"), ("B", "板块横截面")):
        v, dt_ = run(mode)
        if len(v) < 60:
            print("  %-22s ⛔ 样本不足（%d）" % (lab, len(v)))
            continue
        k0 = next((k for k, d in enumerate(dt_) if d > a.train_end), len(dt_))
        vv = v[k0:]
        if len(vv) < 30:
            print("  %-22s ⛔ 留出不足" % lab)
            continue
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vv:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / len(vv)) - 1.0
        null = []
        for _ in range(a.perm):
            sg = [1.0 if rng.random() < 0.5 else -1.0 for _ in vv]
            null.append(sum(s * abs(x) for s, x in zip(sg, vv)) / len(vv))
        p = (sum(1 for x in null if x >= mu) + 1) / (a.perm + 1)
        res[mode] = {"mu": mu, "ann": ann, "mdd": mdd, "p": p, "n": len(vv),
                     "t": mu / (sd / math.sqrt(len(vv))) if sd > 0 else 0.0}
        print("  %-22s %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (lab, len(vv), mu * 100, ann * 100, mdd * 100, res[mode]["t"], p,
                 "✅" if p < 0.05 else "⛔"))

    print()
    print("  ── ⭐⭐ 判据（⚠ 三条缺一不可）──")
    ok = [k for k, r in res.items()
          if r["p"] < 0.05 and r["mdd"] <= 0.06 and r["ann"] > 0.06]
    print("     通过：**%s**" % (ok if ok else "⛔ 无"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **板块表来源**：`futures_cup_sector_map.csv`（⚠ 若列名不符则板块为空）")
    print("     ② ⚠ 板块收益是**等权平均**（⚠ 未按流动性加权）")
    print("     ③ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
