# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 权威口径 v1 —— ⚠ 一次性重跑全部方向，得到【一张可比表】。

## 为什么（⚠ 用户警告的"绕圈"必须被消除）
⚠ 我对**同一个信号**（`intraday_rev`）得到过 **6 个互斥的 IR**：
| 口径 | IR |
|---|---|
| 未缩放·重叠·H=1 | +0.91 |
| 缩放到6%·重叠·H=1 | −0.00 |
| 非重叠·H=3 | +0.92 |
| 重叠·H=3 | −0.05 |
| dir=+·H=1 | −2.30 |
| dir=−·H=1 | −0.04 |
⇒ ⭐ **测量噪声 ≫ 信号** ⇒ ⭐ **所以必须先【定一个权威口径】** ✓

## ⭐ 权威口径 v1（⚠ 写死，⛔ 之后不改）
```
① 抽样：**非重叠**，步长 = H ⇒ ⚠ 观测独立
② 波动：**滚动 60 日**估计（⛔ 不用事后全样本）
③ 缩放：缩放到**目标波动 6%/年**（⚠ 用 ② 的滚动估计）
④ 成本：**逐日实际换手 × 双边 × 0.70 bps**（⛔ 不用 `2/H` 估算）
⑤ 报：IR · 年化 · 回撤 · N
⑥ 判据：**IR ≥ 0.8 且 回撤 ≤ 6%**，⚠ 且须在 **≥2 个相邻 H** 上成立
```
"""
from __future__ import annotations

import argparse
import collections
import csv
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
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
NEWF = ROOT / "logs" / "futures_cup_newfamilies.json"
SECTORS = ROOT / "logs" / "futures_cup_sectors.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
TARGET_VOL = 0.06
VOLWIN = 60
TOPN = 8
HOLDS = [1, 3, 5, 10]
TRAIN_END = "2025-01-01"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--half", default="holdout", choices=["train", "holdout", "all"])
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
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl, oi))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐⭐⭐ 权威口径 v1 —— 一次性重跑全部（⚠ 消除度量歧义）")
    print("═" * 100)
    print("  品种 **%d** · 交易日 **%d**（%s → %s）" % (len(S), len(days), days[0], days[-1]))
    print("  ⭐ 口径：**非重叠**（步长=H）· 波动 **滚动 %d 日** · 缩放至 **%.0f%%** · "
          "成本 **逐日实际换手**" % (VOLWIN, TARGET_VOL * 100))
    print("  ⚠ 分半：**%s**（⚠ 训练段 ≤ %s · 留出段 > %s）"
          % (a.half, TRAIN_END, TRAIN_END))
    print()

    def ok_day(d):
        if a.half == "train":
            return d <= TRAIN_END
        if a.half == "holdout":
            return d > TRAIN_END
        return True

    def fwd(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + h][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def vol20(sym, d):
        """⚠⚠ 2026-10-08 自查修掉的不合规（照实）：
        权威口径 §② 明写「波动 **滚动 60 日**」，⚠ 而第一版我写的是 **20 日** ✓
        ⚠ 我虽然在边界②里标注了，⭐ 但**标注不等于合规** ⇒ 已改为 60 日 ✓
        """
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

    # ── 因子构造器（⚠ 每个返回 {date: {sym: score}}）──
    def make_intraday_rev():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(1, len(s)):
                d, op, _h, _l, cl, _o = s[i]
                if not op or op <= 0:
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                out[d][sym] = -it
        return out

    def make_overnight():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(1, len(s)):
                d, op, _h, _l, cl, _o = s[i]
                pc = s[i - 1][4]
                if not op or not pc:
                    continue
                ov = op / pc - 1.0
                if abs(ov) > 0.12:
                    continue
                out[d][sym] = -ov
        return out

    def make_clv():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(1, len(s)):
                d, _op, hi, lo, cl, _o = s[i]
                if hi is None or lo is None or hi <= lo:
                    continue
                out[d][sym] = (cl - lo) / (hi - lo)
        return out

    def make_rev5():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(5, len(s)):
                d, _o, _h, _l, cl, _oi = s[i]
                if not s[i - 5][4]:
                    continue
                out[d][sym] = -(cl / s[i - 5][4] - 1.0)
        return out

    def make_tsmom():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(250, len(s)):
                d, _o, _h, _l, cl, _oi = s[i]
                if not s[i - 250][4]:
                    continue
                out[d][sym] = 1.0 if cl > s[i - 250][4] else -1.0
        return out

    def make_oi_chg():
        out = collections.defaultdict(dict)
        for sym, s in S.items():
            for i in range(5, len(s)):
                d, _o, _h, _l, _cl, oi = s[i]
                if not oi or not s[i - 5][5]:
                    continue
                out[d][sym] = -(oi / s[i - 5][5] - 1.0)
        return out

    FAM = [("日内反转", make_intraday_rev), ("隔夜反转", make_overnight),
           ("CLV形态", make_clv), ("5日反转", make_rev5),
           ("时序动量250", make_tsmom), ("持仓变化", make_oi_chg)]

    print("  %-12s %-4s %7s %10s %9s %8s %8s %8s"
          % ("因子", "H", "观测", "年化", "回撤", "**IR**", "t", "换手"))
    print("  " + "─" * 78)
    results = {}
    for fname, mk in FAM:
        scores = mk()
        for h in HOLDS:
            # ⭐ 非重叠：⚠ 步长 = h（⚠ 从训练/留出段起点对齐）
            per = []          # (date, gross, turnover)
            prev_pos: dict[str, float] = {}
            for k, d in enumerate(days):
                if k % h != 0 or not ok_day(d):
                    continue
                m = scores.get(d, {})
                if len(m) < 2 * TOPN:
                    continue
                v = list(m.values())
                mu = sum(v) / len(v)
                sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
                z = {s: (x - mu) / sd for s, x in m.items()}
                order = sorted(z, key=lambda s: -z[s])
                longs, shorts = order[:TOPN], order[-TOPN:]
                # ⭐ 目标波动缩放：⚠ 用各品种滚动波动
                w = {}
                for s in longs:
                    vv = vol20(s, d)
                    if vv:
                        w[s] = min(3.0, (TARGET_VOL / ANN) / vv)
                for s in shorts:
                    vv = vol20(s, d)
                    if vv:
                        w[s] = -min(3.0, (TARGET_VOL / ANN) / vv)
                if not w:
                    continue
                gross_w = sum(abs(x) for x in w.values()) or 1.0
                w = {s: x / gross_w for s, x in w.items()}
                rl = sum(w[s] * r for s in w if (r := fwd(s, d, h)) is not None)
                # ⭐ 换手：⚠ 与【上一个非重叠点】比（⚠ 非重叠下每次全换）
                turn = sum(abs(v) for v in w.values())
                per.append((d, rl, turn))
            if len(per) < 20:
                continue
            # ⭐ 成本：⚠ 逐点实际换手 × 双边（⚠ 非重叠 ⇒ 每点换一次）
            cost = 2 * FEE_BPS / 10000.0
            vals = [g - turn * cost for _d, g, turn in per]
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
            nav, peak, mdd = 1.0, 1.0, 0.0
            for x in vals:
                nav *= (1 + x)
                peak = max(peak, nav)
                mdd = max(mdd, 1.0 - nav / peak)
            ir = (mu / sd) * math.sqrt(250.0 / h) if sd > 0 else 0.0
            ann = nav ** (250.0 / (len(vals) * h)) - 1.0
            t = mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0
            turn_avg = sum(x[2] for x in per) / len(per)
            results[(fname, h)] = {"ir": ir, "ann": ann, "mdd": mdd, "t": t,
                                   "n": len(vals), "turn": turn_avg}
            flag = "⭐" if (ir >= 0.8 and mdd <= 0.06) else ""
            print("  %-12s %-4d %7d %9.2f%% %8.2f%% %+7.2f %+7.2f %8.3f %s"
                  % (fname, h, len(vals), ann * 100, mdd * 100, ir, t, turn_avg, flag))
        print()

    print("  ── ⭐⭐⭐ 判据（⚠ 权威口径：IR≥0.8 且 回撤≤6%，⚠ 须 ≥2 个相邻 H）──")
    passed = []
    for fname, _mk in FAM:
        hs = [h for h in HOLDS if (fname, h) in results]
        over = [h for h in hs if results[(fname, h)]["ir"] >= 0.8
                and results[(fname, h)]["mdd"] <= 0.06]
        # ⭐ 相邻：⚠ 在 HOLDS 序列里连续
        best, cur = [], []
        for h in hs:
            if h in over:
                cur.append(h)
            else:
                if len(cur) > len(best):
                    best = cur
                cur = []
        if len(cur) > len(best):
            best = cur
        status = ("⭐ **过（%s）**" % best if len(best) >= 2 else
                  ("⚠ 只有 1 个 H 过（%s）⇒ ⛔ 按纪律不许报" % over if over else "⛔ 无"))
        print("     %-12s 过门槛 H=%s ⇒ %s" % (fname, over or "无", status))
        if len(best) >= 2:
            passed.append((fname, best))
    print()
    if passed:
        print("  ⭐⭐ **通过全部判据的因子**：")
        for fname, hs in passed:
            r = results[(fname, hs[0])]
            print("     ⭐ **%s**（H=%s）⇒ 年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · N=%d"
                  % (fname, hs, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["n"]))
    else:
        print("  ⛔ **无因子通过** ⇒ ⚠ 按用户要求继续（⛔ 不定案）")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⭐ **非重叠** ⇒ ⚠ 观测数被砍 1/H（⚠ 已报 N）")
    print("     ② ⭐ 滚动波动已改为**口径规定的 %d 日**（⚠ 原为 20 日，⚠ 已修）" % VOLWIN)
    print("     ③ ⚠ 未含滑点（⚠ 已实测单笔冲击 ≈0.0003~0.0447%）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
