# -*- coding: utf-8 -*-
"""Question → intent → a whitelisted metric query. Never free-form SQL.

Layers
------
1. ``parse_question`` — local rules for the common shapes (symbol + metric,
   ranking, news, macro, screening). This is the default and needs no model.
2. ``answer`` — executes one of a fixed set of functions:
   ``stock_facts``, ``rank``, ``screen`` (via ``query_iwencai_stocks``, which
   already falls back 问财 → 妙想 → local rules), ``news``, ``notice``,
   ``macro``, ``explain_metric``. No function accepts SQL text.
3. Every reply carries ``facts`` (label/value/unit/source/as_of), ``citations``
   and ``unknowns``. Insufficient evidence is an explicit unknown, never a
   guess.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from pathlib import Path

from src.ask import metrics as metric_mod

DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MAX_QUESTION = 500
_INJECTION = re.compile(
    r"\b(drop|delete|insert|update|alter|attach|detach|pragma|vacuum)\b"
    r"|sqlite_master|sqlite_schema|union\s+select|;--|--\s*$",
    re.IGNORECASE)
_SYMBOL = re.compile(r"(?<!\d)([0368]\d{5})(?!\d)")
_METRIC_WORDS = {
    "涨幅": "change_pct", "涨跌": "change_pct", "收盘": "close",
    "成交额": "amount", "成交": "amount", "市盈率": "pe_ttm",
    "pe": "pe_ttm", "市净率": "pb", "pb": "pb", "市值": "total_mv",
    "换手": "turnover",
}


class AskRejected(ValueError):
    """The question is unsafe or malformed; the server returns 400."""


def _reject(question: str) -> str:
    q = (question or "").strip()
    if not q:
        raise AskRejected("empty_question")
    if len(q) > MAX_QUESTION:
        raise AskRejected("question_too_long")
    if _INJECTION.search(q):
        raise AskRejected("unsafe_question")
    return q


def parse_question(question: str) -> dict:
    q = _reject(question)
    symbol = _SYMBOL.search(q)
    metric = next((v for k, v in _METRIC_WORDS.items() if k in q.lower()), None)
    top = re.search(r"前\s*(\d+)|(\d+)\s*(?:只|个|名)", q)
    top_n = int(next(g for g in top.groups() if g)) if top else 10
    if re.search(r"新闻|资讯", q):
        return {"intent": "news", "symbol": symbol.group(1) if symbol else None,
                "top_n": top_n}
    if "公告" in q:
        return {"intent": "notice", "symbol": symbol.group(1) if symbol else None}
    if re.search(r"宏观|GDP|CPI|PMI|社融|利率", q, re.IGNORECASE):
        return {"intent": "macro"}
    if symbol and re.search(r"属于|所属|哪些概念|什么概念", q):
        return {"intent": "concept", "symbol": symbol.group(1), "question": q}
    if re.search(r"概念", q) and (
            re.search(r"概念股|有哪些|哪些股票|成分|成员|列表|包含", q)):
        return {"intent": "concept", "symbol": None, "question": q}
    if re.search(r"选股|筛选|连续|低于|高于|大于|小于|条件", q):
        return {"intent": "screen", "query": q}
    if re.search(r"市场结构|题材雷达|今日题材|市场宽度|市场情绪|情绪周期", q):
        return {"intent": "structure"}
    if symbol and re.search(r"体检|尽调|档案|dossier", q, re.IGNORECASE):
        return {"intent": "dossier", "symbol": symbol.group(1)}
    if re.search(r"什么是|解释|含义", q) and metric:
        return {"intent": "explain", "metric": metric}
    if re.search(r"排名|最大|最高|最低|最小|多的", q) or re.search(
            r"前\s*\d+", q):
        return {"intent": "rank", "metric": metric or "change_pct",
                "top_n": top_n}
    if symbol or metric:
        return {"intent": "facts", "symbol": symbol.group(1) if symbol else None,
                "metric": metric}
    return {"intent": "unknown", "question": q}


def _ro(db: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def _resolve_symbol(conn: sqlite3.Connection, symbol: str | None) -> str | None:
    if symbol:
        return symbol
    return None


def _stock_facts(conn, metrics, symbol: str | None, as_of: str | None) -> dict:
    if not symbol:
        return {"ok": False, "unknowns": ["未识别到股票代码（6 位）"]}
    facts, citations, unknowns = [], [], []
    for name in ("close", "change_pct", "amount", "pe_ttm", "pb", "total_mv"):
        value, day = metric_mod.latest(conn, metrics, name, symbol, as_of)
        spec = metrics["metrics"][name]
        if value is None:
            unknowns.append(f"{spec['label']} 无数据")
            continue
        facts.append({"label": spec["label"], "value": value,
                      "unit": spec["unit"], "as_of": day})
        citations.append({"table": spec["table"], "column": spec["column"],
                          "symbol": symbol, "as_of": day})
    # 20-day adjusted return (a definition, not an ad-hoc number).
    try:
        rows = conn.execute(
            "SELECT date, close FROM stock_daily_qfq WHERE code=? AND close>0"
            " ORDER BY date DESC LIMIT 21", (symbol,)).fetchall()
        if len(rows) == 21:
            ret20 = float(rows[0][1]) / float(rows[-1][1]) - 1.0
            facts.append({"label": "20日涨跌幅", "value": round(ret20, 6),
                          "unit": "%", "as_of": str(rows[0][0])[:10]})
            citations.append({"table": "stock_daily_qfq", "column": "close",
                              "symbol": symbol, "as_of": str(rows[0][0])[:10]})
    except sqlite3.Error:
        unknowns.append("20日涨跌幅不可算")
    answer = f"{symbol}：" + "；".join(
        f"{f['label']}={f['value']:g}{f['unit']}" for f in facts)
    return {"ok": bool(facts), "answer": answer, "facts": facts,
            "citations": citations, "unknowns": unknowns, "engine": "local_metrics"}


def _rank(conn, metrics, metric: str, as_of: str | None, top_n: int) -> dict:
    if metric not in metrics["metrics"]:
        return {"ok": False, "unknowns": [f"未知指标 {metric}"]}
    rows, day = metric_mod.rank(conn, metrics, metric, as_of, top_n)
    spec = metrics["metrics"][metric]
    if not rows:
        return {"ok": False, "unknowns": ["排名无数据"], "engine": "local_metrics"}
    facts = [{"rank": i + 1, "symbol": r["symbol"],
              "value": r["value"], "unit": spec["unit"]} for i, r in enumerate(rows)]
    return {"ok": True,
            "answer": f"{day} {spec['label']} 前 {len(rows)} 名",
            "facts": facts,
            "citations": [{"table": spec["table"], "column": spec["column"],
                           "as_of": day}],
            "unknowns": [], "engine": "local_metrics"}


def _screen(question: str) -> dict:
    try:
        from src.agent.tools.iwencai_query import query_iwencai_stocks
    except Exception as exc:  # noqa: BLE001 - the service must not crash
        return {"ok": False, "unknowns": [f"选股工具不可用: {type(exc).__name__}"],
                "engine": "unavailable"}
    try:
        rows = query_iwencai_stocks(question, limit=10) or []
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "unknowns": [f"选股失败: {type(exc).__name__}"],
                "engine": "error"}
    if not rows:
        return {"ok": False,
                "unknowns": ["问财/妙想/本地规则均未返回结果（不是「没有符合条件的股票」）"],
                "engine": "none"}
    engine = str(rows[0].get("source_label") or "unknown")
    facts = [{"rank": i + 1, "symbol": r.get("code"), "name": r.get("name"),
              "price": r.get("price"), "change_pct": r.get("change_pct")}
             for i, r in enumerate(rows)]
    return {"ok": True, "answer": f"筛选出 {len(rows)} 只（来源 {engine}）",
            "facts": facts,
            "citations": [{"source": engine, "tool": "query_iwencai_stocks"}],
            "unknowns": [], "engine": engine}


def _news(conn, symbol: str | None, top_n: int) -> dict:
    if not symbol:
        return {"ok": False, "unknowns": ["未识别到股票代码"], "engine": "local_news"}
    try:
        rows = conn.execute(
            "SELECT title, publish_time, url FROM news_articles"
            " WHERE title LIKE ? OR content LIKE ?"
            " ORDER BY publish_time DESC LIMIT ?",
            (f"%{symbol}%", f"%{symbol}%", int(top_n))).fetchall()
    except sqlite3.Error as exc:
        return {"ok": False, "unknowns": [f"新闻表不可读: {type(exc).__name__}"],
                "engine": "local_news"}
    if not rows:
        return {"ok": False,
                "unknowns": ["本地新闻库无匹配（语料仅约 6.7k 条，不能据此说没有新闻）"],
                "engine": "local_news"}
    facts = [{"title": r[0], "publish_time": r[1], "url": r[2]} for r in rows]
    return {"ok": True, "answer": f"最近 {len(rows)} 条相关新闻", "facts": facts,
            "citations": [{"table": "news_articles", "as_of": "publish_time"}],
            "unknowns": [], "engine": "local_news"}


def _structure(root: str | Path | None = None) -> dict:
    """Read the latest ``logs/structure/<date>.json`` (never recompute)."""
    root = (Path(root) if root is not None else
            Path(__file__).resolve().parents[2] / "logs" / "structure")
    files = sorted(root.glob("*.json")) if root.is_dir() else []
    if not files:
        return {"ok": False, "unknowns": ["no_structure_report"],
                "engine": "market_structure"}
    report = json.loads(files[-1].read_text(encoding="utf-8"))
    industry = (report.get("themes") or {}).get("industry") or {}
    labels = ((report.get("themes") or {}).get("persistence") or {}).get(
        "labels") or {}
    facts = []
    for row in industry.get("themes", []):
        if row.get("rank") is None or row["rank"] > 5:
            continue
        facts.append({
            "rank": row["rank"], "theme": row["theme"],
            "score": row["score"], "avg_change": row["avg_change"],
            "up_ratio": row["up_ratio"],
            "persistence": (labels.get(row["theme"]) or {}).get("state"),
        })
    breadth = report.get("breadth") or {}
    answer = (
        f"{report.get('as_of')} 市场结构：上涨/下跌 "
        f"{breadth.get('up')}/{breadth.get('down')}，"
        f"MA20 上方占比 {report.get('ma20_above_ratio')}；"
        f"行业前五 {[f['theme'] for f in facts]}。"
        "报告只做监控，不构成买卖信号。")
    unknowns = list(report.get("unknowns") or [])
    if report.get("as_of") != date.today().isoformat():
        unknowns.append(f"report_as_of:{report.get('as_of')}")
    return {"ok": True, "answer": answer, "facts": facts,
            "citations": [{"file": str(files[-1]),
                           "as_of": report.get("as_of")}],
            "unknowns": unknowns, "engine": "market_structure"}


def _concept(conn: sqlite3.Connection, parsed: dict) -> dict:
    """Concept membership from the best available snapshot (iwencai -> EM)."""
    from src.analysis import board_membership as bm
    as_of = date.today().isoformat()
    groups, meta = bm.load_ths_web_groups(conn, as_of)
    ths_reason = None
    if groups is None:
        ths_reason = meta.get("reason")
        groups, meta = bm.load_em_groups(conn, as_of)
    if groups is None:
        return {"ok": False, "engine": "concept_membership",
                "unknowns": [ths_reason or meta.get("reason",
                                                    "no_concept_membership")]}
    unknowns = []
    if ths_reason:
        unknowns.append(f"degraded:{ths_reason}")
    if meta.get("reason"):
        unknowns.append(str(meta["reason"]))
    for key in ("gap_trading_days", "excluded_boards", "too_broad"):
        if meta.get(key):
            unknowns.append(f"{key}:{meta[key]}")
    symbol = parsed.get("symbol")
    if symbol:
        hits = sorted(name for name, members in groups.items()
                      if symbol in members)
        if not hits:
            return {"ok": False, "engine": "concept_membership",
                    "unknowns": [f"{symbol} 不在任何已加载题材中",
                                 f"source:{meta.get('source')}"],
                    "citations": [{"source": meta.get("source"),
                                   "as_of": meta.get("mapping_as_of")}]}
        facts = [{"label": "所属题材", "value": name,
                  "source": meta.get("source"),
                  "as_of": meta.get("mapping_as_of")} for name in hits]
        return {"ok": True, "answer": f"{symbol} 属于 {len(hits)} 个题材",
                "facts": facts, "unknowns": unknowns,
                "citations": [{"table": "concept_membership",
                               "source": meta.get("source"),
                               "as_of": meta.get("mapping_as_of")}],
                "engine": "concept_membership"}
    question = str(parsed.get("question") or "")
    candidates = sorted((name for name in groups if name and name in question),
                        key=lambda name: (-len(name), name))
    if not candidates:
        return {"ok": False, "engine": "concept_membership",
                "unknowns": ["没有精确匹配的题材名（⛔ 不猜）",
                             f"source:{meta.get('source')}"],
                "citations": [{"source": meta.get("source"),
                               "as_of": meta.get("mapping_as_of")}]}
    longest = [name for name in candidates if len(name) == len(candidates[0])]
    if len(longest) > 1:
        return {"ok": False, "engine": "concept_membership",
                "unknowns": [f"多个题材名同长命中: {longest[:5]}（⛔ 不猜）"]}
    concept = longest[0]
    members = sorted(groups[concept])
    limit = int(parsed.get("top_n") or 20)
    names = {}
    try:
        marks = ",".join("?" for _ in members[:limit])
        for row in conn.execute(
                f"SELECT code, name FROM stocks WHERE code IN ({marks})",
                members[:limit]):
            names[str(row[0])] = str(row[1])
    except sqlite3.Error:
        names = {}
    facts = [{"rank": i + 1, "symbol": code,
              "name": names.get(code, ""), "concept": concept}
             for i, code in enumerate(members[:limit])]
    return {"ok": True,
            "answer": f"{concept} 共 {len(members)} 只（展示 {len(facts)} 只）",
            "facts": facts, "unknowns": unknowns,
            "citations": [{"table": "concept_membership",
                           "source": meta.get("source"),
                           "as_of": meta.get("mapping_as_of")}],
            "engine": "concept_membership"}


def _dossier(symbol: str | None, market_db: str) -> dict:
    if not symbol:
        return {"ok": False, "unknowns": ["dossier_needs_a_symbol"],
                "engine": "dossier"}
    from src.research.dossier import build_dossier
    report = build_dossier(symbol, market_db=market_db)
    if not report.get("ok"):
        return {"ok": False,
                "unknowns": report.get("unknowns") or [report.get("reason")],
                "engine": "dossier"}
    ident = (report.get("identity") or {}).get("data") or {}
    price = report.get("price") or {}
    val = report.get("valuation") or {}
    ann = report.get("announcements") or {}
    facts = [
        {"label": "名称", "value": ident.get("name"),
         "source": "stocks", "as_of": report.get("as_of")},
        {"label": "行业", "value": ident.get("industry_sw_l1"),
         "source": "stocks", "as_of": report.get("as_of")},
    ]
    if price.get("ok"):
        facts.append({"label": "收盘", "value": price["data"].get("close"),
                      "unit": "元", "source": "stock_daily",
                      "as_of": price.get("as_of")})
    facts.append({"label": "估值", "value": (
        {"pe_ttm": val["data"].get("pe_ttm"), "pb": val["data"].get("pb")}
        if val.get("ok") else "unknown"), "source": "valuation_daily",
        "as_of": val.get("as_of")})
    facts.append({"label": "公告条数", "value": ann.get("rows", 0)
                  if ann.get("ok") else "unknown",
                  "source": "apocdata_announcements",
                  "as_of": ann.get("as_of")})
    answer = (f"{symbol} 档案：{ident.get('name')}（{ident.get('industry_sw_l1')}）。"
              "缺表/缺行写 unknown；详见 facts。")
    return {"ok": True, "answer": answer, "facts": facts,
            "citations": [{"table": "logs/dossier", "as_of": report.get("as_of")}],
            "unknowns": report.get("unknowns") or [], "engine": "dossier"}


def _miaoxiang(intent: str, question: str) -> dict:
    try:
        from src.data.sources.miaoxiang_client import MiaoxiangClient
        client = MiaoxiangClient()
        if not client.available():
            return {"ok": False, "unknowns": ["妙想未配置（EM_API_KEY 缺失）"],
                    "engine": "miaoxiang"}
        if intent == "notice":
            result = client.research_notice(question)
        else:
            result = client.macro(question)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "unknowns": [f"妙想不可用: {type(exc).__name__}"],
                "engine": "miaoxiang"}
    rows = MiaoxiangClient.rows(result) if hasattr(MiaoxiangClient, "rows") else []
    return {"ok": bool(rows), "answer": "妙想返回结果" if rows else "",
            "facts": rows[:20],
            "citations": [{"source": "miaoxiang", "tool": intent}],
            "unknowns": [] if rows else ["妙想返回空"],
            "engine": "miaoxiang"}


def _explain(metric: str, metrics: dict) -> dict:
    spec = metrics["metrics"].get(metric)
    if not spec:
        return {"ok": False, "unknowns": [f"未登记指标 {metric}"],
                "engine": "dictionary"}
    return {"ok": True,
            "answer": f"{spec['label']}：{spec['table']}.{spec['column']}，单位 {spec['unit']}",
            "facts": [{"metric": metric, **spec}],
            "citations": [{"config": "config/ask_metrics.yaml"}],
            "unknowns": [], "engine": "dictionary"}


def answer(question: str, *, market_db: str | None = None) -> dict:
    q = _reject(question)
    parsed = parse_question(q)
    db = market_db or DEFAULT_MARKET_DB
    metrics = metric_mod.load_metrics()
    conn = _ro(db)
    try:
        intent = parsed["intent"]
        if intent == "facts":
            part = _stock_facts(conn, metrics, parsed.get("symbol"), None)
        elif intent == "rank":
            part = _rank(conn, metrics, parsed["metric"], None, parsed["top_n"])
        elif intent == "news":
            part = _news(conn, parsed.get("symbol"), parsed["top_n"])
        elif intent == "screen":
            part = _screen(q)
        elif intent == "structure":
            part = _structure()
        elif intent == "concept":
            part = _concept(conn, parsed)
        elif intent == "dossier":
            part = _dossier(parsed.get("symbol"), db)
        elif intent in ("notice", "macro"):
            part = _miaoxiang(intent, q)
        elif intent == "explain":
            part = _explain(parsed["metric"], metrics)
        else:
            part = {"ok": False, "unknowns": ["未能识别问题意图；可问代码+指标、排名、新闻、公告、宏观或选股"],
                    "engine": "router"}
    finally:
        conn.close()
    return {"ok": bool(part.get("ok")), "intent": intent, "question": q,
            "answer": part.get("answer", ""),
            "facts": part.get("facts") or [],
            "citations": part.get("citations") or [],
            "unknowns": part.get("unknowns") or [],
            "engine": part.get("engine") or "unknown",
            "semantic_version": metrics.get("version"),
            "as_of": date.today().isoformat()}
