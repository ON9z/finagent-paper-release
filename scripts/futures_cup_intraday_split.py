# -*- coding: utf-8 -*-
"""⭐⭐⭐ 日内 / 隔夜收益分解 —— ⚠ 我一直把两者【混在一起】用。

## 为什么这是真缺口（⚠ 缺口盘点）
⭐ 我全部脚本的信号都是 **`收盘_t / 收盘_{t-1} − 1`** ⇒
⛔ **那等于【日内 + 隔夜】的合体** ✓
⇒ ⭐ 而**两者的成因不同**：
| 段 | 时间 | 常见解释 |
|---|---|---|
| ⭐ **隔夜** | 昨收 → 今开 | ⚠ **信息驱动**（⚠ 外盘、夜盘、公告） |
| ⭐ **日内** | 今开 → 今收 | ⚠ **交易驱动**（⚠ 情绪、追涨、流动性） |
⇒ ⭐ **所以它们对次日的预测力**很可能**不同号** ✓
⚠ 而**我一次都没拆开过** ✓

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **两个信号**（⚠ 都报，⛔ 不挑）：
  - `intraday_rev` = **−（今开→今收）**（⭐ 日内追涨 ⇒ 次日反转）
  - `overnight_mom` = **+（昨收→今开）**（⭐ 隔夜信息 ⇒ 次日延续）
- ⭐ **组合**：横截面 **TOPN 多 / TOPN 空**（⚠ 我验证过的构造）
- ⭐ **持有**：⚠ **1 日**（⚠ 拆分的意义在短周期）
- ⭐ **成本**：⚠ 换手 × 双边 × 实测费率 0.70 bps ✓
- ⭐ **数据质量闸**：⚠ 剔 `|任一段| > 12%` 的坏点 ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **非重叠 `p<0.05`** ⇒ ⚠ 且**两个信号都报**，⛔ 不许只报好的那个 ✓
"""
from __future__ import annotations

