# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 跨品种价差（spread / pairs）—— ⭐ 天然市场中性，⚠ 我一次都没测过。

## 为什么（⚠ 缺口盘点里价值最高的一项）
⭐ 我测过的**全是【方向性】**（⚠ 单品种或横截面选品）✓
⇒ ⛔ **"同板块内两个有经济联系的品种，价差偏离后回归"完全没测过** ✓
⭐ 而它**天然满足**政策要的「**中性、可对冲、⛔ 非方向性押注**」✓

## 配对（⚠ 写死，⛔ 不搜）
⭐ **同板块 + 有经济联系**（⚠ 依据是**产业常识**，⛔ 不是数据挖掘）：
| 对 | 经济联系 |
|---|---|
| `rb` / `hc` | ⭐ 螺纹钢 vs 热卷（**同源钢材**，同一炉料） |
| `y` / `p` | ⭐ 豆油 vs 棕榈油（**食用油替代**） |
| `OI` / `y` | ⭐ 菜油 vs 豆油（**食用油替代**） |
| `m` / `RM` | ⭐ 豆粕 vs 菜粕（**饲料蛋白替代**） |
| `m` / `y` | ⭐ 豆粕 vs 豆油（**同压榨产物**，⚠ 强负相关） |
| `c` / `cs` | ⭐ 玉米 vs 玉米淀粉（**上下游**） |
| `j` / `jm` | ⭐ 焦炭 vs 焦煤（**上下游**） |
| `AP` / `CJ` | ⭐ 苹果 vs 红枣（⚠ 同生鲜，⚠ 联系弱） |
| `FG` / `SA` | ⭐ 玻璃 vs 纯碱（**上下游**：纯碱是玻璃原料） |
| `cu` / `al` | ⚠ 铜 vs 铝（⚠ 同有色，⚠ 联系弱） |
| `sc` / `fu` | ⭐ 原油 vs 燃油（**上下游**） |
| `TA` / `EG` | ⭐ PTA vs 乙二醇（**同聚酯链**） |
| `PP` / `L` | ⭐ 聚丙烯 vs 塑料（**同聚烯烃**） |
| `SF` / `SM` | ⭐ 硅铁 vs 锰硅（**同铁合金**） |
| `ni` / `ss` | ⭐ 镍 vs 不锈钢（**上下游**：镍是不锈钢原料） |

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **信号**：`z(价差比的对数)` ⇒ `z > 阈值` **做空价差**、`z < −阈值` **做多价差**
- ⚠ 阈值 `|z| ∈ {1.0, 1.5, 2.0}`（⚠ **全报，⛔ 不挑**）
- ⭐ **仓位**：**等名义**两条腿（⚠ 各 50%）⇒ ⭐ **净敞口 ≈0** ✓
- ⭐ 持有 `H ∈ {5, 10, 20}`（⚠ **全报**）
- ⚠ **成本**：⚠ **两条腿 × 换手 × 双边 × 实测费率 0.70 bps** ✓
- ⚠ **回看窗** `60` 日（⚠ 写死）

