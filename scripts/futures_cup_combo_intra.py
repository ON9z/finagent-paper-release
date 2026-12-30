# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ `combo` × `intra` 组合 —— ⚠ 短板互补的最后一次尝试。

## 为什么（⚠ 由上一轮推出）
⭐ `combo`（⚠ 训练段符号合成 8 因子）：**两段年化都正**（+5.13% / +4.68%）⚠ 但 IR 只 0.77/0.67 ✓
⭐ `intra`（⚠ 日内反转）：**留出更强**（+9.20% / IR 1.25）⚠ 但训练 IR 只 0.65 ✓
⇒ ⭐ **两者短板互补** ⇒ ⭐ **测组合** ✓

## ⚠ 纪律（⛔ 不改）
⭐ **组合权重 α 与波动目标开关【只用训练段】选** ⇒ **留出段只看一次** ✓
⭐ 并要求 **两段 IR 都 ≥0.8** ✓

## ⚠ 口径
⭐ 信号 = `(1−α) × z(combo) + α × z(intra)`（⚠ 先各自横截面 z 再线性混合）✓
⭐ 暴露 = `clip(6%/年 ÷ 过去20日已实现波动, 0, 3)`（⚠ 可关）✓
⭐ 成本 = 手续费 0.70×2×换手 + 滑点 2bps + 择时换手 ✓
"""
from __future__ import annotations

import argparse
import collections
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
VOLWIN = 60
TOPN = 8
FEE = 0.70
SIGNS = {"mom20": -1, "mom60": -1, "rev5": +1, "intra": +1,
         "overn": -1, "clv": -1, "oichg": +1, "range": +1}


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, close_oi FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, oi in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, oi))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ `combo` × `intra` 组合（⚠ 短板互补）")
    print("═" * 108)
    print("  品种 **%d** · 交易日 **%d** · ⚠ 权重 α 只用训练段选" % (len(S), len(days)))

    def raw_scores(d):
        """⭐ 返回 (combo_z, intra_z, nxt)（⚠ 全部横截面 z）"""
        f = {k: {} for k in SIGNS}
        for s, arr in S.items():
            i = IDX[s].get(d)
            if i is None or i < VOLWIN + 1:
                continue
            _d, op, hi, lo, cl, oi = arr[i]
            if not op or op <= 0 or hi is None or lo is None or hi <= lo:
                continue
            if cl > 0:
                if arr[i - 20][4]:
                    f["mom20"][s] = 1.0 if cl > arr[i - 20][4] else -1.0
                if arr[i - 60][4]:
                    f["mom60"][s] = 1.0 if cl > arr[i - 60][4] else -1.0
                if arr[i - 5][4]:
                    v = -(cl / arr[i - 5][4] - 1.0)
                    if abs(v) < 0.3:
                        f["rev5"][s] = v
            it = cl / op - 1.0
            if abs(it) < 0.12:
                f["intra"][s] = -it
                f["clv"][s] = (cl - lo) / (hi - lo)
            pc = arr[i - 1][4]
            if pc:
                ov = op / pc - 1.0
                if abs(ov) < 0.12:
                    f["overn"][s] = -ov
            if oi and arr[i - 5][5]:
                f["oichg"][s] = -(oi / arr[i - 5][5] - 1.0)
            f["range"][s] = (hi - lo) / cl
        nxt = {}
        for s in S:
            i = IDX[s].get(d)
            if i is None or i + 1 >= len(S[s]):
                continue
            p0, p1 = S[s][i][4], S[s][i + 1][4]
            if p0 and p1:
                r = p1 / p0 - 1.0
                if abs(r) <= 0.3:
                    nxt[s] = r
        if len(nxt) < 2 * TOPN:
            return None
        out = {}
        for k in SIGNS:
            m = {s: v for s, v in f[k].items() if s in nxt}
            if len(m) < 2 * TOPN:
                out[k] = {}
                continue
            v = list(m.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
            out[k] = {s: (x - mu) / sd for s, x in m.items()} if sd > 1e-12 else {}
        # ⭐ combo = 按符号合成
        combo = collections.defaultdict(float)
        for k, sg in SIGNS.items():
            for s, v in out[k].items():
                combo[s] += sg * v
        # ⭐ 再 z 一次（⚠ 让 combo 与 intra 同尺度）
        def z1(dd):
            if len(dd) < 2 * TOPN:
                return {}
            v = list(dd.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
            return {s: (x - mu) / sd for s, x in dd.items()} if sd > 1e-12 else {}
        return z1(dict(combo)), out["intra"], nxt

    # ⭐ 预先算好全部（⚠ 只为速度 —— 内存换时间）
    series = []
    for d in days:
        r = raw_scores(d)
        if r is None:
            continue
        series.append((d, r[0], r[1], r[2]))
    print("  ⭐ 可用日 **%d**（%s → %s）" % (len(series), series[0][0], series[-1][0]))

    def run(seg, alpha, use_vol, tgt=0.06, slip=2.0):
        out, hist, levs = [], [], []
        for d, cz, iz, nxt in seg:
            sc = collections.defaultdict(float)
            for s, v in cz.items():
                sc[s] += (1 - alpha) * v
            for s, v in iz.items():
                sc[s] += alpha * v
            if len(sc) < 2 * TOPN:
                continue
            order = sorted(sc, key=lambda s: -sc[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            r = sum(w[s] * nxt[s] for s in w if s in nxt)
            if use_vol and len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s_) if s_ > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            out.append(r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0)
            levs.append(lev)
            hist.append(r)
        if len(out) < 60:
            return None
        mu = sum(out) / len(out)
        sd = math.sqrt(sum((x - mu) ** 2 for x in out) / (len(out) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in out:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(out)) - 1.0) if nav > 0 else -1.0,
                "sd": sd * ANN, "mdd": min(mdd, 1.0),
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(out))) if sd > 0 else 0.0, "n": len(out)}

    tr = [x for x in series if x[0] <= TRAIN_END]
    ho = [x for x in series if x[0] > TRAIN_END]
    print("  训练 **%d** 日 · 留出 **%d** 日" % (len(tr), len(ho)))
    print()
    print("  ── ① ⭐ **只用训练段选 α**（⚠ 无波动目标）──")
    print("  %-8s %22s" % ("α(intra权重)", "训练段 年化/回撤/IR"))
    print("  " + "─" * 34)
    trs = {}
    for al in (0.0, 0.2, 0.4, 0.5, 0.6, 0.8, 1.0):
        r = run(tr, al, False)
        if r is None:
            continue
        trs[al] = r
        print("  %-8.1f %+8.2f%% / %5.2f%% / %+5.2f"
              % (al, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    a_no = max(trs, key=lambda k: trs[k]["ir"])
    print("     ⭐ **训练段最佳 α = %.1f**（⚠ 训练 IR %+.2f）" % (a_no, trs[a_no]["ir"]))

    print()
    print("  ── ② ⭐ **只用训练段选 α**（⚠ 有波动目标 6%）──")
    print("  %-8s %22s" % ("α(intra权重)", "训练段 年化/回撤/IR"))
    print("  " + "─" * 34)
    trs2 = {}
    for al in (0.0, 0.2, 0.4, 0.5, 0.6, 0.8, 1.0):
        r = run(tr, al, True)
        if r is None:
            continue
        trs2[al] = r
        print("  %-8.1f %+8.2f%% / %5.2f%% / %+5.2f"
              % (al, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    a_vol = max(trs2, key=lambda k: trs2[k]["ir"])
    print("     ⭐ **训练段最佳 α = %.1f**（⚠ 训练 IR %+.2f）" % (a_vol, trs2[a_vol]["ir"]))

    print()
    print("  ── ③ ⭐⭐ **留出段（⚠ 只看一次）** ──")
    print("  %-24s %22s %9s" % ("规格（⚠ 训练段选的）", "留出段 年化/回撤/IR", "两段≥0.8?"))
    print("  " + "─" * 58)
    for lab, al, uv in ((("无波动目标 α=%.1f" % a_no), a_no, False),
                        (("波动目标6%% α=%.1f" % a_vol), a_vol, True)):
        b_ = run(ho, al, uv)
        a_ = run(tr, al, uv)
        if b_ is None or a_ is None:
            continue
        both = a_["ir"] >= 0.8 and b_["ir"] >= 0.8
        print("  %-24s %+8.2f%% / %5.2f%% / %+5.2f %9s"
              % (lab, b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if both else "⛔"))
    print()
    print("  ── ⭐ 对照：⚠ 也把「纯 intra」和「纯 combo」放同一行比 ──")
    for lab, al, uv in (("纯 combo（α=0）", 0.0, False), ("纯 intra（α=1）", 1.0, False),
                        ("纯 intra + 波动目标", 1.0, True)):
        a_ = run(tr, al, uv)
        b_ = run(ho, al, uv)
        if a_ is None or b_ is None:
            continue
        both = a_["ir"] >= 0.8 and b_["ir"] >= 0.8
        print("     %-22s 训练 %+7.2f%%/IR %+5.2f · 留出 %+7.2f%%/回撤 %5.2f%%/IR %+5.2f %s"
              % (lab, a_["ann"] * 100, a_["ir"], b_["ann"] * 100, b_["mdd"] * 100,
                 b_["ir"], "⭐" if both else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **`combo` 的符号用的是【上一轮训练段结论】**（⚠ 无前视 ✓）")
    print("     ② ⚠ α 与波动目标开关**只用训练段选**（⚠ 无前视 ✓）")
    print("     ③ ⚠ 等权 TOPN（⛔ 未做风险平价）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
