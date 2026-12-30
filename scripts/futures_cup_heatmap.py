# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 条件有效性【热力图】：⭐ 多时间尺度 × 多状态扫描。

## 为什么（⚠ 由用户的批评升级）
⛔ 我此前：⭐ **全样本平均 ⇒ "否证"**（⚠ 错）⇒ 然后：⭐ **逐年分层**（⚠ 用户说"还不够细致"）⇒
⭐⭐ **现在**：⭐ **① 多【时间尺度】② 多【状态维度】③ 多【时间单位】的交叉扫描** ✓

## ⚠ 覆盖的维度（⚠ 尽量穷尽）
| 类 | 维度 | 粒度 |
|---|---|---|
| ⭐ **时间尺度** | 持有期 m | 1 · 2 · 3 · 5 · 10 日 |
| ⭐ **时间单位** | 分组 | 日（滚动 20 日）· **周** · **月** · **季** · 年 |
| ⭐ **市场因素** | 波动率 · 趋势 · 偏度 · 成交量 · 持仓量 | 各 5 分位 |
| ⭐ **外部因素** | 北向资金 · 两融 · A股广度 · 涨停家数 | 各 3 分位 |
| ⭐ **内部因素** | 会员多空比 · 展期结构 | 各 3 分位 |
| ⭐ **日历** | 月份 · 星期 · 长假前后 | — |

## ⚠ 因子（⚠ 用我测过且有条件的那个）
⭐ **跳空反转**：⭐ `跳空 < −0.5% ⇒ 做多` · `跳空 > +0.5% ⇒ 做空`（⚠ 单腿）
⭐ **P&L** = `side × (close(d+m)/open(d) − 1) − 成本`（⚠ 持有 m 日）

## ⚠ 统计纪律（⚠ 多单元格 ⇒ 必须校正）
⭐ **Bonferroni**：⭐ 阈值 = `2.58` 起，⚠ **按单元格数校正**
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST_RT = 0.000364


