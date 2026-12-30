# -*- coding: utf-8 -*-
"""每日市场结构 + 题材雷达（**监控/研究**，不改订单）。

为什么只做报告：题材/涨停派生因子在本仓的早期体检里没有可部署的 alpha 证据；
集中度风险已由行业上限（篮子与组织风控各一条 30%）管住。本模块的输出只进
日报、面板与问财，不参与选股/下单。

## 题材综合分（quant.zizizaizai.com 公开公式逐字）

    40×min(均值涨幅, 5%)/5% + 20×上涨占比
    + 20×min(涨幅>5%占比, 30%)/30% + 20×min(涨停占比, 10%)/10%

入选（四项同时）：有效行情 ≥5 家、覆盖 ≥80% 成分、均值涨幅 >0、至少半数上涨。

## 口径边界（⛔ 不粉饰）

- 分组默认**行业**（`stocks.industry_sw_l1`，PIT，覆盖 77.6%）；概念/题材
  用**东财 slist 的个股→板块**逐日快照（`em_board_membership_snapshot`）。
- ⛔ **同花顺 5 页快照不是成分**：实测其分页按当日涨跌幅降序（field/199112），
  前 5 页 = 当天涨幅前 50 名；p6+ 直接 chameleon 挑战。82 天的
  `concept_member_snapshot` 是**涨幅样本**，只能当“样本”看，不能当 membership。
- 概念组不做持续性徽标；持续性只给行业（近 3 个交易日 ≥2 天进前 `top_n`
  且综合分 ≥75，本地透明规则，⛔ 不是对方的 v6）。
- 涨停判定用 `limit_up.is_limit_up` + 当前名称 ST 判定（历史 ST 名称不可得，
  影响限于主板 ST 的 5% 板）；`stock_daily.limit_up` 列实测全为 NULL。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.analysis.limit_up import is_limit_up
from src.utils.st_filter import is_st_name

__all__ = [
    "build_structure",
    "industry_members",
    "persistence",
    "theme_scores",
    "write_structure",
]

MIN_QUOTES = 5
MIN_COVERAGE = 0.80
MAIN_UPTREND_SCORE = 75.0
CAP_AVG_PCT = 5.0
CAP_GT5_RATIO = 0.30
CAP_LIMIT_RATIO = 0.10
PERSISTENCE_DAYS = 3
MIN_ROWS_PER_DAY = 1000

METHOD = {
    "formula": ("score = 40*min(avg_change,5)/5 + 20*up_ratio + "
                "20*min(gt5_ratio,0.30)/0.30 + 20*min(limit_up_ratio,0.10)/0.10"),
    "eligibility": ("quotes>=5 and coverage>=0.80 and avg_change>0 and "
                    "up_ratio>=0.5"),
    "persistence": ("industry only: >=2 of last 3 trading days in top_n and "
                    "score>=75; local transparent rule, NOT the vendor's v6"),
    "concepts": ("EM slist stock->boards, daily snapshot; region/index/style "
                 "boards excluded; no persistence badge"),
    "limit_up": ("is_limit_up(code, current ST name, change_pct); the "
                 "stock_daily.limit_up column is NULL in production"),
}


def _conn(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _default_market_db() -> str:
    from src.utils.config_loader import get_storage_path
    return str(get_storage_path("database.market_db"))


def _latest_day(conn: sqlite3.Connection, as_of: str,
                *, min_rows: int | None = None) -> tuple[str | None, int]:
    if min_rows is None:
        min_rows = MIN_ROWS_PER_DAY
    row = conn.execute(
        "SELECT date, COUNT(*) AS n FROM stock_daily WHERE date<=?"
        " GROUP BY date HAVING n>=? ORDER BY date DESC LIMIT 1",
        (as_of, min_rows)).fetchone()
    return (row["date"], int(row["n"])) if row else (None, 0)


def _recent_days(conn: sqlite3.Connection, as_of: str,
                 n: int = PERSISTENCE_DAYS) -> list[str]:
    return [r["date"] for r in conn.execute(
        "SELECT date, COUNT(*) AS c FROM stock_daily WHERE date<=?"
        " GROUP BY date HAVING c>=? ORDER BY date DESC LIMIT ?",
        (as_of, MIN_ROWS_PER_DAY, n)).fetchall()]


def industry_members(conn: sqlite3.Connection) -> dict[str, set[str]]:
    """``{industry: {code}}``；NULL/空白行业不并成一个假行业。"""
    groups: dict[str, set[str]] = {}
    for row in conn.execute(
            "SELECT code, industry_sw_l1 FROM stocks"
            " WHERE industry_sw_l1 IS NOT NULL AND TRIM(industry_sw_l1)<>''"):
        groups.setdefault(str(row["industry_sw_l1"]).strip(), set()).add(
            str(row["code"]))
    return groups


def _quotes(conn: sqlite3.Connection, as_of: str) -> dict[str, dict]:
    out = {}
    for row in conn.execute(
            "SELECT d.code, d.change_pct, s.name FROM stock_daily d"
            " LEFT JOIN stocks s ON s.code=d.code WHERE d.date=?",
            (as_of,)):
        chg = row["change_pct"]
        if chg is None:
            continue
        out[str(row["code"])] = {
            "change_pct": float(chg),
            "limit_up": bool(is_limit_up(str(row["code"]),
                                         1 if is_st_name(row["name"]) else 0,
                                         chg)),
        }
    return out


def _theme_row(name: str, members: set[str], quotes: dict[str, dict]) -> dict:
    valid = [quotes[code] for code in members if code in quotes]
    total = len(members)
    n = len(valid)
    coverage = (n / total) if total else 0.0
    if n:
        changes = [q["change_pct"] for q in valid]
        avg = sum(changes) / n
        up = sum(1 for c in changes if c > 0)
        gt5 = sum(1 for c in changes if c > 5.0)
        limit = sum(1 for q in valid if q["limit_up"])
    else:
        avg = up = gt5 = limit = 0
    up_ratio = (up / n) if n else 0.0
    gt5_ratio = (gt5 / n) if n else 0.0
    limit_ratio = (limit / n) if n else 0.0
    score = (40.0 * max(0.0, min(avg, CAP_AVG_PCT)) / CAP_AVG_PCT
             + 20.0 * up_ratio
             + 20.0 * min(gt5_ratio, CAP_GT5_RATIO) / CAP_GT5_RATIO
             + 20.0 * min(limit_ratio, CAP_LIMIT_RATIO) / CAP_LIMIT_RATIO)
    eligible = (n >= MIN_QUOTES and coverage >= MIN_COVERAGE and avg > 0
                and up_ratio >= 0.5)
    reasons = []
    if n < MIN_QUOTES:
        reasons.append("quotes<5")
    if coverage < MIN_COVERAGE:
        reasons.append("coverage<80%")
    if avg <= 0:
        reasons.append("avg<=0")
    if up_ratio < 0.5:
        reasons.append("up_ratio<50%")
    return {
        "theme": name, "members": total, "quotes": n,
        "coverage": round(coverage, 4), "avg_change": round(avg, 4),
        "up_ratio": round(up_ratio, 4), "gt5_ratio": round(gt5_ratio, 4),
        "limit_up_ratio": round(limit_ratio, 4), "limit_up": int(limit),
        "score": round(score, 4), "eligible": eligible,
        "ineligible_reasons": reasons, "rank": None,
    }


def theme_scores(conn: sqlite3.Connection, groups: dict[str, set[str]],
                 as_of: str, *, top_n: int = 10) -> dict:
    """单日分组评分；排名只在**入选**组内（1 起）。"""
    quotes = _quotes(conn, as_of)
    rows = [_theme_row(name, members, quotes)
            for name, members in sorted(groups.items())]
    eligible = sorted((r for r in rows if r["eligible"]),
                      key=lambda r: (-r["score"], r["theme"]))
    for i, row in enumerate(eligible, 1):
        row["rank"] = i
    def _order(row: dict) -> tuple:
        if row["rank"] is not None:
            return (0, row["rank"], row["theme"])
        return (1, -row["score"], row["theme"])

    return {
        "as_of": as_of,
        "groups": len(rows),
        "eligible": len(eligible),
        "top": [r["theme"] for r in eligible[:top_n]],
        "themes": sorted(rows, key=_order),
        "quotes": len(quotes),
    }


def persistence(conn: sqlite3.Connection, groups: dict[str, set[str]],
                as_of: str, *, top_n: int = 10) -> dict:
    """行业持续性：近 3 个交易日 ≥2 天进前 top_n 且当日 ≥75 ⇒ main_uptrend。"""
    days = _recent_days(conn, as_of)
    if len(days) < PERSISTENCE_DAYS:
        return {"state": "insufficient_history", "days": days,
                "required_days": PERSISTENCE_DAYS}
    per_day = []
    for day in days:
        snap = theme_scores(conn, groups, day, top_n=top_n)
        per_day.append({r["theme"]: (r["rank"], r["score"])
                        for r in snap["themes"] if r["eligible"]})
    today = per_day[0]
    labels = {}
    for theme, (rank, score) in today.items():
        top_days = sum(
            1 for d in per_day
            if theme in d and d[theme][0] is not None
            and d[theme][0] <= top_n and d[theme][1] >= MAIN_UPTREND_SCORE)
        if top_days >= 2 and score >= MAIN_UPTREND_SCORE:
            state = "main_uptrend"
        elif rank is not None and rank <= top_n:
            state = "rotation"
        else:
            state = "watch"
        labels[theme] = {
            "state": state, "top_days": top_days,
            "scores": [per_day[i].get(theme, (None, None))[1]
                       for i in range(len(per_day))],
        }
    return {"state": "ok", "days": days, "required_days": PERSISTENCE_DAYS,
            "main_uptrend": sorted(k for k, v in labels.items()
                                   if v["state"] == "main_uptrend"),
            "labels": labels}


def concept_persistence(conn: sqlite3.Connection, source: str, as_of: str,
                        top_n: int = 10) -> dict:
    """Concept persistence only when the SAME source has 3 full trading days."""
    from src.analysis import board_membership
    days = _recent_days(conn, as_of)
    if len(days) < PERSISTENCE_DAYS:
        return {"state": "insufficient_history", "days": days,
                "required": PERSISTENCE_DAYS, "source": source}
    snaps = []
    for day in days:
        groups = board_membership.groups_on(conn, source, day)
        if groups is None:
            return {"state": "insufficient_history",
                    "reason": f"no_full_snapshot:{day}", "days": days,
                    "required": PERSISTENCE_DAYS, "source": source}
        snaps.append(theme_scores(conn, groups, day, top_n=top_n))
    today = snaps[0]
    labels = {}
    for row in today["themes"]:
        theme = row["theme"]
        if row.get("rank") is None:
            continue
        top_days = 0
        for snap in snaps:
            match = next((r for r in snap["themes"] if r["theme"] == theme),
                         None)
            if (match and match.get("rank") is not None
                    and match["rank"] <= top_n
                    and match["score"] >= MAIN_UPTREND_SCORE):
                top_days += 1
        labels[theme] = {
            "state": ("main_uptrend"
                      if top_days >= 2
                      and row["score"] >= MAIN_UPTREND_SCORE else "rotation"),
            "top_days": top_days}
    return {"state": "ok", "source": source, "days": days, "labels": labels,
            "main_uptrend": sorted(k for k, v in labels.items()
                                   if v["state"] == "main_uptrend")}


def build_structure(as_of: str | None = None, *,
                    market_db: str | None = None,
                    top_n: int = 10) -> dict:
    """当日市场结构报告（纯读；不写库）。"""
    path = market_db or _default_market_db()
    conn = _conn(path)
    unknowns: list[str] = []
    try:
        requested = as_of
        day, rows = _latest_day(conn, as_of or "9999-12-31")
        if day is None:
            return {"ok": False, "status": "alert", "as_of": None,
                    "requested_date": requested,
                    "unknowns": ["no_stock_daily_rows"], "inputs": {},
                    "generated_at": datetime.now(timezone.utc).isoformat(
                        timespec="seconds")}
        if requested and day != requested:
            unknowns.append(f"requested_date_not_complete:{requested}")

        breadth = None
        try:
            from src.analysis.market_breadth import compute_daily_breadth
            breadth = compute_daily_breadth(day)
        except Exception as exc:  # noqa: BLE001
            unknowns.append(f"breadth_unavailable:{type(exc).__name__}")
        if breadth is None:
            unknowns.append("breadth_none")

        ma20 = None
        try:
            from src.analysis.regime import compute_market_breadth
            ma20 = compute_market_breadth(asof=day)
        except Exception as exc:  # noqa: BLE001
            unknowns.append(f"ma20_unavailable:{type(exc).__name__}")

        sentiment: dict = {}
        try:
            from src.analysis.short_term_sentiment import (
                get_sentiment_cycle, sentiment_temperature)
            cycle = get_sentiment_cycle(day)
            temp = sentiment_temperature(day)
            sentiment = {"cycle": cycle, "temperature": temp}
        except Exception as exc:  # noqa: BLE001
            unknowns.append(f"sentiment_unavailable:{type(exc).__name__}")

        groups = industry_members(conn)
        industry = theme_scores(conn, groups, day, top_n=top_n)
        persist = persistence(conn, groups, day, top_n=top_n)

        from src.analysis import board_membership
        ths_groups, ths_meta = board_membership.load_ths_web_groups(
            conn, as_of or day)
        em_groups, em_meta = board_membership.load_em_groups(
            conn, as_of or day)
        chosen = None
        # 有 3 个交易日完整历史的那一源优先（概念持续性才有意义）；
        # 两源都没有历史时，仍用新鲜的问财网页快照（observed_only）。
        for c_groups, c_meta, mode in (
                (ths_groups, ths_meta, "ths_web"),
                (em_groups, em_meta, "em_boards")):
            if c_groups is not None and board_membership.has_full_history(
                    conn, c_meta["source"], day):
                chosen = (c_groups, c_meta, mode)
                break
        if chosen is None:
            for c_groups, c_meta, mode in (
                    (ths_groups, ths_meta, "ths_web"),
                    (em_groups, em_meta, "em_boards")):
                if c_groups is not None:
                    chosen = (c_groups, c_meta, mode)
                    break
        if chosen is None:
            unknowns.append(ths_meta.get("reason", "no_ths_web_snapshot"))
            unknowns.append(em_meta.get("reason", "no_em_board_snapshot"))
            concept_block = {"mode": "unknown", **em_meta}
        else:
            concepts, concept_meta, mode = chosen
            c_scores = theme_scores(conn, concepts, day, top_n=top_n)
            concept_block = {"mode": mode, **concept_meta,
                             "scores": c_scores,
                             "persistence": concept_persistence(
                                 conn, concept_meta["source"], day, top_n),
                             "note": "concept persistence gated on 3 full days"}

        inputs = {
            "stock_daily": {"date": day, "rows": rows},
            "industry_map": {"groups": len(groups)},
            "concept_snapshot": concept_block.get("mapping_as_of"),
        }
        # 「今天没有入选行业」是一个合法的市场状态（普跌日），不是数据缺失；
        # 只有广度算不出来才是 alert。没有入选组单独记 note，digest 用 warn。
        status = "alert" if breadth is None else "ok"
        note = None if industry["eligible"] else "no_eligible_theme"
        report = {
            "ok": status == "ok",
            "status": status,
            "note": note,
            "as_of": day,
            "requested_date": requested,
            "generated_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"),
            "breadth": breadth,
            "ma20_above_ratio": ma20,
            "sentiment": sentiment,
            "themes": {"industry": industry, "concept": concept_block,
                       "persistence": persist},
            "inputs": inputs,
            "unknowns": unknowns,
            "method": METHOD,
        }
        return report
    finally:
        conn.close()


def _md(report: dict) -> str:
    lines = [f"# 市场结构 {report.get('as_of')}", "",
             f"status: **{report.get('status')}**", ""]
    b = report.get("breadth") or {}
    if b:
        lines += [
            f"- 上涨/下跌: {b.get('up')}/{b.get('down')} "
            f"(平 {b.get('flat')}, 上涨占比 {b.get('up_down_ratio')})",
            f"- 涨停/跌停: {b.get('limit_up_count')}/{b.get('limit_down_count')}",
            f"- 均值涨幅: {b.get('avg_change_pct')}% · 成交额 {b.get('total_turnover')} 亿",
        ]
    lines.append(f"- MA20 上方占比: {report.get('ma20_above_ratio')}")
    sent = report.get("sentiment") or {}
    if sent:
        cyc = sent.get("cycle") or {}
        temp = sent.get("temperature") or {}
        lines.append(f"- 情绪: {cyc.get('cycle')} · 温度 "
                     f"{temp.get('temperature') if isinstance(temp, dict) else temp}")
    ind = (report.get("themes") or {}).get("industry") or {}
    persist = (report.get("themes") or {}).get("persistence") or {}
    labels = persist.get("labels") or {}
    lines += ["", "## 行业题材雷达（入选）", ""]
    if ind.get("themes"):
        lines.append("| 排名 | 行业 | 综合分 | 均值涨幅 | 上涨占比 | 涨停占比 | 持续性 |")
        lines.append("|---|---|---|---|---|---|---|")
        for row in ind["themes"]:
            if row.get("rank") is None:
                continue
            lab = (labels.get(row["theme"]) or {}).get("state", "-")
            lines.append(f"| {row['rank']} | {row['theme']} | {row['score']} | "
                         f"{row['avg_change']}% | {row['up_ratio']} | "
                         f"{row['limit_up_ratio']} | {lab} |")
    else:
        lines.append("（无入选行业）")
    concept = (report.get("themes") or {}).get("concept") or {}
    lines += ["", f"## 概念/题材（{concept.get('mode')}）", ""]
    if concept.get("mode") in ("em_boards", "ths_web"):
        lines.append(f"source={concept.get('source')} · mapping_as_of={concept.get('mapping_as_of')}"
                     f" · gap={concept.get('gap_trading_days')} 交易日 · "
                     f"股票 {concept.get('stocks')} · 题材 {concept.get('boards')} 个"
                     "（无徽标）")
        for row in (concept.get("scores") or {}).get("themes", []):
            if row.get("rank") is not None and row["rank"] <= 5:
                lines.append(f"- {row['theme']}: {row['score']}")
    else:
        lines.append(f"unknown: {concept.get('reason')}")
    if report.get("unknowns"):
        lines += ["", "## unknowns", ""] + [
            f"- {u}" for u in report["unknowns"]]
    lines += ["", "> 监控/研究用途，不构成买卖信号；不改订单。"]
    return "\n".join(lines) + "\n"


def write_structure(report: dict, *, logs_root: str | Path | None = None,
                    top_n: int = 20) -> dict:
    """写 ``logs/structure/<as_of>.json|md`` 与面板的 latest 视图。"""
    root = Path(logs_root) if logs_root else (
        Path(__file__).resolve().parents[2] / "logs")
    day = report.get("as_of")
    if not day:
        return {"ok": False, "reason": "no_as_of"}
    out_dir = root / "structure"
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{day}.json"
    md_path = out_dir / f"{day}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True)
                         + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(_md(report), encoding="utf-8", newline="\n")
    panel = root / "research" / "panel"
    panel.mkdir(parents=True, exist_ok=True)
    industry_rows = [r for r in ((report.get("themes") or {}).get("industry")
                                 or {}).get("themes", [])
                     if r.get("rank") is not None][:top_n]
    labels = (((report.get("themes") or {}).get("persistence") or {})
              .get("labels") or {})
    compact = {
        "as_of": day, "status": report.get("status"),
        "generated_at": report.get("generated_at"),
        "top_industries": [
            {"theme": r["theme"], "score": r["score"], "rank": r["rank"],
             "persistence": (labels.get(r["theme"]) or {}).get("state")}
            for r in industry_rows],
        "unknowns": report.get("unknowns", []),
    }
    (panel / "structure.json").write_text(
        json.dumps(compact, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    return {"ok": True, "json": str(json_path), "md": str(md_path),
            "panel": str(panel / "structure.json")}
