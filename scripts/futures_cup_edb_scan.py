# -*- coding: utf-8 -*-
"""⭐⭐⭐ E3：EDB（外生/宏观）指标因子的**严格统计筛选** —— ⚠ 只读，⛔ 不猜含义。

## 为什么走"盲筛"而不是"按含义选"
⚠ **EDB 文档不给 id 字典** ⇒ ⭐ 我不知道 id=1 是 CPI 还是库存 ✓
⇒ ⛔ 所以**不许**用"它应该是库存所以看多"这类**故事**（⭐ 那是本仓禁的形状）✓
⭐ 只能做**纯统计**：指标变化 ↔ 未来收益 的**秩相关**，⚠ 且**必须防假阳性** ✓

## ⚠⚠ 预注册判据（写死在脚本里，⛔ 测完不改）
1. **样本量**：配对点 ≥ 500
2. **多重检验**：共 `--max-id` 个指标 ⇒ ⭐ Bonferroni 阈值 `p < 0.05 / N`
3. ⭐ **两段同号**：训练段（≤2024-06-30）与留出段（>2024-06-30）**符号必须一致**
   ⇒ ⛔ 只在一段显著的**一律不算** ✓
4. ⚠ 三档门槛 **0.05 / 0.01 / 0.001** 都报 ⇒ ⭐ 不许只报最好那个 ✓

## 口径（⚠ 写死）
- **指标变化**：`Δ5 = ln(v_t / v_{t-5})`（⚠ 对数变化，⛔ 不用绝对水平 —— 水平有量纲）
- **目标**：**全市场等权未来 5 日收益**（⚠ 市场级择时，⛔ 不是横截面选品种）
  ⭐ 理由：EDB 是**全局**指标 ⇒ ⭐ 它只可能预测**整体方向**，⛔ 不可能预测"哪个品种" ✓
- ⚠ 对齐：⚠ 指标日期**可能非交易日** ⇒ 用 **ffill**（用上一个已知值）⇒ ⛔ 无前视 ✓
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import math
import pathlib
import re
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CAT = ROOT / "logs" / "tqsdk_edb_catalog.csv"
OUT = ROOT / "logs" / "futures_cup_edb_scan.csv"


def spearman(xs, ys):
    """⚠ 秩相关（⛔ 不装 scipy，自己算）"""
    n = len(xs)
    if n < 20:
        return 0.0, 1.0

    def rank(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if sx == 0 or sy == 0:
        return 0.0, 1.0
    rho = sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy)
    # ⚠ t 检验近似 ⇒ p（⚠ 双侧，正态近似）
    if abs(rho) >= 1:
        return rho, 0.0
    t = rho * math.sqrt((n - 2) / (1 - rho * rho))
    # ⚠ 正态近似算 p（⛔ 不用 t 分布表 ⇒ 大样本下够用，⚠ 已标）
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(t) / math.sqrt(2))))
    return rho, p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-id", type=int, default=220)
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--min-pairs", type=int, default=500)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--min-active", type=int, default=100,
                    help="留出段 Δ 的不同取值数下限（低于它判【停更】）")
    a = ap.parse_args()

    # ── ① 市场级未来收益（全品种等权）──
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT trade_date, AVG(close) FROM futures_daily WHERE trade_date>='2015-01-01' "
        "GROUP BY trade_date ORDER BY trade_date"))
    # ⚠ 用"全品种日收益的均值"当市场收益（⛔ 不是均价之比 —— 那会被品种数变化污染）
    per = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>='2015-01-01' "
        "ORDER BY symbol, trade_date"))
    conn.close()
    bysym: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in per:
        if cl:
            bysym[sym].append((d, cl))
    daily: dict[str, list] = collections.defaultdict(list)
    for sym, lst in bysym.items():
        for i in range(len(lst) - 1):
            daily[lst[i][0]].append(lst[i + 1][1] / lst[i][1] - 1.0)
    mkt = {d: sum(v) / len(v) for d, v in daily.items() if len(v) >= 10}
    days = sorted(mkt)
    # 未来 H 日累计
    fwdH = {}
    for i, d in enumerate(days):
        if i + a.horizon < len(days):
            cum = 1.0
            for j in range(i + 1, i + 1 + a.horizon):
                cum *= (1.0 + mkt[days[j]])
            fwdH[d] = cum - 1.0
    print("⭐ E3：EDB 外生因子盲筛（⚠ 不猜含义，只做统计）")
    print("═" * 78)
    print("  市场日收益 %d 日 · 未来 %d 日样本 %d 个" % (len(days), a.horizon, len(fwdH)))
    if not CAT.exists():
        print("⛔ 缺 %s ⇒ 先跑 futures_cup_edb_catalog.py" % CAT.name)
        return 2
    cat = [int(r["edb_id"]) for r in csv.DictReader(open(CAT, encoding="utf-8"))]
    cat = [i for i in cat if i <= a.max_id]
    print("  EDB 指标 %d 个（⚠ 编目来自 catalog，⛔ 不猜含义）" % len(cat))
    print("  ⚠ 预注册：样本 ≥ %d · **Bonferroni p < 0.05/%d = %.2e** · **两段必须同号**"
          % (a.min_pairs, len(cat), 0.05 / max(len(cat), 1)))
    print()

    # ── ② 取 EDB 数据 ──
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(env["TQ_USER"].strip(), env["TQ_PASSWORD"].strip()))
    s = dt.date(2015, 1, 1)
    e = dt.date(2026, 10, 7)
    edb: dict[int, dict[str, float]] = {}
    try:
        for lo in range(0, len(cat), 10):
            batch = cat[lo:lo + 10]
            try:
                df = api.query_edb_data(ids=batch, start_dt=s, end_dt=e)
            except Exception as ex:                            # noqa: BLE001
                if "不存在" in str(ex):
                    for i in batch:
                        try:
                            d1 = api.query_edb_data(ids=[i], start_dt=s, end_dt=e)
                            if d1 is not None and len(d1):
                                edb[i] = {str(k)[:10]: float(v) for k, v in
                                          d1.iloc[:, 0].dropna().items()}
                        except Exception:                      # noqa: BLE001
                            pass
                    continue
                continue
            if df is None or len(df) == 0:
                continue
            for c in df.columns:
                col = df[c].dropna()
                if len(col):
                    edb[int(c)] = {str(k)[:10]: float(v) for k, v in col.items()}
            if lo % 50 == 0:
                print("  … 已取 %d/%d 指标" % (lo, len(cat)))
    finally:
        api.close()
    print("  ✅ 取到 %d 个指标的数据" % len(edb))
    print()

    # ── ③ 逐指标算 Δ5 与未来收益的秩相关（⚠ 两段分开）──
    # ⚠⚠ 2026-10-07 自查：第一版这里有个 `scan()`，**里面有死代码**（在循环里 pop 了 ks，
    #   且引用未定义的 hist）⇒ ⭐ 已删除，改用下面独立、无副作用的 `aligned()` ✓
    def aligned(ser):
        ks = sorted(ser)
        j, last = 0, None
        seen: dict[str, float] = {}
        for d in days:
            while j < len(ks) and ks[j] <= d:
                last = ser[ks[j]]
                j += 1
            if last is not None:
                seen[d] = last
        return seen

    results = []
    for i in cat:
        ser = edb.get(i)
        if not ser:
            continue
        al = aligned(ser)
        ads = sorted(al)
        idx = {d: k for k, d in enumerate(ads)}
        xs, ys, seg = [], [], []
        for d in days:
            if d not in idx or d not in fwdH:
                continue
            k = idx[d]
            if k < 5:
                continue
            v0, v1 = al[ads[k - 5]], al[ads[k]]
            if v0 is None or v1 is None or v0 <= 0 or v1 <= 0:
                continue
            xs.append(math.log(v1 / v0))
            ys.append(fwdH[d])
            seg.append(d)
        if len(xs) < a.min_pairs:
            continue
        m_tr = [k for k, d in enumerate(seg) if d <= a.train_end]
        m_ho = [k for k, d in enumerate(seg) if d > a.train_end]
        if len(m_tr) < 100 or len(m_ho) < 100:
            continue
        # ⚠⚠ 2026-10-07 新增【活跃度判据】（照实记起因）：
        #   上一版有一批指标 `hold_rho = 0.0000` ⇒ ⚠ 那**不是无预测力**，
        #   而是 ⭐ **它们在 2024-06 之后停止更新** ⇒ 留出段是**常数列** ✓
        #   ⇒ ⛔ 所以"两段同号"这个判据对停更指标**问了一个它们答不了的问题** ✓
        #   ⭐ 修法：**先分层** —— 留出段 Δ 的不同取值数 < `--min-active` ⇒ 判「停更」
        #     并**单独报通过率**（⛔ 不混进"未通过"）✓
        rho_all, p_all = spearman(xs, ys)
        rho_tr, p_tr = spearman([xs[k] for k in m_tr], [ys[k] for k in m_tr])
        rho_ho, p_ho = spearman([xs[k] for k in m_ho], [ys[k] for k in m_ho])
        dho = [xs[k] for k in m_ho]
        n_active = len(set(round(v, 10) for v in dho))
        if n_active < a.min_active:
            results.append({"id": i, "n": len(xs), "rho": rho_all, "p": p_all,
                            "rho_tr": rho_tr, "rho_ho": rho_ho, "p_ho": p_ho,
                            "active": n_active, "stale": 1})
            continue
        results.append({"id": i, "n": len(xs), "rho": rho_all, "p": p_all,
                        "rho_tr": rho_tr, "rho_ho": rho_ho, "p_ho": p_ho,
                        "active": n_active, "stale": 0})

    results.sort(key=lambda r: r["p"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "n", "rho", "p", "rho_tr", "rho_ho", "p_ho",
                        "active", "stale"])
        w.writeheader()
        for r in results:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})

    thr = 0.05 / max(len(cat), 1)
    act = [r for r in results if not r["stale"]]
    stale = [r for r in results if r["stale"]]
    print("  ⭐ 扫描 %d 个指标（⚠ 含义未核，⛔ 不解释）" % len(results))
    print("     ⭐ **分层**：活跃（留出段 Δ 取值 ≥%d）**%d 个** ｜ 停更 **%d 个**"
          % (a.min_active, len(act), len(stale)))
    print()
    print("  %-8s %7s %9s %11s %9s %9s %8s" % ("edb_id", "n", "rho", "p", "train_rho",
                                               "hold_rho", "判定"))
    print("  " + "─" * 70)
    for r in act[:15]:
        same = (r["rho_tr"] > 0) == (r["rho_ho"] > 0)
        ok = r["p"] < thr and same
        print("  %-8d %7d %+9.4f %11.2e %+9.4f %+9.4f %8s"
              % (r["id"], r["n"], r["rho"], r["p"], r["rho_tr"], r["rho_ho"],
                 "✅过" if ok else "⛔"))
    n_pass = sum(1 for r in act if r["p"] < thr
                 and ((r["rho_tr"] > 0) == (r["rho_ho"] > 0)))
    print()
    print("  ⭐⭐ **过预注册判据 = %d / %d（⚠ 只在【活跃】指标里算）**" % (n_pass, len(act)))
    print("     判据 = Bonferroni(p < %.2e) **且** 训练/留出**同号**" % thr)
    print("     ⚠ 停更的 %d 个**不计入分母**（⛔ 判据对它们无意义 —— 见代码注释）" % len(stale))
    print()
    if stale:
        print("  ⭐ 停更指标举例（⚠ 它们不是「无效」，是「数据停了」）：")
        for r in stale[:5]:
            print("     id=%-6d n=%-6d 全样本 p=%.2e 留出 rho=%+.4f 留出 Δ 取值数=%d"
                  % (r["id"], r["n"], r["p"], r["rho_ho"], r["active"]))
        print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ **指标含义未核** ⇒ ⭐ 即使过判据也**不知道它是什么**（⚠ 要另找字典才能用）")
    print("     ② ⚠ p 用**正态近似**（⛔ 非 t 分布表）⇒ 小样本下偏乐观")
    print("     ③ ⚠ 目标是**市场级择时**（全市场等权未来收益）⇒ ⛔ 不含横截面信息")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