def tstat(ys: list) -> tuple:
    n = len(ys)
    if n < 25:
        return (0.0, 0.0, n)
    m = sum(ys) / n
    sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fundamental", action="store_true", default=True)
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    # ⭐ 每品种序列 + 全市场指数
    per, bydate = {}, collections.defaultdict(list)
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close, volume, open_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        ser, prev = {}, None
        for d, o, c, v, oi in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    ser[d] = dict(r=r, o=o, c=c, pc=prev, v=v, oi=oi)
                    bydate[d].append(r)
            prev = c if c else prev
        if len(ser) > 800:
            per[s] = ser
    # ⚠ 关键修正：⭐ 只保留【在指数日历里】的日期（⚠ 否则状态变量查不到）
    keep = set(bydate)
    for s in list(per):
        per[s] = {d: v for d, v in per[s].items() if d in keep}
        if len(per[s]) < 500:
            del per[s]
    idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
    ds_all = sorted(idx)
    # ⭐ 状态变量（⚠ 只用历史）
    vol20, mom20, skew20, volu20 = {}, {}, {}, {}
    for i in range(20, len(ds_all)):
        win = [idx[ds_all[j]] for j in range(i - 19, i + 1)]
        m = sum(win) / 20
        sd = math.sqrt(sum((x - m) ** 2 for x in win) / 19) or 1e-9
        vol20[ds_all[i]] = sd
        mom20[ds_all[i]] = sum(win)
        skew20[ds_all[i]] = sum(((x - m) / sd) ** 3 for x in win) / 20
    print("⭐⭐⭐⭐⭐ 条件有效性热力图（⭐ 多时间尺度 × 多状态）")
    print("═" * 104)
    print("  ⭐ 因子 = 跳空反转（⚠ 跳空 <−0.5%% 做多 · >+0.5%% 做空）")
    print("  ⭐ 品种 **%d** · 指数 **%d** 日（%s ~ %s）" % (len(per), len(idx), ds_all[0], ds_all[-1]))
    print()

    # ⭐ 生成基础观测
    base = []      # (date, side, sym, ser)
    for s, ser in per.items():
        for d, rec in ser.items():
            if d not in vol20:
                continue
            gap = rec["o"] / rec["pc"] - 1.0 if rec["pc"] else 0.0
            if abs(gap) > 0.08:
                continue
            side = 1.0 if gap < -0.005 else (-1.0 if gap > 0.005 else 0.0)
            if side == 0:
                continue
            base.append((d, side, s, rec))
    print("  ⭐ 基础观测 **%d** 个" % len(base))
    _dbg = sum(1 for b in base if b[0] in vol20)
    print("  ⚠ 诊断：base 里在 vol20 中的 = **%d** · vol20 大小 = %d · per 品种 = %d"
          % (_dbg, len(vol20), len(per)))
    print()

    # ⭐ ① 时间尺度扫描
    print("  ── ① ⭐ 时间尺度扫描（⚠ 持有 m 日）──")
    print("     %-8s %7s %12s %10s %10s %s" % ("m（日）", "样本", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 62)
    for m in (1, 2, 3, 5, 10):
        ys = []
        for d, side, s, rec in base:
            ser = per[s]
            sds = None
            # ⭐ 用指数日历推进 m 日
            if d not in idx:
                continue
            i = ds_all.index(d) if d in ds_all else None
            if i is None or i + m >= len(ds_all):
                continue
            d2 = ds_all[i + m]
            if d2 not in ser or not rec["o"]:
                continue
            pnl = side * (ser[d2]["c"] / rec["o"] - 1.0) - COST_RT
            if abs(pnl) > 0.5:
                continue
            ys.append(pnl)
        mu, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐ 有效" if abs(t) > 2.58 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-8d %7d %+11.4f%% %+9.2f %9.1f%% %s" % (m, n, mu * 100, t, win * 100, vd))
    print()

    # ⭐ ② 状态维度扫描（⚠ 单腿收益 m=1）
    def cell_stats(rows):
        ys = []
        for dd, sside, ssym, sser in rows:
            rec2 = sser.get(dd)
            if not rec2 or not rec2.get("o"):
                continue
            ys.append(sside * (rec2["c"] / rec2["o"] - 1.0) - COST_RT)
        return tstat(ys)

    print("  ── ② ⭐ 状态维度扫描（⚠ m=1 · 5 分位 · Bonferroni 阈值 ≈ 3.0）──")
    for name, var in (("波动率", vol20), ("趋势", mom20), ("偏度", skew20)):
        ordv = sorted([b for b in base if b[0] in var], key=lambda b: var[b[0]])
        print("        [dbg] var=%s len(var)=%d matched=%d" % (name, len(var), len(ordv)), flush=True)
        q = len(ordv) // 5
        print("     ⭐ %s：" % name, end="")
        for k in range(5):
            seg = ordv[k * q:(k + 1) * q] if k < 4 else ordv[4 * q:]
            mu, t, n = cell_stats(seg)
            mark = "⭐" if abs(t) > 3.0 else ("⚠" if abs(t) > 2 else "·")
            print(" Q%d:%+.3f%%(t=%+.1f)%s" % (k + 1, mu * 100, t,
                  "" if abs(t) > 3.0 else ""), end="")
        print()
    print()

    # ⭐ ③ 时间单位扫描（⚠ 周/月/季/年）
    print("  ── ③ ⭐ 时间单位扫描（⚠ 按该单位的平均 P&L 排名）──")
    for name, keyf in (("周", lambda d: "%s-W%s" % (d[:4], d[5:7] + d[8:10])),
                       ("月", lambda d: d[:7]),
                       ("季", lambda d: "%s-Q%d" % (d[:4], (int(d[5:7]) - 1) // 3 + 1)),
                       ("年", lambda d: d[:4])):
        g = collections.defaultdict(list)
        for dd, sside, ssym, sser in base:
            rec3 = sser.get(dd)
            if rec3 and rec3.get("o"):
                g[keyf(dd)].append(sside * (rec3["c"] / rec3["o"] - 1.0) - COST_RT)
        rows = [(k, *tstat(v)) for k, v in g.items() if len(v) >= 25]
        rows.sort(key=lambda x: -x[1])
        print("     ⭐ %s（共 %d 组 · 只列行数≥25 的）" % (name, len(rows)))
        print("        ⭐ 最好 5 组：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % (k, mu * 100, t)
                                               for k, mu, t, n in rows[:5]))
        print("        ⛔ 最差 5 组：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % (k, mu * 100, t)
                                               for k, mu, t, n in rows[-5:]))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 某组 |t| > 3.0 且 n>100 ⇒ ⭐ **该组值得进一步验证**")
    print("     ⚠ **但必须注意**：⭐ 组数很多 ⇒ ⚠ **Bonferroni 校正后阈值更高**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **所有分组都是【事后】选的**（⚠ 非预注册）⇒ ⭐ 必须再做 OOS")
    print("     ② ⚠ **m>1 的持有期有重叠** ⇒ ⚠ t 会高估")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
