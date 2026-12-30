# -*- coding: utf-8 -*-
"""从**个股自身行情**读「当时受哪个板幅限制」—— ⚠ **只读工具**，⛔ 不改任何东西。

═══ 它解决什么 ═══
账本 `112` / `#148` 的 PIT 缺口 = 「**没有历史 ST 名单**」⇒ 现在用**今天的名字**
判**全部历史**。本工具是那个缺口的**候选数据源**之一。

⭐ 原理：**触板日恰好停在 ±L** ⇒ 从窗口内观测到的涨跌幅，可以**否证**某个板幅。

═══ ⚠⚠ 它是【单向】的 —— 这是本工具最重要的性质，⛔ 别越界用 ═══
  ✅ **能【否证】**：窗口内出现过 `abs(涨跌幅) > 5.6%` ⇒ 板幅**必然 > 5%** ⇒ **不是「5% 板」** ✓
  ⛔ **不能【确认】**：窗口内一直安静 ⇒ **可能只是一只安静的宽板股** ⇒ **判不了** ✓
⭐ 2026-09-28 **实测**证明这条边界是真的：拿"安静⇒是 ST"去照「摘帽股」得到 178 只，
   **一看名字全塌**（`000089 深圳机场` / `000157 中联重科` / `000429 粤高速A`）
   ⇒ ⭐ 整批假阳性。⚠ 所以输出**只有 `L_min` 与 `ambiguous`**，⛔ **没有确定档位**。

⭐ 这条边界是 **DeepSeek** 判的（问答落盘 `docs/audit-staleness-20260925/deepseek-pit-band-proxy-20260928.md`）：
  逐字「**不能当『板幅判定器』，只能降级为 PIT 安全的『排除 5% 上限』证据**」
  ⇒ 本工具就是那个**降级后的形状** ✓

═══ 校准（⭐ 这是它能被信的前提）═══
`--selftest` 在**已知板幅**的样本上跑同一套读数：6 只已知 10% 板 · 6 只已知 20% 板 ·
1 只已知 30% 板 ⇒ 2026-09-28 实测 **13 对 0 错**（10% 组的全程 max = 9.99/10.00/10.01/10.04…）。

═══ ⛔ 两个【已作废】的仪器（写在这里免得重走）═══
  1. 「窗口内最大**日内振幅 (高-低)/低** ∝ 板幅」⇒ ⛔ 作废：10% 组与 20% 组的读数**量级太近**
     （根因：**平时能涨多少 ≠ 板有多宽**）
  2. 「触板日在 ±L **聚集** ⇒ 数各档命中」⇒ ⛔ 作废：**每组都是「5%」档胜出**（连已知 20%/30% 板也是）
     —— 因为 `abs(涨跌幅) ∈ [4.5,5.5)` **没有排他性**

用法::
    python -X utf8 scripts/band_proxy_from_prices.py --selftest
    python -X utf8 scripts/band_proxy_from_prices.py --code 600519
    python -X utf8 scripts/band_proxy_from_prices.py --codes-file <一行一个 code>
"""
from __future__ import annotations

import argparse
import sqlite3
from collections import deque

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
WIN = 500            # 滚动窗口（交易日）
MINFILL = 400        # 窗口至少填这么多行才给读数（⛔ 否则一律 ambiguous）
POLLUTE = 31.0       # abs(涨跌幅) >= 31 ⇒ 除权/首日等假跳变 ⇒ 剔除（⚠ 30% 板真值 ~30 < 31）

# ⭐ 校准用的已知样本（⚠ 这些是**答案**，只用于 `--selftest`）
KNOWN = {"10%": ["600519", "600036", "000001", "601318", "600030", "600887"],
         "20%": ["688981", "300750", "300059", "688111", "300010", "300124"],
         "30%": ["920002"]}


def l_min(m):
    """观测到的最大涨跌幅 → **板幅下界**（档位）。⛔ 这不是"推断出的板幅"，是下界。

    ⚠ 语义：返回值 L 表示「板幅 **至少** L」⇒ ⛔ 不许反读成「板幅 就是 L」。
    """
    if m is None:
        return None
    for step in (5.0, 10.0, 20.0, 30.0):
        if m <= step + 0.6:
            return step
    return None            # 超过 30.6 ⇒ 读数不可信（多半是未滤净的假跳变）


