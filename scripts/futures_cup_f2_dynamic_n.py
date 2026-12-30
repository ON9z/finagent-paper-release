# -*- coding: utf-8 -*-
"""⭐⭐ F2 组合【动态 N】：波动高时少持 —— ⚠ 严格守纪律（⛔ 不扫参挑优）。

## 为什么只测这一个形状（⚠ 由否证推出来）
实测链条：
1. ⭐ F2 **单笔**在实测中位费率下 t=**+3.02**（仍显著）✓
2. ⛔ **回撤不随固定 N 下降**（N=5/10/20/40 ⇒ 17.07/22.33/17.64/16.97% = 高原）✓
3. ⛔ 回撤**不来自扎堆**（各信号密度桶收益相近）· ⛔ 滚动剔除也压不下去 ✓
⇒ ⭐ 剩下唯一没试的：**让 N 随波动变**（⚠ "固定 N"是高原，但"随波动变"是另一回事）✓

## ⚠⚠ 纪律（⭐ 我上一轮刚犯过，本轮先立）
1. ⭐ **判据与参数写死在这里，⛔ 跑完不改**（⛔ 不扫参、不挑最优）
2. ⭐ **只测这一个形状**（⚠ 若失败 ⇒ 如实否证，⛔ 不换参数再试一遍）
3. ⚠ 理由：上一轮我扫了 4 组参数挑最好，**那就是在留出段过拟合** ✓

## 写死的规则（⚠ 单一、先验、不调参）
- `volmul` = 近 **20 日**市场波动 ÷ 过去 **250 日**市场波动的**中位**
- ⭐ `volmul > 1.5` ⇒ **N = 5**（⚠ 高波动 ⇒ 少持）｜否则 **N = 10**
- ⚠ 其余一切不变（同一信号、同一持有 3 日、同一成本 0.70 bps/边）
- **对照** = 固定 N=10（⚠ 即 Calmar **0.21** 那个）✓

## ⭐ 预注册判据（⛔ 跑完不改）
**Calmar 从 0.21 提到 ≥ 2.0** 才算成功（⇒ 6% 预算内年化 ≈8%+）✓
"""
from __future__ import annotations

import collections
import csv
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_denylist.csv")
GAPS = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_gap_flags.csv")
FEE_MED = 0.70
VOLMUL_HI = 1.5          # ⚠ 写死，⛔ 不扫
N_HI, N_LO = 10, 5       # ⚠ 写死，⛔ 不扫


def main() -> int:
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>='2021-01-01' "
        "ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S[sym].append((d, cl))
    days = sorted({d for v in S.values() for d, _c in v})

    # 市场日收益
    mkt: dict[str, float] = {}
    acc: dict[str, list] = collections.defaultdict(list)
    for sym, s in S.items():
        for i in range(len(s) - 1):
            if s[i][1]:
                acc[s[i + 1][0]].append(s[i + 1][1] / s[i][1] - 1.0)
    for d, v in acc.items():
        if len(v) >= 10:
            mkt[d] = sum(v) / len(v)
    mk = [mkt.get(d, 0.0) for d in days]

    def volmul(k: int) -> float:
        """⚠ 只用 k 之前的数据（⛔ 无前视）"""
        if k < 260:
            return 1.0
        r20 = mk[k - 20:k]
        m20 = sum(r20) / len(r20)
        s20 = math.sqrt(sum((x - m20) ** 2 for x in r20) / max(len(r20) - 1, 1))
        hist = []
        for j in range(max(0, k - 250), k - 20, 20):
            seg = mk[j:j + 20]
            if len(seg) < 10:
                continue
            mm = sum(seg) / len(seg)
            hist.append(math.sqrt(sum((x - mm) ** 2 for x in seg) / (len(seg) - 1)))
        if not hist:
            return 1.0
        med = sorted(hist)[len(hist) // 2]
        return s20 / med if med > 0 else 1.0

    # 信号
    trade: dict[tuple, float] = {}
    entries: dict[str, set] = collections.defaultdict(set)
    for sym, s in S.items():
        for i in range(6, len(s) - 2):
            if s[i][0] in gaps.get(sym, set()):
                continue
            lows5 = min(c for _d, c in s[i - 5:i])
            if lows5 and s[i][1] < lows5:
                r = s[i + 2][1] / s[i + 1][1] - 1.0
                trade[(sym, s[i + 1][0])] = r
                entries[s[i + 1][0]].add(sym)

    def run(dynamic: bool) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        held: dict[str, int] = {}
        n_hi_days = 0
        for k, d in enumerate(days):
            nmax = N_HI
            if dynamic and volmul(k) > VOLMUL_HI:
                nmax = N_LO
                n_hi_days += 1
            for s in sorted(entries.get(d, ())):
                if len(held) < nmax:
                    held[s] = 3
            w = 1.0 / nmax
            pnl = 0.0
            for s in list(held):
                r = trade.get((s, d))
                if r is not None:
                    pnl += w * r
            n_open = len([s for s in entries.get(d, ()) if s in held])
            cost = (n_open * 2 * FEE_MED / 10000.0) * w
            dr.append(pnl - cost)
            nav *= (1.0 + pnl - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
            for s in list(held):
                held[s] -= 1
                if held[s] <= 0:
                    del held[s]
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
                "lo_days": n_hi_days}

    base = run(False)
    dyn = run(True)
    print("⭐ F2 + 动态 N（⚠ 严格守纪律：判据写死，⛔ 不扫参）")
    print("═" * 78)
    print("  写死的规则：`volmul = 近20日市场波动 ÷ 过去250日波动中位`；")
    print("              **volmul > %.1f ⇒ N=%d，否则 N=%d**" % (VOLMUL_HI, N_LO, N_HI))
    print("  信号点 %d · 交易日 %d · 成本 %.2f bps/边（⚠ 实测中位）"
          % (len(trade), len(days), FEE_MED))
    print()
    print("  %-22s %10s %10s %9s %8s %10s" % ("判据", "年化", "最大回撤", "Calmar", "t", "低N天数"))
    print("  " + "─" * 72)
    for lab, r in (("固定 N=%d（对照）" % N_HI, base), ("⭐ 动态 N", dyn)):
        print("  %-22s %+9.2f%% %9.2f%% %+8.2f %+7.2f %10d"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"], r["lo_days"]))
    print()
    print("  ⭐ 预注册判据：Calmar **0.21 → ≥2.0**")
    print("     实测：**%.2f → %.2f** ⇒ %s"
          % (base["calmar"], dyn["calmar"],
             "✅ **达标**" if dyn["calmar"] >= 2.0 else
             ("⚠ 有改善但未达标" if dyn["calmar"] > base["calmar"] +
              1e-9 else "⛔ **未改善 / 更差**")))
    k = 0.06 / dyn["maxdd"] if dyn["maxdd"] > 0 else 0.0
    print("     ⭐ 缩到 6%% 回撤预算后年化 ≈ **%+.2f%%**" % (dyn["ann"] * k * 100))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⭐ **判据与参数全部写死**（⚠ 阈值 1.5、N=5/10 都是先验的，⛔ 未扫）✓")
    print("     ② ⚠ 入场用次日**收盘**（⚠ 上游脚本用开盘）⇒ 与其他 F2 脚本同口径 ✓")
    print("     ③ ⚠ 未含冲击成本（⚠ 已另测 ≈0.0003~0.0447%）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
