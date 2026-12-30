# -*- coding: utf-8 -*-
"""⭐⭐ F2 短期反转 —— **成本存活测试**（⚠ 只读，决定它能不能上场）。

## 为什么这一件是决定性的
规则族扫描（预注册判据）里**只有 F2 短期反转**过了 t 闸：
    11,716 笔 · 均值 **+0.113%/笔** · 胜率 51.0% · **t = +3.77**
⚠ 但那个 +0.113% 是**毛**的。而赛制逐字：**手续费 = 交易所标准 × 1.5**。
⇒ ⭐ 关键问题：**0.113% 够不够付手续费？** ⛔ 不查就上场 = 重复上一轮的错 ✓

## 成本口径（⚠ 我手上**没有**费率表 ⇒ 用手上有的东西给边界，⛔ 不假装精确）
- 国内商品期货手续费**常见**为「成交额的万分之几」+ 部分品种按手固定
  ⇒ ⚠ 我不编具体费率（⛔ 那是"从叙述里猜真名"的同类错误）
- ⭐ 改用**可测的上界/下界**：把手续费表示成「成交额的 bps」扫一遍，
  找出 **盈亏平衡点** ⇒ ⭐ 那个点就是判据（⛔ 不需要知道精确费率）✓

## 用法
    python -X utf8 scripts/futures_cup_f2_cost.py
"""
from __future__ import annotations

import csv
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, op, hi, lo, cl))

    HOLD = 3
    trades = []
    for sym, s in S.items():
        if len(s) < 30:
            continue
        for i in range(6, len(s) - HOLD - 1):
            lows5 = min(x[3] for x in s[i - 5:i])
            if not lows5 or s[i][4] is None:
                continue
            if s[i][0] in gaps.get(sym, set()):
                continue
            if not (s[i][4] < lows5):          # ⭐ F2：收盘跌破前 5 日最低
                continue
            e, x = s[i + 1][1], s[i + 1 + HOLD][4]
            if not e or not x:
                continue
            trades.append({"sym": sym, "d": s[i][0], "ret": x / e - 1.0})

    if not trades:
        print("⛔ 无样本")
        return 2
    n = len(trades)
    rs = [t["ret"] for t in trades]
    mu = sum(rs) / n
    sd = math.sqrt(sum((r - mu) ** 2 for r in rs) / (n - 1))

    print("⭐ F2 短期反转 —— 成本存活测试（⚠ 只读）")
    print("═" * 74)
    print("  判据：close < 前 5 日最低 ⇒ 次日开盘买入 ⇒ 持 %d 天收盘卖出" % HOLD)
    print("  样本 %d 笔 · **毛均值 %+.4f%%/笔** · 标准差 %.4f%% · t = %+.2f"
          % (n, mu * 100, sd * 100, mu / (sd / math.sqrt(n))))
    print("  ⚠ 每笔一次开 + 一次平 ⇒ **双边**，⚠ 下列 bps 是**单边**")
    print()
    print("  ⭐ 盈亏平衡点（把总成本 = 2 × 单边 bps 从毛均值里扣）：")
    be = mu / 2.0 * 10000
    print("     **单边 %.2f bps 时归零**（= 成交额的 %.4f%%）" % (be, be / 100))
    print()
    print("  ⚠ 参照（⚠ 我**没有**权威费率表 ⇒ 下面只是量级锚，⛔ 不当结论）：")
    print("     · 国内商品期货手续费常见在 **成交额的 0.1~1 bp** 区间，")
    print("       ⚠ 部分品种按手固定（那要换算成成交额占比，⛔ 本器没做）")
    print("     · 赛制 = 交易所标准 **× 1.5** ⇒ ⚠ 上浮 50%")
    print()
    for bps in (0, 0.2, 0.5, 1.0, 1.5, 2.0, 3.0, 5.65):
        net = mu - 2 * (bps / 10000.0)
        t = net / (sd / math.sqrt(n))
        print("     单边 %4.2f bps ⇒ 净均值 %+.4f%%/笔 · t = %+.2f  %s"
              % (bps, net * 100, t, "✅" if t > 2 else "⛔"))
    print()
    print("  ⭐ 结论形状（⚠ 先写下再读：⛔ 不事后编）：")
    print("     若**单边 > %.2f bps** ⇒ 该规则归零 ⇒ ⛔ 不能上场（⚠ 等于又一个否证）" % be)
    print("     若单边 ≪ %.2f bps ⇒ ⭐ 它**过了预注册判据** ⇒ ⚠ 但仍要过资金/频率约束" % be)
    print()
    print("  ⚠⚠ 两条我**没做**、必须由人补的：")
    print("     ① ⛔ 真实费率表（逐品种，含按手固定那类）⇒ ⚠ 本器给的是**平衡点**，不是结论")
    print("     ② ⛔ 组合层面（同时最多持几个、保证金够不够、100 笔/日够不够）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