def read_code(c, code, win: int = WIN, minfill: int = MINFILL):
    """返回 `[(date, L_min_or_None)]`。⭐ 只用**过去 win 日**（含当日）⇒ PIT 安全。

    ⚠ `None` = **ambiguous**（窗口未满，或读数不可信）⇒ ⛔ 调用方**必须**把它当"判不了"，
       ⛔ 不许兜成某个默认档位。
    """
    rows = c.execute(
        "SELECT date, change_pct FROM stock_daily_qfq "
        "WHERE close>0 AND change_pct IS NOT NULL AND ABS(change_pct)<100 "
        "AND code=? ORDER BY date", (code,)).fetchall()
    out = []
    dq = deque()                    # 单调队列：窗口内 |涨跌幅| 的 max
    for i, (d, chg) in enumerate(rows):
        v = None if chg is None else abs(chg)
        if v is not None and v < POLLUTE:
            while dq and dq[-1][1] <= v:
                dq.pop()
            dq.append((i, v))
        while dq and dq[0][0] < i - win + 1:
            dq.popleft()
        out.append((d, l_min(dq[0][1]) if (i >= minfill and dq) else None))
    return out


def _connect():
    return sqlite3.connect("file:%s?mode=ro" % DB, uri=True)


def selftest() -> int:
    c = _connect()
    print("═" * 78)
    print("校准：已知板幅组（⭐ 判据 = 末窗 L_min 等于真值）")
    print("═" * 78)
    ok = bad = skip = 0
    for tag, group in KNOWN.items():
        for code in group:
            rd = read_code(c, code)
            if not rd or rd[-1][1] is None:
                print("  %-8s %-5s 读数不可用 ⇒ 跳过" % (code, tag))
                skip += 1
                continue
            got = rd[-1][1]
            good = abs(got - float(tag.rstrip("%"))) < 1e-9
            ok += good
            bad += (not good)
            print("  %-8s %-5s 末窗 L_min = %-5.1f  %s"
                  % (code, tag, got, "✓" if good else "⛔"))
    print()
    print("  校准结果：对 %d · 错 %d · 跳过 %d" % (ok, bad, skip))
    print("  " + ("✅ 可用（⚠ 且只在【否证】方向）" if bad == 0 and ok >= 6
                  else "⛔ 校准没过 ⇒ ⛔ 不许拿去用"))
    c.close()
    return 0 if (bad == 0 and ok >= 6) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="从个股自身行情读板幅【下界】（只读工具）")
    ap.add_argument("--selftest", action="store_true", help="在已知样本上跑校准")
    ap.add_argument("--code", help="单个 code")
    ap.add_argument("--codes-file", help="一行一个 code")
    ap.add_argument("--win", type=int, default=WIN)
    ap.add_argument("--last-only", action="store_true", help="只打印末窗读数")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    codes = []
    if a.code:
        codes.append(a.code)
    if a.codes_file:
        codes += [l.strip() for l in open(a.codes_file, encoding="utf-8") if l.strip()]
    if not codes:
        ap.print_help()
        return 2

    c = _connect()
    print("%-9s %-9s %-6s %s" % ("code", "末窗 L_min", "读数数", "⚠ 语义"))
    for code in codes:
        rd = read_code(c, code, win=a.win)
        if not rd:
            print("%-9s %-9s %-6d 无数据" % (code, "-", 0))
            continue
        vals = [b for _, b in rd if b is not None]
        last = rd[-1][1]
        print("%-9s %-9s %-6d %s"
              % (code, ("%.1f" % last) if last is not None else "ambiguous",
                 len(vals),
                 "板幅【至少】这个值；⛔ 不是板幅" + ("；⚠ 安静⇒判不了" if last is None else "")))
    print()
    print("⚠ 记住它单向：✅ 能不能证（出现 >5.6pct ⇒ 不是 5pct 板）· ⛔ 不能确认（安静≠窄板）")
    c.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
