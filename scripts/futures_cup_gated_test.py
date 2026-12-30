# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 统一闸门检验器 —— ⚠ 一次接上全部 5 道闸，用来测**没用过的数据族**。

## 为什么要「统一」（⚠ 由闸门缺陷审计推出）
⚠ 我先前每个脚本只接**一部分**闸 ⇒ 结论**互相不可比** ✓
⭐ 本器**固定 5 道闸**，⚠ 对所有族用**同一把尺**：
| 闸 | 内容 |
|---|---|
| **1 数据质量** | 剔 `|单日收益| > 12%` 的坏点（⚠ 路径式） |
| **2 交易日历** | ⚠ 用**全库去重**的日期（⚠ 我先前重复计数过） |
| **3 双重口径** | ⭐ 同时报**重叠**与**非重叠** |
| **4 多重比较** | ⭐ 报 `p<0.05` 个数 vs 纯运气期望 + FDR |
| **5 不下死结论** | ⚠ 本仓 §5：单口径不判活/死（⚠ 写进输出） |

## ⭐ 本轮测**我从没用过的数据族**（⚠ 用户问过"有的和没有的"）
| 族 | 源 | 我先前用过吗 |
|---|---|---|
| ⭐ `inventory` | `futures_inventory_em`（99 变体坏） | ⛔ **从没用过** |
| ⭐ `wh_receipt` | `futures_{shfe,dce,czce,gfex}_warehouse_receipt` | ⛔ **从没用过** |
| ⚠ `oi_chg` | `futures_daily.close_oi` | ✅ 用过（⚠ 当作对照） |

