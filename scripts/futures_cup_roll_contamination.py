# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 检验 `日内反转 H=1` 是否被【主连拼接跳空】污染 —— ⚠ 最关键的证伪测试。

## 为什么（⚠ 这是唯一能证伪我那个候选的办法）
⭐ 我的候选：**日内反转 H=1 · 杠杆 0.770× · 年化 +9.46% · 回撤 6.00% · IR +1.05** ✓
⚠ **但它建在【主连（`KQ.m@`）】上** ⇒ ⭐ **主连在换月日有【拼接跳空】** ✓
⭐⭐ **而这是致命的怀疑**：
> ⭐ **换月跳空会造出"假的日内大波动"** ⇒
> ⭐ **而我的策略恰恰押"日内极值反转"** ⇒ ⛔ **跳空可能【在造】这个信号** ✓

## ⚠ 我建的逐合约库**能精确标出换月日**（⚠ 其他人都做不到）
⭐ `futures_cup_contract_settle.csv`：**1012+ 合约** ⇒
⭐ **每个品种每日"活着的合约集合"变化 ⇒ 换月日可知** ✓

## ⚠ 三个口径（⚠ 全报，⛔ 不挑）
| 口径 | 定义 |
|---|---|
| **A 全部** | ⚠ 现行（⚠ 含换月日） |
| **B 剔换月** | ⭐ 剔掉**该品种换月日**（⚠ ±1 日） |
| **C 剔跳空** | ⭐ 剔掉 `\|open/前收 − 1\| > 3%` 的行（⚠ 疑似跳空） |