## ⚠ 预注册判据（⚠ 纪律：**至少两个组合都要好**才许报）
⭐ ①**年化 >6%** ②**回撤 ≤6%** ③**非重叠 `p<0.05`**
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
LOOKBACK = 60
PAIRS = [
    ("rb", "hc"), ("y", "p"), ("OI", "y"), ("m", "RM"), ("m", "y"),
    ("c", "cs"), ("j", "jm"), ("AP", "CJ"), ("FG", "SA"), ("cu", "al"),
    ("sc", "fu"), ("TA", "EG"), ("PP", "L"), ("SF", "SM"), ("ni", "ss"),
]
THRESH = [1.0, 1.5, 2.0]
HOLDS = [5, 10, 20]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--train-end", default="2025-07-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, dict] = collections.defaultdict(dict)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S[sym.lower()][d] = cl
    print("⭐ 跨品种价差（⚠ 天然市场中性，⚠ 我一次都没测过）")
    print("═" * 92)
    print("  配对 **%d** 对（⚠ **写死**：同板块 + 产业联系，⛔ 不搜）" % len(PAIRS))
    print("  ⚠ 阈值 |z| ∈ %s · 持有 H ∈ %s · 回看 %d 日 · ⭐ **全报，⛔ 不挑**"
          % (THRESH, HOLDS, LOOKBACK))
    print("  ⚠ 成本：**两条腿 × 换手 × 双边 × %.2f bps**" % FEE_BPS)
    print()

    # ⚠ 检查配对可用性
    usable = []
    for x, y in PAIRS:
        xl, yl = x.lower(), y.lower()
        if xl in S and yl in S:
            common = set(S[xl]) & set(S[yl])
            if len(common) >= LOOKBACK + max(HOLDS) + 10:
                usable.append((xl, yl, len(common)))
    print("  可用配对 **%d / %d**" % (len(usable), len(PAIRS)))
    for x, y, n in usable:
        print("     %-6s / %-6s  共同交易日 **%d**" % (x, y, n))
    print()

    def run(thresh: float, hold: int):
        """⚠ 返回 (每日净收益列表, 每日换手)"""
        per_day: dict[str, list] = collections.defaultdict(list)
        turn_day: dict[str, float] = collections.defaultdict(float)
        n_trade = 0
        for x, y, _n in usable:
            sx, sy = S[x], S[y]
            ds = sorted(set(sx) & set(sy))
            if len(ds) < LOOKBACK + hold + 5:
                continue
            ls = [math.log(sx[d] / sy[d]) for d in ds]
            prev = 0.0
            for i in range(LOOKBACK, len(ds) - hold):
                seg = ls[i - LOOKBACK:i]
                mu = sum(seg) / len(seg)
                sd = math.sqrt(sum((v - mu) ** 2 for v in seg) / (len(seg) - 1))
                if sd <= 1e-9:
                    continue
                z = (ls[i] - mu) / sd
                if abs(z) < thresh:
                    pos = 0.0
                else:
                    # ⭐ z 高 ⇒ 价差贵 ⇒ **做空价差**（空 x、多 y）
                    pos = -1.0 if z > 0 else 1.0
                # ⭐ 两条腿各 50% 名义 ⇒ 组合收益 = pos × (rx − ry) / 2
                d0, d1 = ds[i], ds[i + hold]
                if not sx[d0] or not sy[d0] or not sx[d1] or not sy[d1]:
                    continue
                rx = sx[d1] / sx[d0] - 1.0
                ry = sy[d1] / sy[d0] - 1.0
                if abs(rx) > 3.0 or abs(ry) > 3.0:
                    continue
                per_day[d0].append(pos * (rx - ry) / 2.0)
                # ⚠ 换手：⚠ 每 H 日一次进出 ⇒ 换手 ≈ 2 × |pos| / H（⚠ 两条腿）
                turn_day[d0] += (2.0 * abs(pos) / hold) * 2.0
                if pos != prev:
                    n_trade += 1
                prev = pos
        return per_day, turn_day, n_trade

    print("  ── ⭐ 全组合扫描（⚠ 全报，⛔ 不挑）──")
    print("  %-7s %-6s %8s %12s %11s %11s %9s %9s"
          % ("阈值", "H", "组合日", "日均(净)", "年化", "最大回撤", "换手", "交易数"))
    print("  " + "─" * 84)
    store = {}
    for th in THRESH:
        for hold in HOLDS:
            pd_, td_, nt = run(th, hold)
            ds = sorted(pd_)
            if len(ds) < 60:
                print("  %-7.1f %-6d ⛔ 样本不足（%d）" % (th, hold, len(ds)))
                continue
            vals, turns = [], []
            for d in ds:
                gross = sum(pd_[d]) / len(pd_[d])
                cost = (td_[d] / len(pd_[d])) * FEE_BPS / 10000.0
                vals.append(gross - cost)
                turns.append(td_[d] / len(pd_[d]))
            nav, peak, mdd = 1.0, 1.0, 0.0
            for v in vals:
                nav *= (1 + v)
                peak = max(peak, nav)
                mdd = max(mdd, 1.0 - nav / peak)
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1))
            ann = nav ** (250.0 / len(vals)) - 1.0
            store[(th, hold)] = (ds, vals)
            print("  %-7.1f %-6d %8d %11.4f%% %10.2f%% %10.2f%% %9.2f %9d"
                  % (th, hold, len(vals), mu * 100, ann * 100, mdd * 100,
                     sum(turns) / len(turns), nt))

    print()
    print("  ── ⭐ 留出段 + 置换（⚠ %s 之后）──" % a.train_end)
    rng = random.Random(20261007)
    print("  %-7s %-6s %8s %12s %11s %11s %9s %9s"
          % ("阈值", "H", "观测", "日均", "年化", "最大回撤", "t", "置换 p"))
    print("  " + "─" * 84)
    ho = {}
    for (th, hold), (ds, vals) in sorted(store.items()):
        k0 = next((k for k, d in enumerate(ds) if d > a.train_end), len(ds))
        # ⚠ 非重叠：⚠ 每 hold 取一点
        idx = list(range(k0, len(ds), hold))
        v = [vals[i] for i in idx]
        if len(v) < 15:
            print("  %-7.1f %-6d ⛔ 留出样本不足（%d）" % (th, hold, len(v)))
            continue
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / (len(v) * hold)) - 1.0
        # ⭐ 置换：⚠ 打乱每日**收益的符号**
        tgt = [abs(x) for x in v]
        null = []
        for _ in range(a.perm):
            sgn = [1.0 if rng.random() < 0.5 else -1.0 for _ in v]
            null.append(sum(s * t for s, t in zip(sgn, tgt)) / len(v))
        p = (sum(1 for x in null if x >= mu) + 1) / (a.perm + 1)
        ho[(th, hold)] = {"ann": ann, "mdd": mdd, "p": p, "t":
                          mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}
        print("  %-7.1f %-6d %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (th, hold, len(v), mu * 100, ann * 100, mdd * 100,
                 ho[(th, hold)]["t"], p, "✅" if p < 0.05 else "⛔"))

    print()
    print("  ── ⭐⭐ 预注册判据（⚠ 纪律：**至少两个组合都要好**才许报）──")
    ok = [(k) for k, r in ho.items()
          if r["ann"] > 0.06 and r["mdd"] <= 0.06 and r["p"] < 0.05]
    sig = [k for k, r in ho.items() if r["p"] < 0.05]
    print("     通过全部三条：**%s**" % (ok if ok else "⛔ 无"))
    print("     `p<0.05` 的组合：**%d 个**（共 %d 个）⇒ %s"
          % (len(sig), len(ho),
             "⚠ 超过期望(5%%) ⇒ 值得看" if len(sig) > 0.05 * len(ho) * 2 else "⛔ 与运气相当"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **配对是写死的**（⚠ 产业常识，⛔ 非数据挖掘）⇒ ⚠ 但**选对本身含主观** ✓")
    print("     ② ⚠ 换手是**估算**（⚠ 按 pos 变化 + H 摊）⇒ ⚠ 非逐日精确")
    print("     ③ ⚠ 未做**配对稳定性检查**（⚠ 有些配对可能已结构改变）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
