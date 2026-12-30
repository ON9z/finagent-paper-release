# -*- coding: utf-8 -*-
"""题材/概念 membership 的读取与过滤（两个源，同一套口径）。

1. **问财网页版**（`ths_web_membership_snapshot`）：5,582 股 × 382 概念，
   每股的「所属概念」完整列表，按 375 个同花顺概念名 + 8 个新 `*概念` 过滤。
   这是当前最干净的 membership；但需要人工登录刷新（一次性快照）。
2. **东财 slist**（`em_board_membership_snapshot`）：逐日自动，个股→全部板块；
   过滤地域/指数/属性后使用。用作问财快照过龄后的日更后备。

⛔ 同花顺详情页的 5 页快照是「当日涨幅前 50 样本」，不是 membership，本模块不读它。
"""
from __future__ import annotations

import sqlite3

__all__ = ["MAX_BOARD_SIZE", "MIN_STOCKS", "coverage", "is_theme",
           "load_em_groups", "load_groups", "load_ths_web_groups"]

MIN_STOCKS = 3000
MAX_BOARD_SIZE = 2000
MAX_AGE_TRADING_DAYS = 5

_NON_THEME = (
    "融资融券", "沪股通", "深股通", "MSCI", "标准普尔", "富时罗素", "央视",
    "上证", "深证", "中证", "创业板", "科创", "大盘", "中盘", "小盘",
    "百元股", "权重股", "行业龙头", "超级品牌", "风格", "股东户数",
    "连续亏损", "ST股", "预盈", "预亏", "预增", "预减", "高送转", "破净",
    "举牌", "股权转让", "并购重组", "昨日", "今日", "近期", "机构重仓",
    "基金重仓", "基金增仓", "基金减仓", "基金持股", "券商金股", "券商持股",
    "QFII", "社保", "信托", "养老金", "证金持股", "汇金持股", "中央汇金",
    "国家大基金持股", "险资持股", "高股息", "低价股", "微盘股", "扭亏",
)


def is_theme(name: str) -> bool:
    name = str(name or "").strip()
    if not name or name.endswith("板块") or name.endswith("_"):
        return False
    return not any(token in name for token in _NON_THEME)


def _latest(conn: sqlite3.Connection, table: str, as_of: str) -> str | None:
    row = conn.execute(
        f"SELECT MAX(snapshot_date) FROM {table} WHERE snapshot_date<=?",
        (as_of,)).fetchone()
    return str(row[0]) if row and row[0] else None


def _gap(conn: sqlite3.Connection, day: str, as_of: str) -> int:
    return int(conn.execute(
        "SELECT COUNT(DISTINCT date) FROM stock_daily WHERE date>? AND date<=?",
        (day, as_of)).fetchone()[0])


def _load(conn: sqlite3.Connection, *, table: str, name_col: str,
          source: str, reason_prefix: str, as_of: str, max_age: int | None,
          min_stocks: int | None, max_board_size: int | None,
          ) -> tuple[dict[str, set[str]] | None, dict]:
    if max_age is None:
        max_age = MAX_AGE_TRADING_DAYS
    if min_stocks is None:
        min_stocks = MIN_STOCKS
    if max_board_size is None:
        max_board_size = MAX_BOARD_SIZE
    try:
        day = _latest(conn, table, as_of)
    except sqlite3.Error:
        return None, {"reason": f"no_{reason_prefix}_table", "source": source}
    if not day:
        return None, {"reason": f"no_{reason_prefix}_snapshot", "source": source}
    gap = _gap(conn, day, as_of)
    if gap > int(max_age):
        return None, {"reason": f"stale_{reason_prefix}_snapshot", "mapping_as_of": day,
                      "gap_trading_days": gap, "source": source}
    stocks = conn.execute(
        f"SELECT COUNT(DISTINCT code) FROM {table} WHERE snapshot_date=?",
        (day,)).fetchone()[0]
    if stocks < int(min_stocks):
        return None, {"reason": "partial_day", "mapping_as_of": day,
                      "stocks": int(stocks), "required_stocks": int(min_stocks),
                      "source": source}
    groups: dict[str, set[str]] = {}
    excluded: set[str] = set()
    for row in conn.execute(
            f"SELECT {name_col}, code FROM {table} WHERE snapshot_date=?",
            (day,)):
        name = str(row[0]).strip()
        if not is_theme(name):
            excluded.add(name)
            continue
        groups.setdefault(name, set()).add(str(row[1]))
    too_broad = [name for name, members in groups.items()
                 if len(members) > int(max_board_size)]
    for name in too_broad:
        groups.pop(name, None)
    return groups, {
        "source": source,
        "mapping_as_of": day,
        "gap_trading_days": gap,
        "stocks": int(stocks),
        "boards": len(groups),
        "excluded_boards": len(excluded | set(too_broad)),
        "too_broad": too_broad[:20],
    }


def load_ths_web_groups(conn: sqlite3.Connection, as_of: str, *,
                        max_age: int | None = None,
                        min_stocks: int | None = None,
                        max_board_size: int | None = None,
                        ) -> tuple[dict[str, set[str]] | None, dict]:
    """问财网页版快照（首选）。"""
    return _load(conn, table="ths_web_membership_snapshot",
                 name_col="concept_name", source="iwencai_web", reason_prefix="ths_web", as_of=as_of,
                 max_age=max_age, min_stocks=min_stocks,
                 max_board_size=max_board_size)


