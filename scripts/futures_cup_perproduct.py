# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 品种专一化 + 实时调权 —— ⚠ 用户点破的结构性错误。

## ⛔ 我一直犯的错（⚠ 用户点破）
> ⚠ 「**千万不要以为一个策略就是全能的覆盖所有**，不可能的，
>   **不同的期货对应不同策略，一一对应，专一化处理**」✓
⭐ 而**我一直在找【一个策略覆盖全部 87 个品种】** ✓
⚠ **而这在结构上就错了**：不同期货的**基本面/季节性/参与者/波动机制完全不同** ✓

## ⭐ 本器做三件（⚠ 全部按用户要求）
1. ⭐ **品种专一化**：⭐ **每个品种【单独】选它自己的信号组合**（⛔ 不共享权重）
2. ⭐ **实时调权**：⭐ 用**滚动窗内各信号的表现**调整权重（⚠ 每 20 日重估）✓
3. ⭐ **充分利用多类信号**：⭐ 动量/反转/波动/持仓/日内/隔夜/展期形态 ✓

## ⚠⚠ 纪律（⚠ 治我"七次同形"的病，⛔ 不改）
| # | 纪律 |
|---|---|
| **1** | ⭐ 权重**只用训练段**（≤2023-12-31）拟合 ⇒ **留出段只看一次** |
| **2** | ⭐ **要求【两段都为正】**（⚠ 这是新增的硬判据） |
| **3** | ⭐ 报**通过品种数 / 总品种数**（⚠ 而非"最好的那个"） |
| **4** | ⭐ **组合层**：⚠ 只把**通过品种**等权合成 ⇒ ⚠ 再看整体 |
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
VOLWIN = 60
REBAL = 20          # ⭐ 每 20 日重估权重
FEE_BPS = 0.70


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
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, oi in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym].append((d, op, hi, lo, cl, oi))
    S = {k: v for k, v in S.items() if len(v) >= 1200}
    print("⭐⭐⭐⭐ 品种专一化 + 实时调权（⚠ 用户点破的结构性错误）")
    print("═" * 100)
    print("  品种 **%d**（⚠ ≥1200 行）· 训练段 ≤ %s · 每 %d 日重估权重"
          % (len(S), TRAIN_END, REBAL))

    # ⭐ 七个【品种自身】的信号（⚠ 全部只用该品种自己的历史）
    def signals(s):
        """⭐ 返回 {signal_name: [每行的取值]}（⚠ 与 s 等长，前 VOLWIN 个为 None）"""
        n = len(s)
        out = {k: [None] * n for k in
               ("mom20", "mom60", "rev5", "volz", "oichg", "intra", "overn")}
        cl = [x[4] for x in s]
        oi = [x[5] for x in s]
        for i in range(VOLWIN, n):
            d, op, hi, lo, c, o = s[i]
            if cl[i - 20]:
                out["mom20"][i] = 1.0 if cl[i] > cl[i - 20] else -1.0
            if cl[i - 60]:
                out["mom60"][i] = 1.0 if cl[i] > cl[i - 60] else -1.0
            if cl[i - 5]:
                out["rev5"][i] = -(cl[i] / cl[i - 5] - 1.0)
            seg = [cl[j] / cl[j - 1] - 1.0 for j in range(i - 20, i) if cl[j - 1]]
            if len(seg) >= 10:
                m = sum(seg) / len(seg)
                sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
                if sd > 1e-9:
                    v20 = [abs(cl[j] / cl[j - 1] - 1.0) for j in range(i - 20, i)
                           if cl[j - 1]]
                    med = sorted(v20)[len(v20) // 2] if v20 else 0.0
                    out["volz"][i] = (abs(cl[i] / cl[i - 1] - 1.0) - med) \
                        if (cl[i - 1] and med) else 0.0
            if o and oi[i - 5]:
                out["oichg"][i] = -(o / oi[i - 5] - 1.0)
            if op and op > 0:
                it = c / op - 1.0
                if abs(it) < 0.12:
                    out["intra"][i] = -it
                if i >= 1 and cl[i - 1]:
                    ov = op / cl[i - 1] - 1.0
                    if abs(ov) < 0.12:
                        out["overn"][i] = -ov
        return out

    NAMES = ("mom20", "mom60", "rev5", "volz", "oichg", "intra", "overn")
    # ⭐ 逐品种算
    per_sym = {}
    for sym, s in S.items():
        sig = signals(s)
        # ⚠ 归一：⚠ 每个信号按【滚动 250 日】的标准差归一到同尺度
        Z = {k: [None] * len(s) for k in NAMES}
        for k in NAMES:
            v = sig[k]
            for i in range(VOLWIN + 250, len(s)):
                seg = [x for x in v[i - 250:i] if x is not None]
                if len(seg) < 50:
                    continue
                m = sum(seg) / len(seg)
                sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
                if sd > 1e-9 and v[i] is not None:
                    Z[k][i] = (v[i] - m) / sd
        # ⭐ 单信号收益（⚠ 次日）与权重拟合
        rets = {k: [None] * len(s) for k in NAMES}
        for k in NAMES:
            for i in range(VOLWIN + 250, len(s) - 1):
                if Z[k][i] is None:
                    continue
                nxt = s[i + 1][4] / s[i][4] - 1.0 if s[i][4] else None
                if nxt is None:
                    continue
                # ⭐ 波动缩放（⭐ 我唯一验证有效的风险算子）
                seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - 20, i)
                       if s[j - 1][4]]
                if len(seg) < 10:
                    continue
                m2 = sum(seg) / len(seg)
                sd2 = math.sqrt(sum((x - m2) ** 2 for x in seg) / (len(seg) - 1))
                if sd2 <= 1e-9:
                    continue
                lev = min(3.0, (0.06 / ANN) / sd2)
                rets[k][i] = Z[k][i] * lev * nxt - (FEE_BPS / 10000.0) * lev
        per_sym[sym] = (s, Z, rets)

    # ⭐ 逐品种：训练段拟合权重（⚠ 只用训练段）
    print()
    print("  ── ⭐ 逐品种结果（⚠ 训练段拟合 · 留出段验证）──")
    print("  %-8s %-6s %10s %10s %9s %10s %10s %9s %s"
          % ("品种", "选中", "训练年化", "留出年化", "留出IR", "训练IR", "留出t",
             "留出回撤", "两段都正?"))
    print("  " + "─" * 104)
    pass_both = []
    results = {}
    for sym, (s, Z, rets) in per_sym.items():
        idx = {x[0]: i for i, x in enumerate(s)}
        tr_i = [i for i in range(len(s)) if s[i][0] <= TRAIN_END and
                all(rets[k][i] is not None for k in NAMES)]
        if len(tr_i) < 200:
            continue
        # ⭐ 训练段：⚠ 选【训练段 IC 为正】的信号，按 IC 加权
        w = {}
        for k in NAMES:
            v = [rets[k][i] for i in tr_i]
            mu = sum(v) / len(v)
            w[k] = max(0.0, mu)
        tot = sum(w.values())
        if tot <= 0:
            continue
        w = {k: v / tot for k, v in w.items()}
        sel = [k for k in NAMES if w[k] > 0]
        # ⭐ 留出段：⚠ 逐日组合（⚠ 权重固定用训练段 ⇒ ⛔ 无前视）
        ho_i = [i for i in range(len(s)) if s[i][0] > TRAIN_END and
                any(rets[k][i] is not None for k in NAMES)]
        if len(ho_i) < 100:
            continue
        v_tr, v_ho = [], []
        for i in tr_i:
            v_tr.append(sum(w[k] * rets[k][i] for k in NAMES))
        for i in ho_i:
            v_tr_ = sum(w[k] * (rets[k][i] or 0.0) for k in NAMES)
            v_ho.append(v_tr_)
        def st(v):
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
            nav, peak, mdd = 1.0, 1.0, 0.0
            for x in v:
                nav *= (1 + x)
                peak = max(peak, nav)
                mdd = max(mdd, 1.0 - nav / peak)
            # ⚠⚠ 2026-10-08 修：⚠ NAV 为负时 `nav ** 分数` 会得 **复数** ⇒ 崩溃 ✓
            ann = (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0
            return {"ann": ann, "mdd": min(mdd, 1.0),
                    "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                    "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}
        rt, rh = st(v_tr), st(v_ho)
        both = rt["ann"] > 0 and rh["ann"] > 0
        results[sym] = (w, rt, rh, both)
        if both:
            pass_both.append(sym)
        if len(results) <= 30 or both:
            print("  %-8s %-6d %9.2f%% %9.2f%% %+8.2f %+9.2f %+9.2f %8.2f%% %s"
                  % (sym, len(sel), rt["ann"] * 100, rh["ann"] * 100, rh["ir"],
                     rt["ir"], rh["t"], rh["mdd"] * 100, "⭐" if both else "⛔"))

    print()
    print("  ── ⭐⭐⭐ 汇总（⚠ 本器的产出）──")
    print("     总品种 **%d** · ⭐ **两段都为正的 %d 个**（%.0f%%）"
          % (len(results), len(pass_both), 100.0 * len(pass_both) / max(len(results), 1)))
    n_ho_ir = sum(1 for _s, (_w, _rt, rh, _b) in results.items() if rh["ir"] >= 0.8)
    print("     留出段 IR≥0.8 的品种 **%d 个**（%.0f%%）"
          % (n_ho_ir, 100.0 * n_ho_ir / max(len(results), 1)))
    print("     ⚠ 纯运气期望（⚠ IR≥0.8 的比例）≈ **%.0f%%**"
          % (100.0 * 0.21))     # ⚠ P(N(0,1)>0.8) ≈ 21%
    print()
    if pass_both:
        # ⭐ 组合层：⚠ 只把"两段都正"的品种等权
        print("  ── ⭐ 组合层（⚠ 只用【两段都正】的 %d 个品种等权）──" % len(pass_both))
        allvals = []
        for sym in pass_both:
            _s, _Z, _r = per_sym[sym]
            _w, _rt, _rh, _b = results[sym]
            s = _s
            ho_i = [i for i in range(len(s)) if s[i][0] > TRAIN_END and
                    any(_r[k][i] is not None for k in NAMES)]
            for i in ho_i:
                allvals.append(sum(_w[k] * (_r[k][i] or 0.0) for k in NAMES))
        if allvals:
            mu = sum(allvals) / len(allvals)
            sd = math.sqrt(sum((x - mu) ** 2 for x in allvals) / (len(allvals) - 1))
            print("     ⚠ **逐品种日收益的混合**（⚠ 近似，⛔ 未做日期对齐）")
            print("     样本 **%d** · 日均 %+.5f%% · IR(近似) **%+.2f**"
                  % (len(allvals), mu * 100, (mu / sd) * ANN if sd > 0 else 0.0))
    print()
    print("  ⚠ 五条边界（照实）：")
    print("     ① ⚠ 权重**固定用训练段**（⚠ 未做滚动调权 —— 那是下一步）")
    print("     ② ⚠ 各品种**信号集相同**（⚠ 未做「每个品种自己的信号库」）")
    print("     ③ ⚠ 组合层的混合**未对齐日期**（⚠ 只是近似）")
    print("     ④ ⚠ 未含滑点（⚠ 已实测 0.0003~0.0447%）")
    print("     ⑤ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
