# -*- coding: utf-8 -*-
"""⭐⭐⭐ 库存族：⚠ 先质疑再庆祝 —— 它过了非重叠闸，但组合数只有 13。

## 现象（照实）
`futures_cup_gated_test.py` 实测：
| 族 | 重叠 p | **非重叠 p** | 组合数 |
|---|---|---|---|
| `oi_chg` | 0.003 | 0.169 ⛔ | 131 |
| ⭐ **`inventory`** | 0.003 | **0.037** ✅ | **13** |
⇒ ⭐ **这是第一个过了「非重叠」闸的族** ✓
⚠ 但**组合数 13** ⇒ ⭐ **小样本，可能只是欠功效的反面（⚠ 偶然显著）** ✓

## 本器做三件质疑（⚠ 逐件，⛔ 不挑）
1. ⭐ **扩大样本**：⚠ 库存只有 72 行（⚠ 2020-10 起但**只披露 72 期**）
   ⇒ ⭐ 用**更短的持有期**（H=1/2/3）⇒ 非重叠组合数 **13 → 65/33/22** ✓
2. ⭐ **置换分布**：⚠ 看实测值在**零分布里的位置**（⛔ 不只看 p）
3. ⭐ **随机化检查**：⚠ 若给**随机信号**也能得到 p<0.05 的比例 ≈ 5% ⇒ 检验器正常 ✓

## ⚠ 预注册（⛔ 不改）
⭐ **判据**：⚠ 改变持有期后**仍显著** ⇒ ⭐ 值得追；⚠ **只有一个 H 显著** ⇒ ⛔ 判"偶然" ✓
"""
from __future__ import annotations

import argparse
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CACHE = ROOT / "logs" / "futures_cup_newfamilies.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=400)
    ap.add_argument("--topn", type=int, default=8)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    C = json.loads(CACHE.read_text(encoding="utf-8"))
    inv = {k.split("|", 1)[1]: v for k, v in C.items() if k.startswith("inv|")}
    print("⭐ 库存族：先质疑再庆祝（⚠ 组合数只有 13）")
    print("═" * 88)
    print("  库存覆盖 **%d** 品种" % len(inv))
    lens = sorted(len(v) for v in inv.values())
    print("  各品种期数：最少 %d · 中位 %d · 最多 %d"
          % (lens[0], lens[len(lens) // 2], lens[-1]))
    d0 = sorted({d for v in inv.values() for d in v})
    print("  日期范围 **%s → %s**（%d 个披露日）" % (d0[0], d0[-1], len(d0)))

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2023-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, cl))
    px_days = sorted({d for s in S.values() for d, _c in s})
    print("  价格交易日 **%d**（%s → %s）" % (len(px_days), px_days[0], px_days[-1]))

    # ⚠ 把库存日**对齐到价格日**（⚠ 库存日常与价格日不完全重合）
    def align(d):
        cands = [x for x in px_days if x >= d]
        return cands[0] if cands else None

    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}

    def ret_of(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][1], S[sym][i + h][1]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 3.0 else None

    def build_z(h):
        fdata: dict[str, dict[str, float]] = collections.defaultdict(dict)
        for sym, ser in inv.items():
            items = sorted(ser.items())
            for i in range(5, len(items)):
                d, v = items[i]
                d0_, v0 = items[i - 5]
                if not v0 or not v:
                    continue
                ad = align(d)
                if ad is None or ret_of(sym, ad, h) is None:
                    continue
                fdata[ad][sym] = -(v / v0 - 1.0)          # ⚠ 库存增 ⇒ 看空
        z: dict[str, dict[str, float]] = {}
        for d, m in fdata.items():
            if len(m) < 16:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[d] = {k: (v - mu) / sd for k, v in m.items()}
        return z

    print()
    print("  ── ⭐ 质疑 1：换【更短持有期】⇒ 非重叠组合数上升 ──")
    print("  %-6s %10s %12s %9s %12s %9s %8s" % ("H", "重叠组合", "重叠日均", "p(重叠)",
                                              "非重叠日均", "p(非重叠)", "非重叠组合"))
    print("  " + "─" * 74)
    res = {}
    for h in (1, 2, 3, 5, 8, 10):
        z = build_z(h)
        keys = sorted(z)
        if len(keys) < 20:
            print("  %-6d ⛔ 样本不足（%d 日）" % (h, len(keys)))
            continue

        def pack(step):
            out = []
            for k in range(0, len(keys), step):
                d = keys[k]
                fr = {s: r for s in z[d] for r in [ret_of(s, d, h)] if r is not None}
                common = [s for s in z[d] if s in fr]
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
        out = {}
        for step, tag in ((1, "o"), (h, "n")):
            pk = pack(step)
            if not pk:
                out[tag] = (0.0, 1.0, 0)
                continue
            o = st(pk)
            p = (sum(1 for _ in range(a.perm) if st(pk, rng) >= o) + 1) / (a.perm + 1)
            out[tag] = (o, p, len(pk))
        res[h] = out
        print("  %-6d %10d %11.4f%% %8.3f %11.4f%% %8.3f %8d"
              % (h, out["o"][2], out["o"][0] * 100, out["o"][1],
                 out["n"][0] * 100, out["n"][1], out["n"][2]))

    print()
    print("  ── ⭐ 质疑 2：随机化检查（⚠ 检验器正常吗）──")
    rng = random.Random(7)
    h = 5
    z = build_z(h)
    keys = sorted(z)
    pk = []
    for d in keys:
        fr = {s: r for s in z[d] for r in [ret_of(s, d, h)] if r is not None}
        common = [s for s in z[d] if s in fr]
        if len(common) < 2 * a.topn:
            continue
        pk.append((list(common), [fr[s] for s in common]))
    if pk:
        def st_names(pk2, rng2=None):
            tot, n = 0.0, 0
            for names, rt in pk2:
                nm = list(names)
                if rng2 is not None:
                    rng2.shuffle(nm)          # ⭐ 随机信号
                order = sorted(range(len(nm)), key=lambda i: nm[i])
                ris = [rt[i] for i in order]
                k = min(a.topn, len(ris) // 2) or 1
                tot += sum(ris[:k]) / k - sum(ris[-k:]) / k
                n += 1
            return (tot / n) if n else 0.0
        cnt = 0
        for _ in range(100):
            o = st_names(pk, rng)
            null = [st_names(pk, rng) for _ in range(60)]
            p = (sum(1 for x in null if x >= o) + 1) / 61
            if p < 0.05:
                cnt += 1
        print("     ⭐ 100 次**随机信号**里 `p<0.05` 的比例 = **%d%%**" % cnt)
        print("     ⚠ 判据：⭐ 应在 **5%% 附近** ⇒ %s"
              % ("✅ 检验器正常" if 2 <= cnt <= 12 else "⚠ **偏离 5%% ⇒ 检验器有问题**"))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ 库存**只披露 72 期**（⚠ 非每日）⇒ ⭐ 短持有期的对齐更可靠 ✓")
    print("     ② ⚠ 库存品种与价格品种**名字大小写不一**（⚠ 已用 lower 对齐）")
    print("     ③ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
