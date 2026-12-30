# -*- coding: utf-8 -*-
"""`pre_gate_signals` 的新鲜度判据 —— 账本 **`17`** 的判据（2026-11-03 用户逐字裁决改写）。

## 判据（一处定义，账本 `17` 与本文件必须逐字一致）

    **数据时钟** = `stock_daily` 的 `MAX(date)`（⭐ 本仓自己的时钟：`freshness_sentinel.py:94`
    `CLOCK_TABLE, CLOCK_COL = "stock_daily", "date"`）。
    期望的最新交易日 = 数据时钟指向的那一天。
    该日在 `pre_gate_signals` 里**必须存在行，且 ≥ 40 行**。
    盘前豁免：若此刻是交易日且 < 09:30，而数据时钟已指向今日 ⇒ 期望日回退到上一交易日。

## ⚠ 为什么参考日必须是【数据时钟】而不是【今天】

`_persist_pre_gate_signals`（`src/agent/trading_daemon.py:2805`）每个 tick 落一次库，
当日**分两批**写完（实测：11-02 = 62+93、10-29 = 66+635、10-28 = 28+90，第二批在 14:34）。
⇒ 按「今天」判，**每个交易日 10:00–14:34 都是红的**（2026-11-03 12:16 实测：今日 26 行 ⇒ 假红）。
`stock_daily` 是**盘后**写的 ⇒ 它可以当「这一天已经过完了」的时钟。

## 阈值 40 的标定（不是拍的：它正好落在两个真实样本之间）

    2026-09-18 = **40** 行 ⇒ 过（边界）      2026-09-22 = **37** 行 ⇒ 不过
    2026-09-21 =  **5** 行 ⇒ 不过
    ⇒ 40 把「历史最低的正常日」与「两个已知低位日」分开。

⚠ 只在**运行的那一刻**做判决 ⇒ 它是一道**每日**闸：
   `2026-10-30`（交易日）当天 0 行这件事，只有**当天跑**才看得见；事后跑只看最新日就看不见了。
   故复验不得只在「想起来的某天」跑，必须每个交易日至少跑一次。

⚠ 本条**只读**：`file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro` + `uri=True`。
⚠ 本条**不接线**：没有钩子、没有调度、没有告警 —— 按 2026-09-29 纪律，只做一个可运行的判据。

用法：
    python -X utf8 scripts/check_pre_gate_freshness.py --selftest   # 双向自证（含已知坏样本）
    python -X utf8 scripts/check_pre_gate_freshness.py              # 实跑，rc=0 绿 / 1 红 / 3 日历不可用
"""
from __future__ import annotations

import datetime as dt
import sys

DB_RO = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
MIN_ROWS = 40
PREOPEN = dt.time(9, 30)
REPO = "C:/Users/<USER>/finagent"


def expected_day(clock: dt.date, now: dt.datetime, is_td, prev_td) -> tuple[dt.date, bool]:
    """⇒ (期望的最新交易日, 是否用了盘前豁免)。`clock` = `stock_daily.MAX(date)`。"""
    today = now.date()
    if clock == today and is_td(today) and now.time() < PREOPEN:
        return prev_td(today), True      # 盘前：今日的行本来就还没写
    return clock, False


def verdict(pg_max, n_at_exp, exp: dt.date) -> tuple[bool, str]:
    """核心判据（纯函数，好喂靶）。

    ⚠ 两条**缺一不可**：
      ① `pg_max >= exp`   —— 表有没有停在过去（断流：2026-10-30 那天 = 0 行）
      ② `n_at_exp >= 40`  —— **期望日**是不是只剩零星几行（低位：09-21=5 / 09-22=37）
    ⛔ 只查 ① 会漏掉 09-21 / 09-22 那一类（正是本条要治的「量骤降」）；
    ⛔ 只查 ② 会把「昨天的 155 行」读成绿灯。

    ⚠ 文案两处**各点各的日期**：行数点 `exp`，表尾另标（准则 32：量到的那一份必须就是写下的那一份）。
    """
    if pg_max is None:
        return False, "表是空的"
    pg_d = dt.date.fromisoformat(str(pg_max)[:10])
    if pg_d < exp:
        return False, "断流：最新数据停在 %s，期望 %s" % (pg_d, exp)
    if n_at_exp < MIN_ROWS:
        return False, "低位：%s 只有 %d 行（闸 ≥ %d）；表尾 %s" % (exp, n_at_exp, MIN_ROWS, pg_d)
    return True, "通过：%s 有 %d 行（闸 ≥ %d）；表尾 %s" % (exp, n_at_exp, MIN_ROWS, pg_d)