## ⚠ 预注册判据（⛔ 不改）
⭐ **若 B/C 下 IR 仍 ≥0.8 ⇒ 信号不是跳空造的** ✓
⭐ **若 B/C 下 IR 塌掉 ⇒ ⛔ 判【跳空造出来的】，候选作废** ✓
"""
from __future__ import annotations

import argparse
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
VOLWIN = 60
TOPN = 8
TRAIN_END = "2025-01-01"
BUDGET_DD = 0.06


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--all-syms", action="store_true",
                    help="⭐ 用全部品种（⚠ 默认只用逐合约库覆盖的 28 个）")
    a = ap.parse_args()
    ARGS = a

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}

    # ⭐ 逐个合约的【活合约集合】⇒ 换月日
    ser: dict[str, dict] = collections.defaultdict(dict)
    var: dict[str, str] = {}
    if SETTLE.exists():
        for r in csv.DictReader(open(SETTLE, encoding="utf-8")):
            ser[r["contract"]][r["date"]] = float(r["settle_price"])
            var[r["contract"]] = r["variety"].lower()
    live: dict[str, dict[str, set]] = collections.defaultdict(lambda: collections.defaultdict(set))
    for c, dates in ser.items():
        v = var[c]
        for d in dates:
            live[v][d].add(c)
    roll_days: dict[str, set] = collections.defaultdict(set)
    for v, dd in live.items():
        ds = sorted(dd)
        for i in range(1, len(ds)):
            if dd[ds[i]] != dd[ds[i - 1]]:
                roll_days[v].add(ds[i])
                roll_days[v].add(ds[i - 1])       # ⚠ ±1 日
    print("⭐⭐ 检验 `日内反转 H=1` 是否被【主连拼接跳空】污染")
    print("═" * 100)
    print("  ⭐ 逐合约库：**%d 合约** · **%d 品种**" % (len(ser), len(live)))
    n_roll = sum(len(s) for s in roll_days.values())
    print("  ⭐ 标出的**换月日**（⚠ 含 ±1 日）：**%d** 个 (品种,日)" % n_roll)
    if roll_days:
        ex = sorted(roll_days)[:3]
        for v in ex:
            print("     %-6s %d 个换月日（⚠ 例：%s）"
                  % (v, len(roll_days[v]), " ".join(sorted(roll_days[v])[:3])))

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0:
            continue
        if not ARGS.all_syms and sym.lower() not in live:
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("  价格品种 **%d** · 交易日 **%d**" % (len(S), len(days)))

    def fwd(sym, d):
        i = idx.get(sym, {}).get(d)
        if i is None or i + 1 >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + 1][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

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

    def build(mode: str):
        """⚠ mode: A=全部 · B=剔换月 · C=剔跳空"""
        per = []
        n_ex_roll = n_ex_gap = 0
        for d in days:
            if d <= TRAIN_END:
                continue
            sig = {}
            for sym, s in S.items():
                i = idx[sym].get(d)
                if i is None or i < 1:
                    continue
                op, cl = s[i][1], s[i][4]
                pc = s[i - 1][4]
                if not op or op <= 0 or not pc:
                    continue
                if mode == "B" and d in roll_days.get(sym, set()):
                    n_ex_roll += 1
                    continue
                if mode == "C" and abs(op / pc - 1.0) > 0.03:
                    n_ex_gap += 1
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                sig[sym] = -it
            if len(sig) < 2 * TOPN:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {}
            for s in order[:TOPN]:
                vv = vol(s, d)
                if vv:
                    w[s] = min(3.0, (0.06 / ANN) / vv)
            for s in order[-TOPN:]:
                vv = vol(s, d)
                if vv:
                    w[s] = -min(3.0, (0.06 / ANN) / vv)
            if not w:
                continue
            g0 = sum(abs(x) for x in w.values()) or 1.0
            w = {s: x / g0 for s, x in w.items()}
            rl = sum(w[s] * r for s in w if (r := fwd(s, d)) is not None)
            per.append((d, rl, sum(abs(x) for x in w.values())))
        return per, n_ex_roll, n_ex_gap

    def stat(per, scale):
        vals = [g * scale - t * 2 * FEE_BPS / 10000.0 for _d, g, t in per]
        if len(vals) < 30:
            return None
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": mdd,
                "ann": nav ** (250.0 / len(vals)) - 1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0, "n": len(vals)}

    print()
    print("  ── ⭐ 三口径对照（⚠ 杠杆=1，⚠ 供比 IR）──")
    print("  %-14s %7s %11s %11s %10s %9s %8s %9s"
          % ("口径", "观测", "年化", "年化波动", "回撤", "**IR**", "t", "剔除数"))
    print("  " + "─" * 88)
    out = {}
    for mode, lab in (("A", "A 全部"), ("B", "B 剔换月"), ("C", "C 剔跳空")):
        per, ne_r, ne_g = build(mode)
        r = stat(per, 1.0)
        if r is None:
            print("  %-14s ⛔ 样本不足" % lab)
            continue
        out[mode] = (per, r)
        print("  %-14s %7d %10.2f%% %10.2f%% %9.2f%% %+8.2f %+7.2f %9s"
              % (lab, r["n"], r["ann"] * 100, r["sd"] * ANN * 100, r["mdd"] * 100,
                 r["ir"], r["t"], "换月%d/跳空%d" % (ne_r, ne_g) if mode != "A" else "—"))

    print()
    print("  ── ⭐⭐ 按【回撤=6%】定杠杆后的三口径（⚠ 与政策对照）──")
    print("  %-14s %8s %11s %11s %10s %9s %8s"
          % ("口径", "杠杆", "年化", "年化波动", "回撤", "**IR**", "过?"))
    print("  " + "─" * 80)
    for mode, lab in (("A", "A 全部"), ("B", "B 剔换月"), ("C", "C 剔跳空")):
        if mode not in out:
            continue
        per, _r = out[mode]
        lo_, hi_ = 0.0, 3.0
        for _ in range(60):
            mid = (lo_ + hi_) / 2
            s = stat(per, mid)
            if s and s["mdd"] < BUDGET_DD:
                lo_ = mid
            else:
                hi_ = mid
        s = stat(per, lo_)
        ok = s["ir"] >= 0.8 and s["mdd"] <= BUDGET_DD + 1e-9 and s["ann"] > 0.06
        print("  %-14s %7.3f× %10.2f%% %10.2f%% %9.2f%% %+8.2f %7s"
              % (lab, lo_, s["ann"] * 100, s["sd"] * ANN * 100, s["mdd"] * 100,
                 s["ir"], "⭐过" if ok else "⛔"))

    print()
    print("  ── ⭐⭐⭐ 判定（⚠ 预注册）──")
    a_ir = out.get("A", (None, {}))[1].get("ir") if "A" in out else None
    b_ir = out.get("B", (None, {}))[1].get("ir") if "B" in out else None
    c_ir = out.get("C", (None, {}))[1].get("ir") if "C" in out else None
    print("     IR：A(全部) **%s** · B(剔换月) **%s** · C(剔跳空) **%s**"
          % ("%.2f" % a_ir if a_ir is not None else "—",
             "%.2f" % b_ir if b_ir is not None else "—",
             "%.2f" % c_ir if c_ir is not None else "—"))
    if b_ir is not None and c_ir is not None:
        if b_ir >= 0.8 and c_ir >= 0.8:
            print("     ⭐⭐ **B/C 下 IR 仍 ≥0.8 ⇒ 信号【不是】跳空造的** ✓")
        elif b_ir < 0.5 or c_ir < 0.5:
            print("     ⛔⛔ **B 或 C 下 IR 塌掉 ⇒ 信号【是跳空造的】⇒ 候选作废** ✓")
        else:
            print("     ⚠ **部分保留 ⇒ 跳空贡献了一部分但非全部** ⇒ ⚠ 待查")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **换月日是从【结算价库的活合约集合】推的**（⚠ 非官方公告）")
    print("     ② ⚠ 口径 C 用 **3% 阈值**判跳空（⚠ 是我定的）")
    print("     ③ ⚠ 三口径的**观测数不同** ⇒ ⚠ IR 不完全可比（⚠ 已报 n）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
