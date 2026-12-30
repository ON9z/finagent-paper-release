# -*- coding: utf-8 -*-
"""个股档案：一只票的**可溯源、带未知**的尽调摘要。

铁律：**缺 = unknown，不是 0/中性**。每段都带 ``source_table``、数据日期
``as_of``、``age_days``；无行 ⇒ ``{"ok": False, "unknown": "no_rows"}``。

本地实测边界（2026-12-06）：
- 无质押 / 解禁 / 减持表 ⇒ 明确 unknown；
- 无分红历史表（``exec_dividend_state`` 是 3 行账户状态，不是历史）；
- ``margin_trading`` 无 symbol 列 ⇒ 只给**全市场**两融，不冒充个股；
- ``news_articles`` 无 symbol 列 ⇒ 只给按名称匹配的条数，标 ``fragile``；
- ``valuation_daily`` 仅 459 只 ⇒ 多数票的估值段是 unknown；
- 基本面用 ``finance_pit``（``pubDate <= as_of``，PIT 正确），不用无披露日的表。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

__all__ = ["build_dossier", "dossier_md", "write_dossier"]

NO_TABLE = {"质押": "pledge", "解禁": "unlock", "减持": "reduction"}


def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _default_market_db() -> str:
    from src.utils.config_loader import get_storage_path
    return str(get_storage_path("database.market_db"))


def _compact_iso(value) -> str | None:
    text = str(value or "").strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text[:10] if text else None


def _age_days(as_of: str, day: str | None) -> int | None:
    if not day:
        return None
    try:
        return (date.fromisoformat(as_of) - date.fromisoformat(day)).days
    except ValueError:
        return None


def _table_has(conn: sqlite3.Connection, table: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,)).fetchone() is not None


def _section(ok: bool, table: str, day: str | None, as_of: str,
             **extra) -> dict:
    out = {"ok": ok, "source_table": table, "as_of": day,
           "age_days": _age_days(as_of, day)}
    out.update(extra)
    return out


def _unknown(table: str, reason: str) -> dict:
    return {"ok": False, "source_table": table, "unknown": reason}


def _pit_codes(symbol: str) -> list[str]:
    suffix = ".SH" if symbol.startswith(("6", "9")) else (
        ".BJ" if symbol.startswith(("4", "8")) else ".SZ")
    return [symbol, symbol + suffix]


def build_dossier(symbol: str, *, as_of: str | None = None,
                  market_db: str | None = None) -> dict:
    symbol = str(symbol or "").strip()
    as_of = (as_of or date.today().isoformat())[:10]
    if not (len(symbol) == 6 and symbol.isdigit()):
        return {"ok": False, "reason": "bad_symbol", "symbol": symbol,
                "as_of": as_of, "unknowns": ["symbol_must_be_six_digits"]}
    path = market_db or _default_market_db()
    conn = _ro(path)
    try:
        stock = conn.execute("SELECT * FROM stocks WHERE code=?",
                             (symbol,)).fetchone()
        if stock is None:
            return {"ok": False, "reason": "unknown_symbol", "symbol": symbol,
                    "as_of": as_of, "unknowns": ["symbol_not_in_stocks"]}
        name = stock["name"] or ""
        identity = _section(True, "stocks", None, as_of, data={
            "code": symbol, "name": name,
            "industry_sw_l1": stock["industry_sw_l1"],
            "industry_sw_l2": stock["industry_sw_l2"],
            "industry_sw_l3": stock["industry_sw_l3"],
            "market": stock["market"], "list_date": stock["list_date"],
        })
        unknowns: list[str] = []

        # 价格
        price = conn.execute(
            "SELECT date, close, change_pct, amount, turnover FROM stock_daily"
            " WHERE code=? AND date<=? ORDER BY date DESC LIMIT 1",
            (symbol, as_of)).fetchone()
        price_block = (_section(True, "stock_daily", price["date"], as_of,
                                data=dict(price)) if price else
                       _unknown("stock_daily", "no_rows"))
        if price is None:
            unknowns.append("price_no_rows")

        # 估值（仅 459 只覆盖）
        val = conn.execute(
            "SELECT date, pe_ttm, pb, mcap_yi, float_mcap_yi, turnover_pct"
            " FROM valuation_daily WHERE symbol=? AND date<=?"
            " ORDER BY date DESC LIMIT 1", (symbol, as_of)).fetchone()
        if val is None:
            val_block = _unknown("valuation_daily", "no_rows")
            unknowns.append("valuation_no_rows")
        else:
            val_block = _section(True, "valuation_daily", val["date"], as_of,
                                 data=dict(val))
            if (_age_days(as_of, val["date"]) or 0) > 5:
                val_block["stale"] = True
                unknowns.append(f"valuation_stale:{val['date']}")

        # 基本面（PIT）
        marks = ",".join("?" for _ in _pit_codes(symbol))
        pit = conn.execute(
            f"SELECT code, statDate, pubDate, payload_json FROM finance_pit"
            f" WHERE table_name='indicator' AND code IN ({marks})"
            f" AND pubDate<=? ORDER BY pubDate DESC LIMIT 1",
            (*_pit_codes(symbol), as_of)).fetchone()
        if pit is None:
            fund_block = _unknown("finance_pit", "no_rows")
            unknowns.append("fundamentals_no_rows")
        else:
            try:
                payload = json.loads(pit["payload_json"] or "{}")
            except json.JSONDecodeError:
                payload = {}
                unknowns.append("fundamentals_payload_invalid")
            keep = {k: payload.get(k) for k in (
                "roe", "inc_revenue_year_on_year", "inc_net_profit_year_on_year",
                "operating_profit", "net_profit", "eps", "bps")}
            fund_block = _section(
                True, "finance_pit", pit["pubDate"], as_of,
                data={"pit_code": pit["code"], "statDate": pit["statDate"],
                      "pubDate": pit["pubDate"], "fields": keep})

        # 公告
        anns = [dict(r) for r in conn.execute(
            "SELECT ann_date, publish_time, category, title, importance,"
            " sentiment FROM apocdata_announcements"
            " WHERE symbol=? AND ann_date<=? ORDER BY ann_date DESC LIMIT 5",
            (symbol, as_of))]
        ann_block = (_section(True, "apocdata_announcements",
                              anns[0]["ann_date"], as_of, rows=len(anns),
                              data=anns) if anns else
                     _unknown("apocdata_announcements", "no_rows"))

        # 股东户数
        holders = conn.execute(
            "SELECT ann_date, end_date, holder_num FROM holder_number"
            " WHERE code=? AND ann_date<=? ORDER BY ann_date DESC LIMIT 1",
            (symbol, as_of.replace("-", ""))).fetchone()
        hold_block = (_section(True, "holder_number",
                               _compact_iso(holders["ann_date"]), as_of,
                               data=dict(holders)) if holders else
                      _unknown("holder_number", "no_rows"))

        # 两融：全市场口径（⛔ 不冒充个股）
        margin = conn.execute(
            "SELECT date, margin_balance, margin_buy, short_balance,"
            " total_balance FROM margin_trading WHERE date<=?"
            " ORDER BY date DESC LIMIT 1", (as_of,)).fetchone()
        margin_block = (_section(True, "margin_trading", margin["date"], as_of,
                                 scope="market", data=dict(margin)) if margin
                        else _unknown("margin_trading", "no_rows"))
        unknowns.append("per_symbol_margin_not_available")

        # 龙虎榜 / 大宗
        def _events(table: str, sql: str, params) -> dict:
            rows = [dict(r) for r in conn.execute(sql, params)]
            return (_section(True, table, rows[0]["date"], as_of, rows=len(rows),
                             data=rows) if rows else _unknown(table, "no_rows"))

        dragon = _events(
            "dragon_tiger",
            "SELECT date, reason, net_amount, buy_amount, sell_amount"
            " FROM dragon_tiger WHERE code=? AND date<=?"
            " ORDER BY date DESC LIMIT 5", (symbol, as_of))
        block = _events(
            "block_trades",
            "SELECT date, deal_price, premium_ratio, deal_amt"
            " FROM block_trades WHERE code=? AND date<=?"
            " ORDER BY date DESC LIMIT 5", (symbol, as_of))

        # 新闻：只给名称匹配条数（无 symbol 链接）
        news_count = conn.execute(
            "SELECT COUNT(*) FROM news_articles WHERE title LIKE ?"
            " AND publish_time<=?", (f"%{name}%", as_of)).fetchone()[0] \
            if name else 0
        news_block = {"ok": False, "source_table": "news_articles",
                      "unknown": "not_linked_to_symbol",
                      "name_match_count": int(news_count), "fragile": True}
        unknowns.append("news_not_linked_to_symbol")

        for label, table in NO_TABLE.items():
            unknowns.append(f"{label}:no_table(no_{table}_table)")
        unknowns.append("dividend_history:no_table")
        unknowns.append("news_name_match_is_fragile")

        return {
            "ok": True,
            "symbol": symbol,
            "as_of": as_of,
            "generated_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"),
            "identity": identity,
            "price": price_block,
            "valuation": val_block,
            "fundamentals": fund_block,
            "announcements": ann_block,
            "holder_number": hold_block,
            "margin": margin_block,
            "dragon_tiger": dragon,
            "block_trades": block,
            "news": news_block,
            "unknowns": unknowns,
            "method": {
                "pit_rule": "finance_pit.pubDate <= as_of; other tables use "
                            "their own date <= as_of",
                "unknown_rule": "no rows / no table => unknown, never zero",
                "margin_scope": "market-wide (margin_trading has no symbol)",
            },
        }
    finally:
        conn.close()


def dossier_md(report: dict) -> str:
    if not report.get("ok"):
        return (f"# 个股档案 {report.get('symbol')}\n\n"
                f"不可生成：{report.get('reason')}\n")
    lines = [f"# 个股档案 {report['symbol']} · {report['as_of']}", ""]
    ident = (report.get("identity") or {}).get("data") or {}
    lines.append(f"- 名称/行业: {ident.get('name')} / "
                 f"{ident.get('industry_sw_l1')} / {ident.get('industry_sw_l2')}")
    price = (report.get("price") or {})
    if price.get("ok"):
        d = price.get("data") or {}
        lines.append(f"- 价格: {d.get('date')} 收盘 {d.get('close')} "
                     f"({d.get('change_pct')}%) · age {price.get('age_days')}d")
    else:
        lines.append(f"- 价格: unknown ({price.get('unknown')})")
    val = report.get("valuation") or {}
    if val.get("ok"):
        d = val.get("data") or {}
        flag = " ⚠stale" if val.get("stale") else ""
        lines.append(f"- 估值: PE {d.get('pe_ttm')} / PB {d.get('pb')} "
                     f"({d.get('date')}){flag}")
    else:
        lines.append(f"- 估值: unknown ({val.get('unknown')})")
    fund = report.get("fundamentals") or {}
    if fund.get("ok"):
        d = fund.get("data") or {}
        lines.append(f"- 基本面: statDate {d.get('statDate')} "
                     f"pubDate {d.get('pubDate')} {d.get('fields')}")
    else:
        lines.append(f"- 基本面: unknown ({fund.get('unknown')})")
    ann = report.get("announcements") or {}
    lines.append(f"- 公告: {ann.get('rows', 0)} 条" if ann.get("ok")
                 else f"- 公告: unknown ({ann.get('unknown')})")
    for title, key in (("龙虎榜", "dragon_tiger"), ("大宗", "block_trades")):
        sec = report.get(key) or {}
        lines.append(f"- {title}: " + (f"{sec.get('rows', 0)} 条"
                                       if sec.get("ok")
                                       else f"unknown ({sec.get('unknown')})"))
    margin = report.get("margin") or {}
    if margin.get("ok"):
        lines.append(f"- 两融（全市场）: {margin['data'].get('date')} "
                     f"余额 {margin['data'].get('margin_balance')}")
    news = report.get("news") or {}
    lines.append(f"- 新闻: 未与代码链接；名称匹配 {news.get('name_match_count')} 条"
                 "（fragile）")
    lines += ["", "## unknowns", ""]
    lines += [f"- {u}" for u in report.get("unknowns", [])]
    lines += ["", "> 只做研究档案；缺数据写 unknown，不写 0。"]
    return "\n".join(lines) + "\n"


def write_dossier(report: dict, *, logs_root: str | Path | None = None) -> dict:
    root = Path(logs_root) if logs_root else (
        Path(__file__).resolve().parents[2] / "logs")
    day = report.get("as_of") or date.today().isoformat()
    out = root / "dossier" / day
    out.mkdir(parents=True, exist_ok=True)
    symbol = report.get("symbol") or "unknown"
    json_path = out / f"{symbol}.json"
    md_path = out / f"{symbol}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True)
                         + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(dossier_md(report), encoding="utf-8", newline="\n")
    return {"ok": bool(report.get("ok")), "json": str(json_path),
            "md": str(md_path)}