def selftest() -> int:
    bad = 0

    def td(d):
        return d.weekday() < 5

    def pt(d):
        d -= dt.timedelta(days=1)
        while not td(d):
            d -= dt.timedelta(days=1)
        return d

    T = dt.date(2026, 11, 3)          # 周二
    T1 = pt(T)                        # 2026-11-02
    cases = [
        ("A 时钟=T-1，T-1 有 155 行", verdict(T1.isoformat(), 155, T1), True),
        # ⚠ 今日实况：表尾 T **超前**于数据时钟 T-1（今日盘中已落 26 行）——
        #    判据看的是**期望日 T-1** 的行数，⛔ 不是表尾那一天。
        ("A2 表尾 T 超前于时钟（今日实况）", verdict(T.isoformat(), 155, T1), True),
        ("B 表停在 T-2（断流）", verdict("2026-10-29", 701, T1), False),
        ("C T-1 只有 37 行（=09-22）", verdict(T1.isoformat(), 37, T1), False),
        ("C2 T-1 正好 40 行（=09-18）", verdict(T1.isoformat(), 40, T1), True),
        ("C3 T-1 只有 5 行（=09-21）", verdict(T1.isoformat(), 5, T1), False),
        ("C4 T-1 是 0 行（=10-30）", verdict(T1.isoformat(), 0, T1), False),
        ("D 盘前豁免：回退后 155 行", verdict(T1.isoformat(), 155, pt(T)), True),
        ("E 盘前豁免：表停在 T-2", verdict("2026-10-30", 553, pt(T)), False),
    ]
    for name, (got, why), want in cases:
        ok = got is want
        bad += 0 if ok else 1
        print("  %-30s got=%-5s want=%-5s %s  %s" % (name, got, want, "OK" if ok else "⛔FAIL", why))

    now_pre = dt.datetime.combine(T, dt.time(9, 0))
    now_mid = dt.datetime.combine(T, dt.time(12, 16))
    sat = dt.date(2026, 11, 7)
    exp_cases = [
        ("盘前 09:00 且时钟=今日 ⇒ T-1·豁免", expected_day(T, now_pre, td, pt), (pt(T), True)),
        ("盘中 12:16 且时钟=今日 ⇒ 今日", expected_day(T, now_mid, td, pt), (T, False)),
        ("时钟=T-1 一律不回退", expected_day(T1, now_pre, td, pt), (T1, False)),
        ("周六 10:00 且时钟=周五 ⇒ 周五",
         expected_day(pt(sat), dt.datetime.combine(sat, dt.time(10, 0)), td, pt), (pt(sat), False)),
    ]
    for name, got, want in exp_cases:
        ok = got == want
        bad += 0 if ok else 1
        print("  %-30s got=%-24s %s" % (name, got, "OK" if ok else "⛔FAIL want=%s" % (want,)))
    print("✓ 全部通过（已知坏样本 B/C/C3/C4/E 确实变红，边界 C2=40 确实变绿）"
          if bad == 0 else "⛔ 失败 %d 条" % bad)
    return 0 if bad == 0 else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    sys.path.insert(0, REPO)
    from src.utils.calendar import get_calendar
    import sqlite3

    cal = get_calendar()
    if getattr(cal, "is_fallback", False):
        # 兜底日历只按周末算 ⇒ 节假日会被当成交易日 ⇒ 判据会给错答案 ⇒ 不出读数。
        print("⛔ 日历降级为兜底（不含节假日）⇒ **不出读数**")
        return 3
    now = dt.datetime.now()
    con = sqlite3.connect(DB_RO, uri=True)
    try:
        cur = con.cursor()
        clock = cur.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]
        clock_d = dt.date.fromisoformat(str(clock)[:10])
        exp, exempt = expected_day(clock_d, now, cal.is_trading_day, cal.prev_trading_day)
        pg_max = cur.execute("SELECT MAX(date) FROM pre_gate_signals").fetchone()[0]
        n = cur.execute("SELECT COUNT(*) FROM pre_gate_signals WHERE date=?",
                        (exp.isoformat(),)).fetchone()[0]
        total = cur.execute("SELECT COUNT(*) FROM pre_gate_signals").fetchone()[0]
    finally:
        con.close()
    ok, why = verdict(pg_max, n, exp)
    print("  now = %s（%s）" % (now.strftime("%F %T"),
                                "交易日" if cal.is_trading_day(now.date()) else "非交易日"))
    print("  数据时钟 stock_daily.MAX(date) = %s" % clock)
    print("  期望最新交易日 = %s（盘前豁免=%s）" % (exp, exempt))
    print("  pre_gate_signals MAX(date) = %s · 期望日行数 = %d · 全表 = %d" % (pg_max, n, total))
    print("  判据 = %s ｜ %s" % ("✅ 绿" if ok else "⛔ 红", why))
    print("  measured_at = %s" % now.strftime("%F %T"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
