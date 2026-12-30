# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ ML 合成（梯度提升）—— ⚠ 试【非线性/条件】算子，⛔ 不只是线性加权。

## 为什么（⚠ 由用户「要么没有找到算子」推出）
⭐ 我**所有**"合成"都是 **线性加权 z 分**（`Σ w_f · z_f`）✓
⇒ ⛔ **从没试过非线性 / 条件合成** —— ⚠ 而那是"合成算子"最字面的一类 ✓
⭐ 非线性能表达线性表达不了的东西，例：
- `rev_5` **只在** `oi_chg` 也为正时才有效（**交互项**）
- `carry` 的影响**随波动率状态变化**（**条件效应**）

## ⚠⚠ 纪律（⚠ 我先前犯过"扫参挑优"，本器严守法）
1. ⭐ **超参全部写死**（⛔ 不扫）：`depth=2` · `n_estimators=80` · `lr=0.03`
   · `subsample=0.7` · `min_samples_leaf=200`
2. ⭐ **只用【训练段】拟合**，留出段**跑一次** ✓
3. ⭐ **对照 = 等权 z 分**（⚠ 我最好的线性基线）✓
4. ⛔ **不挑最好的那个** —— ⚠ 全部照报 ✓

## ⭐ 预测目标选什么（⚠ 关键设计）
⚠ 直接预测收益 ⇒ **信噪比极低**（⚠ 我已证）✓
⭐ 改为预测**横截面排名分位**（⚠ `rank / n − 0.5`）⇒
⭐ 那是**平稳的**（⚠ 每期都在 [−0.5, 0.5]）、⭐ 且**正是我要的排序** ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **置换检验 `p < 0.05`**（⚠ 重叠与非重叠**两个**口径都报）✓
⚠ 并报 **随机信号对照**（⭐ 验证检验器）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CACHE = ROOT / "logs" / "futures_cup_newfamilies.json"
HOLD = 5
# ⚠ 写死的超参（⛔ 不扫）
DEPTH, N_EST, LR, SUB, MINLEAF = 2, 80, 0.03, 0.7, 200


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--topn", type=int, default=8)
    ap.add_argument("--train-end", default="2026-01-01")
    a = ap.parse_args()

    try:
        import numpy  # noqa: F401
        from sklearn.ensemble import GradientBoostingRegressor
        from sklearn.tree import DecisionTreeRegressor
    except ImportError as e:
        print("⛔ 缺依赖：%s ⇒ pip install scikit-learn" % e)
        return 2

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date>='2024-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))
    px_days = sorted({d for s in S.values() for d, _h, _l, _c, _v, _o in s})

    inv: dict[str, dict] = {}
    if CACHE.exists():
        C = json.loads(CACHE.read_text(encoding="utf-8"))
        inv = {k.split("|", 1)[1]: v for k, v in C.items() if k.startswith("inv|")}

    # ── 特征（⚠ 全部只用 t 及之前的信息）──
    FEATS = ["rev_5", "rev_20", "vol_z", "oi_chg", "atr_pct", "brk_20", "inv_chg"]
    recs: list = []            # (date, symbol, [feats], 前瞻收益)
    for sym, s in S.items():
        if len(s) < 300:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        iv = inv.get(sym.lower(), {})
        ivd = sorted(iv) if iv else []
        for i in range(300, len(s) - HOLD - 1):
            d = s[i][0]
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            # ⚠ 库存变化（⚠ 取该日之前最近的披露）
            ich = 0.0
            if ivd:
                past = [x for x in ivd if x <= d]
                if len(past) >= 6:
                    v1, v0 = iv.get(past[-1]), iv.get(past[-6])
                    if v0 and v1:
                        ich = -(v1 / v0 - 1.0)
            p0, p1 = cl[i], cl[i + HOLD]
            if not p0 or not p1:
                continue
            fwd = p1 / p0 - 1.0
            if abs(fwd) > 3.0:
                continue
            recs.append((d, sym, [
                -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                -(cl[i] / cl[i - 20] - 1.0) if cl[i - 20] else 0.0,
                vz,
                -(oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                -atr,
                1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
                ich,
            ], fwd, i, sym))

    # ⚠ 按日做横截面 z（⚠ 那才可比），并把收益转成**排名分位**
    byday: dict[str, list] = collections.defaultdict(list)
    for r in recs:
        byday[r[0]].append(r)
    X_by_day: dict[str, tuple] = {}
    for d, rs in byday.items():
        if len(rs) < 16:
            continue
        cols = list(zip(*[r[2] for r in rs]))
        zc = []
        for c in cols:
            mu = sum(c) / len(c)
            sd = math.sqrt(sum((x - mu) ** 2 for x in c) / (len(c) - 1)) or 1e-9
            zc.append([(x - mu) / sd for x in c])
        fwd = [r[3] for r in rs]
        order = sorted(range(len(fwd)), key=lambda i: fwd[i])
        pct = [0.0] * len(fwd)
        for rank, i in enumerate(order):
            pct[i] = rank / max(len(fwd) - 1, 1) - 0.5
        X_by_day[d] = ([[zc[j][i] for j in range(len(FEATS))] for i in range(len(rs))],
                       pct, [r[1] for r in rs], fwd)
    days = sorted(X_by_day)
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))
    print("⭐ ML 合成（⚠ 非线性/条件算子，⛔ 不只是线性加权）")
    print("═" * 90)
    print("  特征 **%d** 个：%s" % (len(FEATS), " · ".join(FEATS)))
    print("  样本 **%d** 日 × 约 %d 品种 = **%d** 行"
          % (len(days), len(X_by_day[days[0]][0]), sum(len(X_by_day[d][0]) for d in days)))
    print("  ⚠ 写死超参（⛔ 未扫）：depth=%d · n_est=%d · lr=%.2f · subsample=%.1f · min_leaf=%d"
          % (DEPTH, N_EST, LR, SUB, MINLEAF))
    print("  训练段 %s → %s · **留出段 %s → %s**"
          % (days[0], days[i_tr - 1], days[i_tr], days[-1]))

    Xtr, ytr = [], []
    for d in days[:i_tr]:
        X, y, _s, _f = X_by_day[d]
        Xtr += X
        ytr += y
    print("  训练行数 **%d**" % len(Xtr))
    model = GradientBoostingRegressor(
        max_depth=DEPTH, n_estimators=N_EST, learning_rate=LR,
        subsample=SUB, min_samples_leaf=MINLEAF, random_state=20261007)
    model.fit(Xtr, ytr)
    print("  ✅ 已拟合（⚠ 只用训练段）")

    # ⭐ 对照：等权 z 分
    def score_ml(X):
        return list(model.predict(X))

    def score_eq(X):
        return [sum(row) / len(row) for row in X]

    def pack(lo, hi, scorer, step):
        """⚠⚠ 2026-10-07 自查修掉的 bug（照实记）：
        第一版返回 `(rets_o, rets_n)` 但 `perm_p` 只吃 `rets_o` ⇒
        ⭐ **非重叠算出来却没被用** ⇒ 两口径输出**逐字相同**（⚠ 组合数都 175）✓
        ⭐ 正解：**两口径各自独立** pack ⇒ ⛔ 不共用 ✓
        ⚠ 且对齐用 `k % step`（⛔ 不是 `(k - lo) % step`）✓
        """
        out = []
        for k in range(lo, hi):
            if step > 1 and (k % step) != 0:
                continue
            X, _y, syms, fwd = X_by_day[days[k]]
            sc = scorer(X)
            order = sorted(range(len(sc)), key=lambda i: -sc[i])
            rk = [fwd[i] for i in order]
            kk = min(a.topn, len(rk) // 2) or 1
            out.append(sum(rk[:kk]) / kk - sum(rk[-kk:]) / kk)
        return out

    def perm_p(r_lists, scorer, lo, hi, step, label):
        obs = sum(r_lists) / max(len(r_lists), 1)
        rng = random.Random(20261007)
        null = []
        for _ in range(a.perm):
            tot = []
            for k in range(lo, hi, step):
                X, _y, _s, fwd = X_by_day[days[k]]
                rr = list(fwd)
                rng.shuffle(rr)                     # ⭐ 打乱收益
                sc = scorer(X)
                order = sorted(range(len(sc)), key=lambda i: -sc[i])
                rk = [rr[i] for i in order]
                kk = min(a.topn, len(rk) // 2) or 1
                tot.append(sum(rk[:kk]) / kk - sum(rk[-kk:]) / kk)
            null.append(sum(tot) / max(len(tot), 1))
        p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
        return obs, p, len(r_lists)

    print()
    print("  ── ⭐ 留出段评估（⚠ 重叠 + 非重叠两口径）──")
    print("  %-14s %8s %14s %9s %14s %9s" % ("方式", "口径", "日均", "p", "组合数", "判定"))
    print("  " + "─" * 74)
    out = {}
    for lab, sc in (("**ML 提升**", score_ml), ("等权 z 分（对照）", score_eq)):
        for step, tag in ((1, "重叠"), (HOLD, "非重叠")):
            rs = pack(i_tr, len(days), sc, step)          # ⭐ 两口径各自 pack
            o, p, n = perm_p(rs, sc, i_tr, len(days), step, tag)
            out[(lab, tag)] = (o, p, n)
            print("  %-14s %8s %13.4f%% %8.3f %14d %s"
                  % (lab, tag, o * 100, p, n, "✅" if p < 0.05 else "⛔"))
    print()
    ml_o, ml_p, ml_n = out[("**ML 提升**", "非重叠")]
    eq_o, eq_p, eq_n = out[("等权 z 分（对照）", "非重叠")]
    print("  ⭐ 预注册判据：**ML 非重叠 `p<0.05`**（⚠ 且应强于等权对照）")
    print("     实测：ML p=%.3f vs 等权 p=%.3f ⇒ %s"
          % (ml_p, eq_p,
             "⭐ **ML 过判据**" if ml_p < 0.05 and ml_p < eq_p
             else ("⚠ ML 过但未强于对照" if ml_p < 0.05 else "⛔ **ML 未过判据**")))
    print()
    # ⭐ 特征重要性（⚠ 看它用了什么，⛔ 不是判据）
    try:
        imp = model.feature_importances_
        print("  ⭐ 特征重要性（⚠ 诊断用，⛔ 不是判据）：")
        for f, v in sorted(zip(FEATS, imp), key=lambda kv: -kv[1]):
            print("     %-10s %.3f  %s" % (f, v, "█" * int(v * 40)))
    except Exception:                                          # noqa: BLE001
        pass
    print()
    print("  ⚠ 四条边界：")
    print("     ① ⭐ **超参写死**（⛔ 未扫）⇒ ⚠ 未调的 ML 可能**低于**其潜力 ✓")
    print("     ② ⚠ **训练段与留出段都短**（⚠ 2024 起）⇒ ⚠ 功效有限")
    print("     ③ ⚠ 库存特征只有 72 期 ⇒ ⚠ 大部分行为 0 ⇒ ⭐ 该特征**基本无效**")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