def load_em_groups(conn: sqlite3.Connection, as_of: str, *,
                   max_age: int | None = None, min_stocks: int | None = None,
                   max_board_size: int | None = None,
                   ) -> tuple[dict[str, set[str]] | None, dict]:
    """东财 slist 日更快照（后备）。"""
    return _load(conn, table="em_board_membership_snapshot",
                 name_col="board_name", source="em_slist", reason_prefix="em_board", as_of=as_of,
                 max_age=max_age, min_stocks=min_stocks,
                 max_board_size=max_board_size)


def load_groups(conn: sqlite3.Connection, as_of: str, *,
                max_age: int | None = None, min_stocks: int | None = None,
                max_board_size: int | None = None,
                ) -> tuple[dict[str, set[str]] | None, dict]:
    """兼容别名：等价于 :func:`load_em_groups`。"""
    return load_em_groups(conn, as_of, max_age=max_age, min_stocks=min_stocks,
                          max_board_size=max_board_size)


def coverage(conn: sqlite3.Connection, as_of: str) -> dict:
    out = {"as_of": as_of, "sources": {}}
    for table, source in (("ths_web_membership_snapshot", "iwencai_web"),
                          ("em_board_membership_snapshot", "em_slist")):
        try:
            rows = conn.execute(
                f"SELECT snapshot_date, COUNT(DISTINCT code),"
                f" COUNT(DISTINCT {'concept_name' if source == 'iwencai_web' else 'board_name'}),"
                f" COUNT(*) FROM {table} WHERE snapshot_date<=?"
                f" GROUP BY snapshot_date ORDER BY snapshot_date DESC LIMIT 10",
                (as_of,)).fetchall()
        except sqlite3.Error:
            out["sources"][source] = []
            continue
        out["sources"][source] = [
            {"date": r[0], "stocks": r[1], "boards": r[2], "rows": r[3]}
            for r in rows]
    return out


def _source_status(conn: sqlite3.Connection, *, table: str, source: str,
                   reason_prefix: str, as_of: str) -> dict:
    try:
        latest = _latest(conn, table, as_of)
    except sqlite3.Error:
        return {"source": source, "available": False,
                "reason": f"no_{reason_prefix}_table", "fresh": False}
    if not latest:
        return {"source": source, "available": False,
                "reason": f"no_{reason_prefix}_snapshot", "fresh": False}
    gap = _gap(conn, latest, as_of)
    stocks = conn.execute(
        f"SELECT COUNT(DISTINCT code) FROM {table} WHERE snapshot_date=?",
        (latest,)).fetchone()[0]
    fresh = int(stocks) >= MIN_STOCKS and gap <= MAX_AGE_TRADING_DAYS
    return {"source": source, "available": True, "latest": latest,
            "stocks": int(stocks), "gap_trading_days": gap,
            "max_age_trading_days": MAX_AGE_TRADING_DAYS,
            "reason": ("ok" if fresh else
                       ("partial_day" if int(stocks) < MIN_STOCKS
                        else "stale")),
            "fresh": fresh}


def source_status(conn: sqlite3.Connection, as_of: str) -> dict:
    """Per-source freshness for the digest (no ranking, no gates applied)."""
    return {"as_of": as_of,
            "sources": {
                "iwencai_web": _source_status(
                    conn, table="ths_web_membership_snapshot",
                    source="iwencai_web", reason_prefix="ths_web", as_of=as_of),
                "em_slist": _source_status(
                    conn, table="em_board_membership_snapshot",
                    source="em_slist", reason_prefix="em_board", as_of=as_of),
            }}


def _recent_trading_days(conn: sqlite3.Connection, as_of: str,
                         n: int = 3) -> list[str]:
    rows = conn.execute(
        "SELECT date FROM stock_daily WHERE date<=? GROUP BY date"
        " HAVING COUNT(*)>=1000 ORDER BY date DESC LIMIT ?", (as_of, n)
    ).fetchall()
    return sorted(str(r[0]) for r in rows)


def groups_on(conn: sqlite3.Connection, source: str, day: str, *,
              min_stocks: int | None = None,
              max_board_size: int | None = None,
              ) -> dict[str, set[str]] | None:
    """One dated snapshot's groups (same filters); ``None`` if not full."""
    if min_stocks is None:
        min_stocks = MIN_STOCKS
    if max_board_size is None:
        max_board_size = MAX_BOARD_SIZE
    if source == "iwencai_web":
        table, name_col = "ths_web_membership_snapshot", "concept_name"
    else:
        table, name_col = "em_board_membership_snapshot", "board_name"
    try:
        stocks = conn.execute(
            f"SELECT COUNT(DISTINCT code) FROM {table} WHERE snapshot_date=?",
            (day,)).fetchone()[0]
        if int(stocks) < int(min_stocks):
            return None
        groups: dict[str, set[str]] = {}
        for row in conn.execute(
                f"SELECT {name_col}, code FROM {table} WHERE snapshot_date=?",
                (day,)):
            name = str(row[0]).strip()
            if is_theme(name):
                groups.setdefault(name, set()).add(str(row[1]))
    except sqlite3.Error:
        return None
    too_broad = [n for n, m in groups.items() if len(m) > int(max_board_size)]
    for name in too_broad:
        groups.pop(name, None)
    return groups


def has_full_history(conn: sqlite3.Connection, source: str, as_of: str,
                     *, days: int = 3) -> bool:
    recent = _recent_trading_days(conn, as_of, days)
    if len(recent) < days:
        return False
    return all(groups_on(conn, source, d) is not None for d in recent)
