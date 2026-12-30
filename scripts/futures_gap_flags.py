# -*- coding: utf-8 -*-
"""⭐⭐ 期货主连【换月伪跳空】识别 —— ⚠ 只读，产出一份可复查的标记。

## 为什么改成这个判据（⚠ 三条岔路全被实测否证，照实留痕）
1. ⛔ 外部顾问的「OI 跳变 + 收益异常」⇒ **召回率 ~3%**（88 品种/月 理论 ~88 个，实标 2–9 个）✓
2. ⛔ 「相邻合约到期间隔最短的月 = 主力月」⇒ **实测错**（IF 每月都挂牌 ⇒ 推出 7 个主力月）✓
3. ⛔ 「逐合约 OI 定主力」⇒ 能跑通但 **cu 出现来回跳变**（2501→2503→2501，且早于合约挂牌）
   ⇒ ⚠ 解析噪声未清 ⇒ 不敢用它出生产结论 ✓
4. ⛔ tqsdk 的 `adj_type='F'/'B'`（前/后复权）⇒ **实测与不复权逐字相同**（rb 2000 天、
   在已知换月点 2024-12-04 上三个口径**完全一致**）⇒ **那条路不通** ✓

## ✅ 正解的形状：换月是【单日阶跃】，真趋势是【多日延续】
⭐ 决定性观察（一手）：`rb` 在已知换月点 **2024-12-04** 单日 **−2.07%**，
   而**次日起没有延续**（12-05 就 +0.95% 收回）⇒ ⭐ **它是一次性的水平位移，不是行情** ✓
⇒ 判据：**孤立大单日 = 伪跳空；大单日 + 前后同向延续 = 真行情**
   - `|r_t|` 大（> k·ATR20）
   - **前一日的同向幅度很弱**（`r_{t-1}` 与 `r_t` 同号且 ≥ 一半）⇒ 不是孤立
   - **后一日的同向延续很弱**（`r_{t+1}` 同号且 ≥ 一半）⇒ 不是孤立
   ⭐ 三条同时成立才标「伪跳空候选」✓

## ⚠ 四条诚实边界
1. ⚠ **这是启发式，⛔ 不是记录** —— 换月日**没有任何数据源记录**（三条路已否证）✓
2. ⚠ 判据里的 `k`（ATR 倍数）与「一半」都是**参数**，⛔ 不是事实 ✓
3. ⚠ **会漏**：若换月当天恰逢大行情，本器判「真趋势」⇒ ⚠ 那是**保守的错**（少剔），
   ⛔ 不是激进的错 ⇒ ⭐ 使用时要按「标记日不可信」处理，而**未标记日仍需自担残余风险** ✓
4. ⛔ **只读**：产物 = `logs/futures_gap_flags.csv`，⛔ 不写库、⛔ 不改 `futures_daily` ✓

## 用法
    python -X utf8 scripts/futures_gap_flags.py                 # 全部品种
    python -X utf8 scripts/futures_gap_flags.py --k 3 --since 2024-01-01
    python -X utf8 scripts/futures_gap_flags.py --symbols rb,cu --explain
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = ROOT / "logs" / "futures_gap_flags.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="")
    ap.add_argument("--since", default="2024-01-01")
    ap.add_argument("--k", type=float, default=3.0, help="ATR20 的倍数（默认 3）")
    ap.add_argument("--half", type=float, default=0.5, help="延续判定比例（默认 0.5）")
    ap.add_argument("--max-abs", type=float, default=0.06,
                    help="「超板幅」单日阈值（默认 6%%）。⚠ 见下方【判据边界】——"
                         "板幅是**逐品种、逐时期**调整的（实测某品种 2026-01 才调到 11%%），"
                         "⛔ 用一个常数一刀切**必然过宽或过窄** ⇒ ⭐ 用 --report-thresholds 看多档 ✓")
    ap.add_argument("--report-thresholds", action="store_true",
                    help="⭐ 报多档阈值的计数（⛔ 不选一个当真相）")
    ap.add_argument("--explain", action="store_true")
    a = ap.parse_args()
    syms = [s.strip() for s in a.symbols.split(",") if s.strip()]

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = ("SELECT symbol, trade_date, high, low, close FROM futures_daily "
         "WHERE trade_date>=? ")
    args = [a.since]
    if syms:
        q += "AND symbol IN (%s) " % ",".join("?" * len(syms))
        args += syms
    q += "ORDER BY symbol, trade_date"
    data: dict[str, list] = {}
    for r in conn.execute(q, args):
        data.setdefault(r[0], []).append(r)
    conn.close()

    rows_out, per_symbol = [], []
    outliers: list = []
    outliers_all: list = []      # ⚠ 全部大单日（含未被 MAX_ABS 拦下的）⇒ 供多档报告 ✓
    for sym, s in sorted(data.items()):
        closes = [r[4] for r in s]
        trs = []
        for i, r in enumerate(s):
            hi, lo = r[2], r[3]
            trs.append(abs(hi - lo) if (hi is not None and lo is not None)
                       else (abs(closes[i] - closes[i - 1]) if i else 0.0))
        n = 0
        for i in range(21, len(s) - 1):
            c0, c1 = closes[i - 1], closes[i]
            if not c0 or c1 is None:
                continue
            r_t = (c1 - c0) / c0
            atr20 = sum(trs[i - 20:i]) / 20.0 / c0 if c0 else 0.0
            if atr20 <= 0 or abs(r_t) < a.k * atr20:
                continue
            # ⚠⚠ 板幅闸（2026-10-07 抽样后补）—— 起因：首版抽样里出现 **AP −16.82%** 单日，
            #   而国内商品期货**有涨跌停板**（常见 4%~9%，扩板后更高，但 ⛔ 不存在 16.8% 的单日）
            #   ⇒ ⭐ 那**不是换月伪跳空**，是**数据异常**（错值/合约拼接错/复权错）
            #   ⇒ ⛔ 两类混在一个桶里会让结论两头都不可信 ⇒ 本器**只收 ≤6% 的**，
            #     并把超限的**单独计数报出来**（⛔ 不静默丢弃）✓
            MAX_ABS = a.max_abs
            if abs(r_t) > 0.04:                    # ⚠ 4% 起就收进「大单日」总表（供多档报告）
                outliers_all.append((sym, s[i][1], r_t))
            if abs(r_t) > MAX_ABS:
                outliers.append((sym, s[i][1], r_t))
                continue
            # ⚠ 孤立性：前一日/后一日【没有】同向延续
            c2 = closes[i - 2] if i >= 2 else None
            c3 = closes[i + 1]
            r_prev = ((c0 - c2) / c2) if (c2 and c2 > 0) else 0.0
            r_next = ((c3 - c1) / c1) if (c3 and c1 > 0) else 0.0
            cont_prev = (r_prev * r_t > 0) and (abs(r_prev) >= a.half * abs(r_t))
            cont_next = (r_next * r_t > 0) and (abs(r_next) >= a.half * abs(r_t))
            if cont_prev or cont_next:
                continue                       # 有延续 ⇒ 更像真行情
            rows_out.append({"symbol": sym, "trade_date": s[i][1],
                             "ret": round(r_t, 5), "atr20": round(atr20, 5),
                             "k": a.k, "prev_ret": round(r_prev, 5),
                             "next_ret": round(r_next, 5)})
            n += 1
        per_symbol.append((sym, len(s), n))

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["symbol", "trade_date", "ret", "atr20", "k",
                                          "prev_ret", "next_ret"])
        w.writeheader()
        w.writerows(rows_out)

    tot_days = sum(x[1] for x in per_symbol)
    print("⭐ 换月【伪跳空】候选（判据 = 孤立大单日；⚠ 启发式，⛔ 非记录）")
    print("  品种 %d · 交易日 %d · 候选 **%d**（%.3f%%）· k=%.1f · since=%s"
          % (len(per_symbol), tot_days, len(rows_out),
             100.0 * len(rows_out) / max(tot_days, 1), a.k, a.since))
    print("  产物 = %s" % OUT.relative_to(ROOT))
    if a.report_thresholds:
        # ⭐ 报多档，⛔ 不选一个当真相：板幅是逐品种逐时期的，单常数必然错
        print("\n  ⭐ 多档阈值下的【超限单日】计数（⚠ 端点由人判，⛔ 本器不替你选）：")
        for th in (0.04, 0.06, 0.08, 0.11, 0.16, 0.20, 0.30):
            n = sum(1 for _s, _d, r in outliers_all if abs(r) > th)
            print("      |ret| > %5.1f%% ⇒ %4d 个" % (th * 100, n))
        print("      ⚠ 判据边界（照实）：板幅**逐品种、逐时期**调整（实测某品种 2026-01 起才 11%%，"
              "另有品种单日可达 16%%）")
        print("        ⇒ ⛔ 用一个常数一刀切**必然过宽或过窄** ⇒ 本表**只报不判** ✓")
    if outliers:
        print("\n  ⚠ **分离出来的【极端单日】%d 个**（|ret| > %.0f%%）：" % (len(outliers), a.max_abs * 100))
        for sym, d, r in sorted(outliers, key=lambda x: -abs(x[2]))[:8]:
            print("      %-6s %s  %+.2f%%" % (sym, d, r * 100))
        print("      ⚠⚠ **措辞订正（2026-10-07 自查）**：我先前把它们叫「数据异常」—— ⛔ **那个断言过头了**：")
        print("         ① 板幅**逐品种、逐时期**调整（实测某品种 2026-01 起才 11%，另有品种单日可 16%）")
        print("         ② ⇒ 6% 这个常数**分不开**「真的大行情」与「口径/拼接异常」")
        print("         ⇒ ⭐ 正确说法 = **极端单日，处置归人**（看上面多档表选端点）✓")
        print("      ⭐ 但有一条**站得住**：它们**不在**换月候选里（⛔ 混一个桶会让两类都不可信）✓")
    hot = sorted(per_symbol, key=lambda x: -x[2])[:10]
    print("\n  候选最多的 10 个品种：")
    for sym, nd, c in hot:
        print("    %-8s 行=%-6d 候选=%-4d (%.2f%%)" % (sym, nd, c, 100.0 * c / max(nd, 1)))
    if a.explain and rows_out:
        print("\n  抽样 8 条（⚠ 看 prev/next 是否真的都很小）：")
        for r in rows_out[:8]:
            print("    %-6s %s ret=%+.3f%% prev=%+.3f%% next=%+.3f%%  ATR20=%.3f%%"
                  % (r["symbol"], r["trade_date"], r["ret"] * 100, r["prev_ret"] * 100,
                     r["next_ret"] * 100, r["atr20"] * 100))
    print("\n  ⚠ 用法：标记日的**日收益不可当价格趋势用**（剔除或按板块中位数替换）；")
    print("     ⛔ 而未标记日的残余风险**仍需自担** —— 本器会【漏】（换月当天遇大行情时）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
