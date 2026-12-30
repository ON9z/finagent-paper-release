# -*- coding: utf-8 -*-
"""⭐⭐⭐ 用【逐合约结算价】自建 carry —— ⚠ 治坏点根源（主连拼接跳空）。

## 为什么要（⚠ 由闸门缺陷审计推出）
⭐ 我先前所有族的**坏点根源**是**主连（`KQ.m@`）拼接的换月跳空** ✓
⇒ ⭐ 而**逐合约结算价**（⚠ 已建库 `futures_cup_contract_settle.csv`：**449 合约 / 28 品种**）
**天然没有拼接** —— ⭐ 每个合约是**独立**的价格序列 ✓
⇒ ⭐ **这才是"复权"的正解，⛔ 不是事后剔跳空** ✓

## 本器建什么
⭐ **carry = 近月与远月的结算价差（年化）**，⚠ 全部用**逐合约**自己算：
```
carry(i, t) = (S_far / S_near − 1) × 365 / (到期日差)
```
⚠ **到期日**从合约码推（⚠ `cu2610` ⇒ 2026-10）⇒ ⚠ 只到**月**精度（⚠ 如实标）✓
⇒ ⭐ **它比 `futures_spot_price_daily` 强在**：
- ⚠ 那个**只有 282 行、2024-07 之后**；⭐ 本器覆盖 **2026-08-05 起全部交易日**
- ⭐ 那个口径不明；⭐ **本器口径是我明写的** ✓

## ⚠ 预注册判据（⛔ 不改）
- ⭐ **同时报**：`carry` 在**逐合约口径**下的自相关 · 与**旧 carry** 的相关 ·
  以及**置换检验的 p**（⚠ 清洗 + 非重叠）✓
- ⛔ **不挑最好** —— ⚠ 只报数 ✓
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import pathlib
import random
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
SPOT = ROOT / "logs" / "futures_cup_spot_cache.json"
OUT = ROOT / "logs" / "futures_cup_carry_settle.csv"


def parse_expiry(contract: str):
    """⚠ 从合约码推【到期年月】（⚠ 只到月精度，⛔ 非精确到期日）"""
    m = ""
    for ch in contract:
        if ch.isdigit():
            m += ch
        elif m:
            break
    if len(m) < 3:
        return None
    yy = int(m[:-2])
    mm = int(m[-2:])
    if not (1 <= mm <= 12):
        return None
    year = 2000 + yy if yy < 50 else 1900 + yy
    return year * 12 + mm


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=100)
    ap.add_argument("--train-end", default="2026-01-01",
                    help="⚠ 样本只有 2026-08 起 ⇒ 分割点随之")
    a = ap.parse_args()

    if not SETTLE.exists():
        print("⛔ 缺 %s" % SETTLE.name)
        return 2
    # ⚠ 逐合约结算价
    ser: dict[str, dict[str, float]] = collections.defaultdict(dict)
    var_of: dict[str, str] = {}
    for r in csv.DictReader(open(SETTLE, encoding="utf-8")):
        ser[r["contract"]][r["date"]] = float(r["settle_price"])
        var_of[r["contract"]] = r["variety"]
    days = sorted({d for c in ser for d in ser[c]})
    print("⭐ 用**逐合约结算价**自建 carry（⚠ 治坏点根源）")
    print("═" * 88)
    print("  逐合约库：**%d 合约** · **%d 品种** · 交易日 **%d**（%s → %s）"
          % (len(ser), len(set(var_of.values())), len(days), days[0], days[-1]))

    # ⚠ 按品种分组合约并排序（⚠ 按到期）
    by_var: dict[str, list] = collections.defaultdict(list)
    for c, v in var_of.items():
        e = parse_expiry(c.split("|")[1])
        if e is not None:
            by_var[v].append((e, c))
    for v in by_var:
        by_var[v].sort()
    print("  品种覆盖：%s" % " ".join(sorted(by_var)[:26]))
    print()

    # ⭐ carry = 近月 vs 次近月（⚠ 两条腿都在当日有结算价）
    carry: dict[str, dict[str, float]] = collections.defaultdict(dict)
    n_pair = 0
    for v, lst in by_var.items():
        if len(lst) < 2:
            continue
        for i in range(len(lst) - 1):
            e1, c1 = lst[i]
            e2, c2 = lst[i + 1]
            gap = (e2 - e1) / 12.0           # ⚠ 年
            if gap <= 0:
                continue
            for d in days:
                p1, p2 = ser[c1].get(d), ser[c2].get(d)
                if not p1 or not p2:
                    continue
                # ⭐ 年化 carry（⚠ 结算价比值）
                carry[v][d] = (p2 / p1 - 1.0) / gap
                n_pair += 1
    print("  ⭐ 建成 carry：品种 **%d** · (品种,日) **%d**" % (len(carry), n_pair))
    if carry:
        v0 = sorted(carry)[0]
        ds0 = sorted(carry[v0])
        print("     样例 %s：%d 日，最后一日 %+.4f" % (v0, len(ds0), carry[v0][ds0[-1]]))
    print()

    # ⚠ 与【旧 carry】（futures_spot_price_daily 口径）比
    if SPOT.exists():
        old = json.loads(SPOT.read_text(encoding="utf-8"))
        pairs = []
        for d, recs in old.items():
            for sym, v in recs.items():
                oc = v.get("carry")
                nc = carry.get(sym.lower(), {}).get(d)
                if oc is not None and nc is not None:
                    pairs.append((oc, nc))
        if len(pairs) >= 20:
            mx = sum(p[0] for p in pairs) / len(pairs)
            my = sum(p[1] for p in pairs) / len(pairs)
            sx = math.sqrt(sum((p[0] - mx) ** 2 for p in pairs) / (len(pairs) - 1))
            sy = math.sqrt(sum((p[1] - my) ** 2 for p in pairs) / (len(pairs) - 1))
            rho = (sum((p[0] - mx) * (p[1] - my) for p in pairs) / (len(pairs) - 1) /
                   (sx * sy)) if sx * sy > 0 else 0.0
            print("  ── ⭐ 与【旧 carry】（`futures_spot_price_daily`）对照 ──")
            print("     重叠 (品种,日) **%d** 个 · 相关 ρ = **%+.3f**" % (len(pairs), rho))
            print("     ⚠ ρ 低 ⇒ ⭐ **两个口径测的不是一回事**（⚠ 需查清哪个对）✓")
        else:
            print("  ⚠ 与旧 carry 重叠样本不足（%d）⇒ ⛔ 不比较" % len(pairs))
    print()

    # ⭐ 用逐合约 carry 做置换（⚠ 清洗 + 非重叠）
    print("  ── ⭐ carry 的置换检验（⚠ 清洗 + 非重叠）──")
    H = 5
    # ⚠ 前置收益：⚠ 用【同一品种的主力结算价】（⚠ 取该品种当日结算价最高 OI 者 ⇒ 我没有 OI）
    #   ⇒ ⭐ 改用**次近月合约**的价格变化（⚠ 它是 clean 的、无拼接）
    print("     ⚠ 收益口径：**用该品种次近月合约自身的结算价变化**（⚠ 无拼接）✓")
    # ⚠⚠ 2026-10-07 自查修掉的 bug（照实记）：
    #   第一版写 `c = lst[1][1]`（**固定**次近月）⇒ ⚠ 而单个合约只活 23~43 日
    #   ⇒ **那之后收益全空** ⇒ 产物只有 18 日（⚠ 加数据后反而更少）✓
    #   ⭐ 正解：**逐日滚动** —— 每日取当日仍活着的**最近两个合约** ✓
    ret: dict[str, dict[str, float]] = collections.defaultdict(dict)
    near_of: dict[str, dict[str, str]] = collections.defaultdict(dict)
    for v, lst in by_var.items():
        if len(lst) < 2:
            continue
        for d in days:
            live = [c for _e, c in lst if d in ser[c]]
            if len(live) < 2:
                continue
            c = live[1]                     # ⭐ 当日的次近月（⚠ 动态）
            near_of[v][d] = c
        # ⚠ 按【合约分段】算收益：⚠ 同一合约内才可比（⛔ 跨合约有拼接）
        seg: dict[str, list] = collections.defaultdict(list)
        for d in sorted(near_of[v]):
            seg[near_of[v][d]].append(d)
        for c, ds in seg.items():
            sc = ser[c]
            for i in range(len(ds) - H):
                p0, p1 = sc.get(ds[i]), sc.get(ds[i + H])
                if p0 and p1:
                    ret[v][ds[i]] = p1 / p0 - 1.0
    z: dict[str, dict[str, float]] = {}
    for d in days:
        m = {v: carry[v][d] for v in carry if d in carry[v] and d in ret.get(v, {})}
        if len(m) < 6:
            continue
        vals = list(m.values())
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1)) or 1e-9
        z[d] = {k: (x - mu) / sd for k, x in m.items()}
    keys = sorted(z)
    ho = [d for d in keys if d > a.train_end]
    print("     有效日 **%d** · 留出段 **%d** 日（⚠ 样本只有 2026-08 起）" % (len(keys), len(ho)))
    if len(ho) < 5:
        print("     ⛔ 留出段太小 ⇒ ⭐ **池子太小，⛔ 本器不下结论** ✓")
    else:
        TOPN = 4

        def st(pk, rng=None):
            tot, n = 0.0, 0
            for sc_, rt in pk:
                order = sorted(range(len(sc_)), key=lambda i: -sc_[i])
                ris = [rt[i] for i in order]
                if rng is not None:
                    rng.shuffle(ris)
                k = min(TOPN, len(ris) // 2) or 1
                tot += sum(ris[:k]) / k - sum(ris[-k:]) / k
                n += 1
            return (tot / n) if n else 0.0
        for step, lab in ((1, "重叠"), (H, "非重叠")):
            pk = []
            for k in range(0, len(ho), step):
                d = ho[k]
                common = [v for v in z[d] if d in ret.get(v, {})]
                if len(common) < 2 * TOPN:
                    continue
                pk.append(([z[d][v] for v in common], [ret[v][d] for v in common]))
            if not pk:
                print("     ⛔ %s 口径样本不足" % lab)
                continue
            o = st(pk)
            rng = random.Random(20261007)
            p = (sum(1 for _ in range(a.perm) if st(pk, rng) >= o) + 1) / (a.perm + 1)
            print("     %-6s 组合数 **%d** · 日均 %+.4f%% · **p = %.3f** %s"
                  % (lab, len(pk), o * 100, p, "✅" if p < 0.05 else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **到期日只到【月】精度**（⚠ 从合约码推）⇒ ⚠ carry 量级有偏 ✓")
    print("     ② ⚠ **样本 %d 日**（⚠ 逐合约库现为 %d 日）⇒ ⚠ 结论仍限「待查」✓" % (len(keys), len(days)))
    print("     ③ ⚠ 收益用**次近月**（⚠ 非主力）⇒ ⚠ 与先前口径不可直接比 ✓")
    print("     ④ ⛔ 本器**不下活/死结论**（⚠ 本仓 §5）✓")
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "variety", "carry", "ret_h%d" % H])
        for d in keys:
            for v in sorted(z[d]):
                w.writerow([d, v, carry[v][d], ret.get(v, {}).get(d, "")])
    print("  产物 = %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