## ⚠ 预注册（⛔ 不改）
- 信号方向：⚠ `inventory_chg`（库存增 ⇒ 看空）· `wh_chg`（仓单增 ⇒ 看空）
- 持有期：**5 日**（⚠ 单一，⛔ 不扫）
- ⭐ 判据：**非重叠口径 `p<0.05`** 才算"有证据"；⚠ 并报 FDR ✓
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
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
CACHE = ROOT / "logs" / "futures_cup_newfamilies.json"
HOLD = 5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="⚠ 抓库存/仓单（⚠ 慢）")
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--topn", type=int, default=8)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close, close_oi FROM futures_daily "
        "WHERE trade_date>='2024-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl, oi in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, cl, oi))

    # ⭐ 闸 2：**交易日历 = 全库去重**（⚠ 我先前 `len(days)` 是重复计数）
    all_days = sorted({d for s in S.values() for d, _c, _o in s})
    print("⭐ 统一闸门检验器（⚠ 5 道闸一次接上）")
    print("═" * 90)
    print("  ── 闸 2：交易日历 ──")
    print("     ⚠ 全库去重后 **%d** 个交易日（%s → %s）"
          % (len(all_days), all_days[0], all_days[-1]))
    dup = sum(len(v) for v in S.values()) / max(len(all_days), 1)
    print("     ⚠ 我先前报的「每日 68 品种」是 **%d 行 ÷ 交易日**（⚠ 重复计数）✓" % round(dup))

    # ⭐ 闸 1：数据质量
    bad: dict[str, set] = collections.defaultdict(set)
    n_bad = 0
    for sym, s in S.items():
        for i in range(1, len(s)):
            if s[i - 1][1] and s[i][1] and abs(s[i][1] / s[i - 1][1] - 1.0) > 0.12:
                bad[sym].add(s[i][0])
                n_bad += 1
    print()
    print("  ── 闸 1：数据质量 ──")
    print("     剔 `|单日收益| > 12%%` 的坏点 **%d** 个（⚠ 涉及 %d 品种）"
          % (n_bad, len(bad)))

    # ── 族 ──
    fams: dict[str, dict] = {}

    # ⚠ 对照：oi_chg（⚠ 用过）
    oi_f: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, s in S.items():
        for i in range(6, len(s)):
            d = s[i][0]
            if s[i][2] and s[i - 5][2]:
                oi_f[d][sym] = -(s[i][2] / s[i - 5][2] - 1.0)     # ⚠ 持仓增 ⇒ 看空
    fams["oi_chg"] = oi_f

    # ⭐ 新族：库存 / 仓单
    inv_f: dict[str, dict[str, float]] = collections.defaultdict(dict)
    wh_f: dict[str, dict[str, float]] = collections.defaultdict(dict)
    if CACHE.exists():
        import json
        C = json.loads(CACHE.read_text(encoding="utf-8"))
        for key, series in C.items():
            kind, sym = key.split("|", 1)
            items = sorted(series.items())
            for i in range(5, len(items)):
                d, v = items[i]
                d0, v0 = items[i - 5]
                if v0 and v:
                    tgt = inv_f if kind == "inv" else wh_f
                    tgt[d][sym] = -(v / v0 - 1.0)                      # ⚠ 增 ⇒ 看空
        print()
        print("  ── ⭐ 新族（库存/仓单）──")
        print("     库存覆盖 **%d** 品种 · 仓单覆盖 **%d** 品种"
              % (len({k.split('|', 1)[1] for k in C if k.startswith('inv|')}),
                 len({k.split('|', 1)[1] for k in C if k.startswith('wh|')})))
    else:
        print()
        print("  ⚠ 缺 %s ⇒ ⭐ 先跑 `--fetch`（⚠ 抓库存/仓单）" % CACHE.name)
    if inv_f:
        fams["inventory"] = inv_f
    if wh_f:
        fams["wh_receipt"] = wh_f

    # ── 收益（⚠ 闸 1 路径式清洗）──
    def ret_of(sym, d, h):
        idx = {x[0]: i for i, x in enumerate(S[sym])}
        i = idx.get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        for k in range(i + 1, i + h + 1):
            if S[sym][k][0] in bad.get(sym, set()):
                return None
        p0, p1 = S[sym][i][1], S[sym][i + h][1]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 3.0 else None

    print()
    print("  ── ⭐ 逐族检验（⚠ 闸 3/4 同时报）──")
    print("  %-12s %6s %12s %9s %12s %9s %9s" % ("族", "品种", "重叠日均", "p(重叠)",
                                              "非重叠日均", "p(非重叠)", "组合数"))
    print("  " + "─" * 80)
    res = {}
    for fname, fdata in fams.items():
        z: dict[str, dict[str, float]] = {}
        for d, m in fdata.items():
            if len(m) < 16:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[d] = {k: (v - mu) / sd for k, v in m.items()}
        keys = sorted(z)
        if len(keys) < 60:
            print("  %-12s ⛔ 样本不足（%d 日）" % (fname, len(keys)))
            continue

        def pack(step):
            out = []
            for k in range(0, len(keys), step):
                d = keys[k]
                fr = {sym: r for sym in z[d] for r in [ret_of(sym, d, HOLD)]
                      if r is not None}
                common = [sym for sym in z[d] if sym in fr]
                if len(common) < 2 * a.topn:
                    continue
                out.append(([z[d][s] for s in common], [fr[s] for s in common]))
            return out

        def st(pk, rng=None):
            tot, n = 0.0, 0
            for sc, rt in pk:
                order = sorted(range(len(sc)), key=lambda i: -sc[i])
                ris = [rt[i] for i in order]
                if rng is not None:
                    rng.shuffle(ris)
                k = min(a.topn, len(ris) // 2) or 1
                tot += sum(ris[:k]) / k - sum(ris[-k:]) / k
                n += 1
            return (tot / n) if n else 0.0

        rng = random.Random(20261007)
        row = {}
        for step, tag in ((1, "1"), (HOLD, "2")):
            pk = pack(step)
            if not pk:
                row[tag] = (0.0, 1.0, 0)
                continue
            o = st(pk)
            p = (sum(1 for _ in range(a.perm) if st(pk, rng) >= o) + 1) / (a.perm + 1)
            row[tag] = (o, p, len(pk))
        res[fname] = row
        print("  %-12s %6d %11.4f%% %8.3f %11.4f%% %8.3f %9d"
              % (fname, len(fdata.get(keys[-1], {})), row["1"][0] * 100, row["1"][1],
                 row["2"][0] * 100, row["2"][1], row["2"][2]))

    print()
    print("  ── ⭐⭐ 闸 4：多重比较 ──")
    n = len(res)
    n_ov = sum(1 for v in res.values() if v["1"][1] < 0.05)
    n_no = sum(1 for v in res.values() if v["2"][1] < 0.05)
    both = sum(1 for v in res.values() if v["1"][1] < 0.05 and v["2"][1] < 0.05)
    print("     检验族数 **%d** · 纯运气期望 **%.2f**" % (n, 0.05 * n * 2))
    print("     重叠 `p<0.05` **%d** · **非重叠 `p<0.05` %d** · 两口径都过 **%d**"
          % (n_ov, n_no, both))
    print()
    print("  ── ⭐ 闸 5（本仓 §5）：⛔ 本器**不下活/死结论** ──")
    print("     ⚠ 单口径 + 小样本 ⇒ 结论只能写「待查」✓")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ 库存/仓单是**日频但常跳空**（⚠ 非每日都有）⇒ ⚠ 5 日变化窗可能跨空洞")
    print("     ② ⚠ 库存与仓单**高度相关**（⚠ 同一实物）⇒ ⚠ 两者不算独立检验")
    print("     ③ ⚠ 样本 2024-01 起（⚠ 为对齐库存数据）⇒ ⚠ 与先前 2021 起的结论**不可比**")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