import argparse
import collections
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
FEE_BPS = 0.70
TOPN = 8


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=300)
    ap.add_argument("--train-end", default="2025-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    n_miss = 0
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        if op is None or op <= 0:
            n_miss += 1
            continue
        S.setdefault(sym, []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    print("⭐ 日内 / 隔夜收益分解（⚠ 我一直混着用）")
    print("═" * 92)
    print("  品种 **%d** · 交易日 **%d**（%s → %s）" % (len(S), len(days),
                                                      days[0], days[-1]))
    print("  ⚠ **开盘价缺失 %d 行**（⚠ 已剔除 ⇒ ⚠ 样本略减）" % n_miss)

    # ⭐ 逐日逐品种：两段收益
    intra: dict[str, dict[str, float]] = collections.defaultdict(dict)
    over: dict[str, dict[str, float]] = collections.defaultdict(dict)
    n_bad = 0
    for sym, s in S.items():
        for i in range(1, len(s) - 1):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if not pc or not op:
                continue
            ov = op / pc - 1.0                 # ⭐ 隔夜
            it = cl / op - 1.0                 # ⭐ 日内
            if abs(ov) > 0.12 or abs(it) > 0.12:
                n_bad += 1
                continue                       # ⚠ 闸 1：数据质量
            over[d][sym] = ov
            intra[d][sym] = it
    print("  ⚠ 闸 1：剔 `|任一段|>12%%` 坏点 **%d** 个" % n_bad)

    # ⭐ 次日收益（⚠ 收盘→收盘，⚠ 那是要预测的东西）
    def next_ret(sym, d):
        s = S[sym]
        idx = {x[0]: i for i, x in enumerate(s)}
        i = idx.get(d)
        if i is None or i + 1 >= len(s):
            return None
        p0, p1 = s[i][4], s[i + 1][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def zscore(m: dict) -> dict:
        if len(m) < 16:
            return {}
        vals = list(m.values())
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
        return {k: (v - mu) / sd for k, v in m.items()}

    # ⭐ 两个信号
    SIGS = {
        "intraday_rev": lambda d: {s: -v for s, v in zscore(intra.get(d, {})).items()},
        "overnight_mom": lambda d: zscore(over.get(d, {})),
        "combo_both": None,      # ⚠ 特殊处理：两者相加
    }

    def combo(d):
        zi = {s: -v for s, v in zscore(intra.get(d, {})).items()}
        zo = zscore(over.get(d, {}))
        out: dict[str, float] = collections.defaultdict(float)
        for s, v in zi.items():
            out[s] += v
        for s, v in zo.items():
            out[s] += v
        return dict(out)

    print()
    print("  ── ⭐ 逐个信号（⚠ 全报，⛔ 不挑）──")
    print("  %-16s %8s %12s %11s %11s %9s %9s"
          % ("信号", "观测", "日均(净)", "年化", "最大回撤", "t", "置换 p"))
    print("  " + "─" * 78)
    rng = random.Random(20261007)
    res = {}
    for name in ("intraday_rev", "overnight_mom", "combo_both"):
        vals = []
        dates = []
        for d in days:
            m = combo(d) if name == "combo_both" else SIGS[name](d)
            if len(m) < 2 * TOPN:
                continue
            order = sorted(m, key=lambda s: -m[s])
            rr = [r for s in order[:TOPN] for r in [next_ret(s, d)] if r is not None]
            rs = [r for s in order[-TOPN:] for r in [next_ret(s, d)] if r is not None]
            if len(rr) < TOPN or len(rs) < TOPN:
                continue
            gross = sum(rr) / len(rr) - sum(rs) / len(rs)
            # ⭐ 成本：⚠ 每日全量重构 ⇒ 换手 1.0 每条腿
            cost = 2 * FEE_BPS / 10000.0
            vals.append(gross - cost)
            dates.append(d)
        if len(vals) < 60:
            print("  %-16s ⛔ 样本不足（%d）" % (name, len(vals)))
            continue
        # ⚠ 留出段
        k0 = next((k for k, d in enumerate(dates) if d > a.train_end), len(dates))
        v_ho = vals[k0:]
        if len(v_ho) < 30:
            print("  %-16s ⛔ 留出段样本不足（%d）" % (name, len(v_ho)))
            continue
        mu = sum(v_ho) / len(v_ho)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v_ho) / (len(v_ho) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v_ho:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / len(v_ho)) - 1.0
        # ⭐ 置换：⚠ 打乱收益
        tgt = [abs(x) + 2 * FEE_BPS / 10000.0 for x in v_ho]
        null = []
        for _ in range(a.perm):
            sg = [1.0 if rng.random() < 0.5 else -1.0 for _ in v_ho]
            null.append(sum(s * t for s, t in zip(sg, tgt)) / len(v_ho)
                        - 2 * FEE_BPS / 10000.0)
        p = (sum(1 for x in null if x >= mu) + 1) / (a.perm + 1)
        res[name] = {"mu": mu, "ann": ann, "mdd": mdd, "p": p,
                     "t": mu / (sd / math.sqrt(len(v_ho))) if sd > 0 else 0.0,
                     "n": len(v_ho)}
        print("  %-16s %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (name, len(v_ho), mu * 100, ann * 100, mdd * 100,
                 res[name]["t"], p, "✅" if p < 0.05 else "⛔"))

    print()
    print("  ── ⭐ 全样本（⚠ 供对照）──")
    for name in ("intraday_rev", "overnight_mom"):
        vals = []
        for d in days:
            m = SIGS[name](d)
            if len(m) < 2 * TOPN:
                continue
            order = sorted(m, key=lambda s: -m[s])
            rr = [r for s in order[:TOPN] for r in [next_ret(s, d)] if r is not None]
            rs = [r for s in order[-TOPN:] for r in [next_ret(s, d)] if r is not None]
            if len(rr) < TOPN or len(rs) < TOPN:
                continue
            vals.append(sum(rr) / len(rr) - sum(rs) / len(rs) - 2 * FEE_BPS / 10000.0)
        if len(vals) >= 60:
            mu = sum(vals) / len(vals)
            nav = 1.0
            for x in vals:
                nav *= (1 + x)
            print("     %-16s 观测 %4d · 日均 %+.4f%% · 年化 %+.2f%%"
                  % (name, len(vals), mu * 100, (nav ** (250.0 / len(vals)) - 1) * 100))

    print()
    print("  ── ⭐⭐ 预注册判据 ──")
    ok = [k for k, r in res.items() if r["p"] < 0.05]
    print("     `p<0.05` 的信号：**%s**（%d / %d）" % (ok if ok else "⛔ 无",
                                                      len(ok), len(res)))
    print("     ⭐ 通过全部三条（年化>6%% · 回撤≤6%% · p<0.05）：**%s**"
          % ([k for k, r in res.items()
              if r["ann"] > 0.06 and r["mdd"] <= 0.06 and r["p"] < 0.05] or "⛔ 无"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **开盘价是日线的 `open`**（⚠ 商品有夜盘 ⇒ ⚠ 「隔夜」含夜盘段）✓")
    print("     ② ⚠ 持有 **1 日** ⇒ ⚠ 成本占比最高（⚠ 换手 1.0/日 ⇒ 年成本 3.5%）")
    print("     ③ ⚠ 样本 **%d 日**（⚠ 留出段仅 %d）⇒ ⚠ 功效有限 ✓"
          % (len(days), len([d for d in days if d > a.train_end])))
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
