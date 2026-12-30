# -*- coding: utf-8 -*-
"""概念 PIT 快照覆盖率：到底有多少概念已经能支撑「近 3 个交易日」？

用途：全量逐日抓取启动后，回答「几周够了没有」——⛔ 不靠感觉。
口径：
- **基线 2026-09-12 不算真实快照**（它来自无日期的 `stock_board_concept` 全量
  映射，是一次 seed，不是当天抓的成员），统计时排除，单独计数；
- 每个概念按**真实快照日**计算：快照数、最后日期、最长**日历连续**天数；
- 可前向填充判定（与 `market_structure.concept_members` 同一规则）：对最近
  ``target_days`` 个交易日，每个交易日都能找到 ≤ 该日、且间隔 ≤ ``max_age``
  交易日的快照 ⇒ 该概念 eligible。
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta

__all__ = ["BASELINE_DATE", "coverage"]

BASELINE_DATE = "2026-09-12"


def _longest_calendar_streak(days: list[str]) -> int:
    best = run = 0
    prev = None
    for iso in sorted(days):
        try:
            cur = date.fromisoformat(iso)
        except ValueError:
            continue
        run = run + 1 if prev is not None and cur - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = cur
    return best


def coverage(conn: sqlite3.Connection, *, as_of: str | None = None,
             baseline: str = BASELINE_DATE, target_days: int = 3,
             max_age: int = 5, lookback_days: int = 30) -> dict:
    as_of = as_of or date.today().isoformat()
    trading = [r[0] for r in conn.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date<=?"
        " ORDER BY date DESC LIMIT ?", (as_of, lookback_days))]
    trading = sorted(str(d) for d in trading)
    recent = trading[-int(target_days):]
    per: dict[str, list[str]] = {}
    for row in conn.execute(
            "SELECT concept_name, snapshot_date FROM concept_member_snapshot"
            " GROUP BY concept_name, snapshot_date"):
        per.setdefault(str(row[0]), []).append(str(row[1]))
    concepts: dict[str, dict] = {}
    zero = eligible = 0
    for name, dates in per.items():
        true_dates = sorted(d for d in set(dates) if d != baseline)
        if not true_dates:
            zero += 1
        filled = 0
        for day in recent:
            earlier = [d for d in true_dates if d <= day]
            if not earlier:
                continue
            latest = max(earlier)
            age = sum(1 for d in trading if latest < d <= day)
            if age <= int(max_age):
                filled += 1
        ok = bool(recent) and filled == len(recent)
        eligible += 1 if ok else 0
        concepts[name] = {
            "snapshots": len(true_dates),
            "first": true_dates[0] if true_dates else None,
            "last": true_dates[-1] if true_dates else None,
            "baseline_only": not true_dates,
            "max_calendar_streak": _longest_calendar_streak(true_dates),
            "forward_filled_days": filled,
            "eligible_last_n": ok,
        }
    return {
        "as_of": as_of,
        "sample_basis": "top50_by_change_pct",
        "warning": ("concept_member_snapshot is the top-50-by-change sample of "
                    "the THS page, NOT membership; use em_board_membership_snapshot "
                    "for membership"),
        "baseline": baseline,
        "target_days": int(target_days),
        "max_age_trading_days": int(max_age),
        "recent_trading_days": recent,
        "summary": {
            "concepts": len(concepts),
            "baseline_only": zero,
            "eligible_last_n": eligible,
            "not_eligible": len(concepts) - eligible,
        },
        "concepts": concepts,
    }
