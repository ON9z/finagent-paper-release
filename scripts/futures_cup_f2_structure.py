# -*- coding: utf-8 -*-
"""⭐⭐ F2 组合回撤的结构诊断 —— ⚠ 回撤到底来自"扎堆"还是"分散不足"？

## 为什么做这一件（⚠ 由「费率订正」推出）
实测：**F2 单笔在中位费率下 t=+3.02（仍显著）**，⛔ 但**组合回撤 17~22%**。
⭐ 而回撤**不随分散度下降**（N=5/10/20/40 ⇒ 17.07/22.33/17.64/16.97%）
⇒ ⭐ 所以它**不是"持仓太少"**，而是**别的原因** ✓
⚠ 本器要区分三种成因（⚠ 处置完全不同）：
- **① 扎堆**：信号在普跌期**成群出现** ⇒ 应加**信号密度闸**（⚠ 当日信号多 ⇒ 不加仓）
- **② 单品种尾部**：少数品种的巨亏拖累 ⇒ 应加**单品种止损/权重上限**
- **③ 整体 β**：普跌时**所有仓一起亏** ⇒ 应加**市场状态闸**（⚠ 已有 `regime` 想法）
"""
from __future__ import annotations

import collections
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


def main() -> int:
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        import csv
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
    idx = {s: {x[0]: i for i, x in enumerate(v)} for s, v in S.items()}
    days = sorted({d for v in S.values() for d, _c in v})

    # ── ① 信号：close < 前 5 日最低 ⇒ 次日开盘买 ──
    sig: dict[str, set] = collections.defaultdict(set)      # entry_date -> {sym}
    for sym, s in S.items():
        for i in range(6, len(s) - 1):
            if s[i][0] in gaps.get(sym, set()):
                continue
            lows5 = min(c for _d, c in s[i - 5:i])
            if lows5 and s[i][1] < lows5:
                sig[s[i + 1][0]].add(sym)
    counts = {d: len(v) for d, v in sig.items()}
    print("⭐ F2 组合回撤的结构诊断（⚠ 只读）")
    print("═" * 78)
    print("  品种 %d · 交易日 %d · 有信号的日 %d" % (len(S), len(days), len(counts)))
    if counts:
        cs = sorted(counts.values())
        print("  每日信号数：最小 %d · 25%% %d · **中位 %d** · 75%% %d · 90%% %d · 最大 %d"
              % (cs[0], cs[len(cs) // 4], cs[len(cs) // 2], cs[3 * len(cs) // 4],
                 cs[int(0.9 * (len(cs) - 1))], cs[-1]))
    print()

    # ── ② 市场状态（全品种等权日收益）──
    mkt: dict[str, list] = collections.defaultdict(list)
    for sym, s in S.items():
        for i in range(len(s) - 1):
            if s[i][1]:
                mkt[s[i + 1][0]].append(s[i + 1][1] / s[i][1] - 1.0)
    mktr = {d: sum(v) / len(v) for d, v in mkt.items() if len(v) >= 10}

    # ── ③ 分桶：按"当日信号数"分位，看各桶的后续收益 ──
    print("  ⭐ **按当日信号数分桶**（⚠ 看扎堆日是不是更差）：")
    print("     %-12s %10s %12s %12s" % ("信号数桶", "样本日", "次日组合收益", "市场收益"))
    print("     " + "─" * 52)
    buck = collections.defaultdict(list)
    for d, syms in sig.items():
        n = len(syms)
        b = "少(1-2)" if n <= 2 else ("中(3-5)" if n <= 5 else
                                      ("多(6-10)" if n <= 10 else "极多(>10)"))
        rs = []
        for sym in syms:
            i = idx[sym].get(d)
            if i is None or i + 1 >= len(S[sym]):
                continue
            rs.append(S[sym][i + 1][1] / S[sym][i][1] - 1.0)
        if rs:
            buck[b].append((sum(rs) / len(rs), mktr.get(d, 0.0)))
    order = ["少(1-2)", "中(3-5)", "多(6-10)", "极多(>10)"]
    for b in order:
        v = buck.get(b, [])
        if not v:
            continue
        pr = sum(x for x, _m in v) / len(v) * 100
        mr = sum(m for _x, m in v) / len(v) * 100
        print("     %-12s %10d %11.3f%% %11.3f%%" % (b, len(v), pr, mr))
    print()
    print("  ⭐ 判据（⚠ 预先写清）：若「极多」桶的收益**明显低于**「少」桶 ⇒")
    print("     ⭐ **扎堆是病根** ⇒ 该加**信号密度闸** ✓")
    print("     ⚠ 若各桶差不多 ⇒ ⛔ 扎堆不是病根 ⇒ 该查**单品种尾部**或**整体 β** ✓")
    print()

    # ── ④ 单品种尾部：最差品种贡献 ──
    print("  ⭐ **单品种贡献**（⚠ 最差的 8 个品种，按累计贡献）：")
    contrib = []
    for sym, s in S.items():
        tot, n = 0.0, 0
        for d in sig:
            if sym not in sig[d]:
                continue
            i = idx[sym].get(d)
            if i is None or i + 1 >= len(s):
                continue
            tot += s[i + 1][1] / s[i][1] - 1.0
            n += 1
        if n >= 20:
            contrib.append((tot, sym, n))
    contrib.sort()
    for tot, sym, n in contrib[:8]:
        print("     %-8s 累计 %+8.2f%%（%d 笔）" % (sym, tot * 100, n))
    print("     …")
    for tot, sym, n in contrib[-4:]:
        print("     %-8s 累计 %+8.2f%%（%d 笔）" % (sym, tot * 100, n))
    print()
    worst = contrib[:8]
    allt = sum(t for t, _s, _n in contrib)
    print("     ⭐ 最差 8 个品种合计 **%+.2f%%** · 全体合计 %+.2f%% ⇒ 占比 **%.1f%%**"
          % (sum(t for t, _s, _n in worst) * 100, allt * 100,
             100.0 * sum(t for t, _s, _n in worst) / allt if allt else 0.0))
    print("     ⚠ 若该占比极高（>200%%）⇒ ⭐ **少数品种的尾部是病根** ⇒ 该加单品种止损 ✓")
    print()

    # ── ⑤ ⭐⭐ 决定性判据：训练段选"毒品种"，留出段验（⚠ 防选择偏差）
    print("  ══ ⭐⭐ 防选择偏差：**训练段选毒品种，留出段验** ══")
    print("     ⚠ 起因：全历史看 `lh` 累计 −74.43%、`fb` +76.87% —— 但那可能是**事后挑的**")
    print("     ⭐ 判据（⚠ 预先写清）：若「训练段最差 K 个」在**留出段也差** ⇒ 真毒品种；")
    print("        ⚠ 若留出段回升 ⇒ ⛔ **是选择偏差** ⇒ 该路作废 ✓")
    CUT = "2024-06-30"
    tr: dict[str, float] = collections.defaultdict(float)
    ho: dict[str, float] = collections.defaultdict(float)
    ntr: dict[str, int] = collections.defaultdict(int)
    for sym, s in S.items():
        for d, syms in sig.items():
            if sym not in syms:
                continue
            i = idx[sym].get(d)
            if i is None or i + 1 >= len(s):
                continue
            r = s[i + 1][1] / s[i][1] - 1.0
            if d <= CUT:
                tr[sym] += r
                ntr[sym] += 1
            else:
                ho[sym] += r
    elig = [k for k in tr if ntr[k] >= 30]
    worst = sorted(elig, key=lambda k: tr[k])[:8]
    allh = sum(ho[k] for k in elig)
    wh = sum(ho[k] for k in worst)
    print("     训练段最差 8 个：%s" % " ".join(worst))
    print("     它们训练段累计 **%+.2f%%**" % (sum(tr[k] for k in worst) * 100))
    print("     ⭐ 它们**留出段**累计 **%+.2f%%**（全会话 %+.2f%%）⇒ 占留出段 **%.1f%%**"
          % (wh * 100, allh * 100, 100.0 * wh / allh if allh else 0.0))
    print("     ⚠ 读法：占比**负且绝对值大** ⇒ 它们在留出段**仍拖累** ⇒ 真毒品种 ✓")
    print("       占比**正**或接近 0 ⇒ ⛔ **训练段的差是选择偏差** ⇒ 该路作废 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
