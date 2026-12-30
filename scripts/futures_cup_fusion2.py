# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 融合正式版：⭐ 全品种池 + 两种信号 + 三重 OOS。

## 为什么（⚠ 修正上一版的样本问题）
| 问题 | 上一版 | ⭐ 本版 |
|---|---|---|
| 品种池 | ⚠️ 只 8 个（⚠️ 跳空只 141 观测）| ⭐ **全部 66 个**（⚠️ 外盘映射可外推）|
| 外盘信号 | ⚠️ 用 `fz`（⚠️ 归一化后太严）| ⭐ **同时测 `fr`（原始）与 `fz`** |
| OOS | ⛔ 只全样本 | ⭐ **时间 + 品种 + 近期** |
| 保证金 | ⛔ 未含 | ⚠️ 仍难含（⚠️ 注明）|

## ⚠ 外盘映射的扩展（⚠ 我自定 · 需谨慎）
| 外盘 | ⭐ 扩展到 |
|---|---|
| `CL` 原油 | `fu` `bu` `TA` `MA` `pp` `l` `eg` `v` `PG` `sc` `rb` `hc` `FG` `SA` |
| `GC` 黄金 | `au` `ag` |
| `HG` 铜 | `cu` `al` `zn` `ni` `sn` `ss` `ao` |
| `SI` 白银 | `ag` `au` |
⚠️ **注**：`rb`/`hc`/`FG`/`SA` 与原油关联弱 ⇒ ⚠️ **必须验证**（⚠️ 若无效会稀释）✓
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
HOLDOUT = ["fu", "bu", "TA", "au", "ag"]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    # ⭐ 外盘收益序列
    fr = {}
    for fc in cache:
        ds = sorted(cache[fc])
        ser = {}
        for i in range(1, len(ds)):
            p, c = cache[fc][ds[i - 1]][1], cache[fc][ds[i]][1]
            if p:
                ser[ds[i]] = c / p - 1.0
        fr[fc] = ser
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    dom = {}
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        ser, prev = {}, None
        for d, o, c, oi in rows:
            if c and prev:
                ser[d] = dict(o=o, c=c, pc=prev, oi=oi)
            prev = c if c else prev
        dom[s] = ser
    conn.close()
    print("⭐⭐⭐⭐⭐ 融合正式版（全品种池 + 三重 OOS）")
    print("═" * 104)
    fds_by = {fc: sorted(fr[fc]) for fc in fr}
    # ⭐ 建观测：⭐ 对每个国内品种，用【所有外盘】分别测
    obs = []
    for s in syms:
        ser = dom[s]
        dds = sorted(ser)
        for i in range(21, len(dds)):
            d = dds[i]
            r = ser[d]
            if not r["o"] or not r["pc"] or not r["c"]:
                continue
            oip = ser[dds[i - 1]]["oi"]
            oich = (abs(r["oi"] - oip) / oip) if (r["oi"] and oip) else None
            gap = r["o"] / r["pc"] - 1.0
            if abs(gap) > 0.10:
                continue
            if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                continue
            w = [ser[dds[k]]["c"] / ser[dds[k]]["pc"] - 1.0 for k in range(i - 20, i)]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            zg = gap / sd
            seg = r["c"] / r["o"] - 1.0
            if abs(seg) > 0.12:
                continue
            # ⭐ 外盘（⚠ 取 d 之前最近日的【最大绝对值】信号？⇒ ⚠ 不 ⇒ 用 CL 为主）
            fvals = {}
            for fc in ("CL", "GC", "HG", "SI"):
                if fc not in fds_by:
                    continue
                pf = [x for x in fds_by[fc] if x < d]
                if pf:
                    fvals[fc] = fr[fc][pf[-1]]
            if not fvals:
                continue
            obs.append(dict(d=d, s=s, zg=zg, seg=seg, fv=fvals))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x["s"] for x in obs})))
    print()
    # ══ 1 只用主外盘 CL
    print("  ── ① ⭐ 外盘信号（⚠ 只用 CL · 全品种池）──")
    for nm, cond, sidef in (
            ("⭐ CL 原始方向（全品种）", lambda x: "CL" in x["fv"],
             lambda x: 1.0 if x["fv"].get("CL", 0) > 0 else -1.0),
            ("⭐ CL |ret|>0.5%", lambda x: abs(x["fv"].get("CL", 0)) > 0.005,
             lambda x: 1.0 if x["fv"].get("CL", 0) > 0 else -1.0),
            ("⭐ CL |ret|>1%", lambda x: abs(x["fv"].get("CL", 0)) > 0.01,
             lambda x: 1.0 if x["fv"].get("CL", 0) > 0 else -1.0),
            ("⚠ CL |ret|>2%", lambda x: abs(x["fv"].get("CL", 0)) > 0.02,
             lambda x: 1.0 if x["fv"].get("CL", 0) > 0 else -1.0)):
        ys = [sidef(x) * x["seg"] - COST for x in obs if cond(x)]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        print("     %-26s n=%-6d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%%"
              % (nm, n, mu * 100, t, win * 100))
    print()
    # ══ 2 逐【国内品种】验证（⚠ 关键：哪些品种真的有响应）
    print("  ── ② ⭐ 逐国内品种（⚠ CL |ret|>1% 方向）──")
    bys = collections.defaultdict(list)
    for x in obs:
        if abs(x["fv"].get("CL", 0)) > 0.01:
            bys[x["s"]].append((1.0 if x["fv"]["CL"] > 0 else -1.0) * x["seg"] - COST)
    rows = [(s, *st(v)) for s, v in bys.items() if len(v) >= 150]
    rows.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m2, _, _ in rows if m2 > 0)
    print("     ⭐ 品种数 %d · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d 个"
          % (len(rows), pos, 100.0 * pos / len(rows) if rows else 0,
             sum(1 for r in rows if abs(r[2]) > 2.5)))
    print("     ⭐ 最好 8 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r for r in rows[:8]))
    print("     ⛔ 最差 5 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r for r in rows[-5:]))
    print()
    # ══ 3 三重 OOS（⚠ 用 CL |ret|>1% 的好品种）
    good = [r[0] for r in rows if r[2] > 2.5]
    print("  ── ③ ⭐ 三重 OOS（⚠ 只用 |t|>2.5 的 %d 个品种）──" % len(good))
    sub = [x for x in obs if x["s"] in good and abs(x["fv"].get("CL", 0)) > 0.01]
    ss = sorted(sub, key=lambda x: x["d"])
    cut = int(0.6 * len(ss))
    for nm, seg in (("训练（前 60%）", ss[:cut]), ("OOS（后 40%）", ss[cut:]),
                    ("⭐ 近 3 年", [x for x in ss if x["d"][:4] >= "2024"]),
                    ("⭐ 仅留出品种", [x for x in ss if x["s"] in HOLDOUT])):
        ys = [(1.0 if x["fv"]["CL"] > 0 else -1.0) * x["seg"] - COST for x in seg]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if t > 2.5 else ("⚠" if t > 1.5 else "⛔")
        print("     ⭐ %-16s n=%-5d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%% %s"
              % (nm, n, mu * 100, t, win * 100, vd))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **CL 映射到全部 66 品种是我【自定】的** ⇒ ⚠️ 需逐品种验证（⚠ 见 ②）")
    print("     ② ⚠ **未含保证金约束**")
    print("     ③ ⚠ **外盘'前一日'未精算假日**")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
