# -*- coding: utf-8 -*-
"""Daily closed-loop digest: task health, data freshness, exposure, alerts.

The seven checks follow the "first week on air" list: task success, data
freshness, exposure P95, signal frequency, 24h error logs, 7-day drawdown and
missing runs. **No data is an alert, not an all-clear** — a watch with nothing
to say is not evidence that nothing happened.

Writes ``logs/digest/<date>.json|md`` and a panel card
(``logs/research/panel/daily_digest.json``; the research advisory's
``panel/digest.json`` is a different file and is not touched). Push is opt-in.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
SYNCS = ("preopen", "midday", "decision", "close", "night")
SYNC_LOG = {"preopen": "PreOpen", "midday": "Midday",
            "decision": "Decision", "close": "Close", "night": "Night"}
ERROR_RE = re.compile(r"\b(ERROR|Traceback|MEMCAP_ABORT|MEMFLOOR_ABORT)\b")
EXPOSURE_WARN, EXPOSURE_FAIL = 0.80, 0.95
DRAWDOWN_WARN, DRAWDOWN_FAIL = -0.05, -0.10
ERROR_WARN, ERROR_FAIL = 10, 50


def _ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _last_json(path: Path) -> dict | None:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        text = line.strip()
        if text.startswith("{") and text.endswith("}"):
            try:
                return json.loads(text)
            except ValueError:
                continue
    return None


def _check_syncs(business_day: str, org_dir: Path) -> dict:
    missing, unclean, stale = [], [], []
    for sync in SYNCS:
        summary = _last_json(org_dir / f"FinAgent_Org_{SYNC_LOG[sync]}.log")
        if not summary:
            missing.append(sync)
            continue
        summary_day = summary.get("trade_date") or summary.get("date")
        if str(summary_day) != business_day:
            stale.append(f"{sync}:{summary.get('trade_date')}")
            continue
        if not summary.get("ok") or not summary.get("clean"):
            unclean.append(sync)
    status = "fail" if missing or stale or unclean else "ok"
    return {"name": "task_success", "status": status,
            "value": {"missing": missing, "stale": stale, "unclean": unclean},
            "detail": "五个 sync 的 ok/clean 与日期"}


def _check_freshness(business_day: str, market_db: str) -> dict:
    try:
        conn = _ro(market_db)
        try:
            daily = conn.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]
            last_trading = conn.execute(
                "SELECT MAX(date) FROM stock_daily_qfq WHERE date<=?",
                (business_day,)).fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"name": "data_freshness", "status": "fail",
                "value": None, "detail": f"市场库不可读: {type(exc).__name__}"}
    ok = bool(daily and last_trading and str(daily)[:10] >= str(last_trading)[:10])
    return {"name": "data_freshness", "status": "ok" if ok else "fail",
            "value": {"stock_daily_max": daily, "last_trading": last_trading},
            "detail": "日线覆盖到最近交易日"}


WATCHED_ACCOUNTS = ("main_paper", "portfolio_2", "agent_paper",
                    "basket_paper")


def _has_paper_schema(market_db: str) -> bool:
    try:
        conn = _ro(market_db)
        try:
            conn.execute("SELECT 1 FROM sim_portfolios LIMIT 1")
            return True
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def _latest_trading_day(market_db: str, business_day: str) -> str | None:
    try:
        conn = _ro(market_db)
        try:
            row = conn.execute(
                "SELECT MAX(date) FROM stock_daily WHERE date<=?",
                (business_day,)).fetchone()
            return str(row[0]) if row and row[0] else None
        finally:
            conn.close()
    except sqlite3.Error:
        return None


def _account_series(market_db: str, account: str) -> list[dict]:
    try:
        conn = _ro(market_db)
        try:
            rows = conn.execute(
                "SELECT s.date, s.total_value, s.cash, s.positions_value"
                " FROM sim_daily_snapshots s JOIN sim_portfolios p"
                " ON p.id=s.portfolio_id WHERE p.name=?"
                " ORDER BY s.date DESC LIMIT 100", (account,)).fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return []
    return [{"date": str(r[0])[:10], "total": float(r[1] or 0),
             "cash": float(r[2] or 0), "positions": float(r[3] or 0)}
            for r in rows]


def _series_by_account(market_db: str) -> dict[str, list[dict]]:
    try:
        conn = _ro(market_db)
        try:
            names = {str(r[0]) for r in conn.execute(
                "SELECT name FROM sim_portfolios WHERE name IS NOT NULL")}
        finally:
            conn.close()
    except sqlite3.Error:
        return {}
    watched = [n for n in WATCHED_ACCOUNTS if n in names]
    watched += sorted(n for n in names
                      if n.startswith("strategy_paper_") and n not in watched)
    return {name: _account_series(market_db, name) for name in watched}


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return ordered[idx]


def _check_exposure(by_account: dict[str, list[dict]],
                    latest_trading: str | None) -> dict:
    values: dict[str, dict] = {}
    failed, warned = [], []
    for account, series in by_account.items():
        if not series:
            values[account] = {"status": "fail", "reason": "no_snapshot"}
            failed.append(account)
            continue
        latest = series[0]["date"]
        if latest_trading and latest < latest_trading:
            values[account] = {"status": "fail",
                               "reason": f"stale_snapshot:{latest}"}
            failed.append(account)
            continue
        ratios = [row["positions"] / row["total"] for row in series
                  if row["total"] > 0]
        p95 = _p95(ratios)
        if p95 is None:
            values[account] = {"status": "fail", "reason": "zero_nav"}
            failed.append(account)
            continue
        status = ("fail" if p95 >= EXPOSURE_FAIL
                  else "warn" if p95 >= EXPOSURE_WARN else "ok")
        values[account] = {"status": status, "p95": round(p95, 4),
                           "latest": latest}
        if status == "fail":
            failed.append(account)
        elif status == "warn":
            warned.append(account)
    status = "fail" if failed else ("warn" if warned else "ok")
    return {"name": "exposure_p95", "status": status,
            "value": {"accounts": values, "failed_accounts": failed,
                      "warned_accounts": warned},
            "detail": ("逐账户；warn>=" + format(EXPOSURE_WARN, ".0%")
                       + " fail>=" + format(EXPOSURE_FAIL, ".0%"))}


def _check_drawdown(by_account: dict[str, list[dict]],
                    latest_trading: str | None) -> dict:
    values: dict[str, dict] = {}
    failed, warned = [], []
    for account, series in by_account.items():
        if not series:
            values[account] = {"status": "fail", "reason": "no_snapshot"}
            failed.append(account)
            continue
        latest = series[0]["date"]
        if latest_trading and latest < latest_trading:
            values[account] = {"status": "fail",
                               "reason": f"stale_snapshot:{latest}"}
            failed.append(account)
            continue
        recent = list(reversed(series[:7]))
        if len(recent) < 2:
            values[account] = {"status": "fail",
                               "reason": "insufficient_history"}
            failed.append(account)
            continue
        peak = recent[0]["total"]
        worst = 0.0
        for row in recent:
            peak = max(peak, row["total"])
            if peak > 0:
                worst = min(worst, row["total"] / peak - 1.0)
        status = ("fail" if worst <= DRAWDOWN_FAIL
                  else "warn" if worst <= DRAWDOWN_WARN else "ok")
        values[account] = {"status": status, "worst": round(worst, 4),
                           "latest": latest, "n": len(recent)}
        if status == "fail":
            failed.append(account)
        elif status == "warn":
            warned.append(account)
    status = "fail" if failed else ("warn" if warned else "ok")
    return {"name": "drawdown_7d", "status": status,
            "value": {"accounts": values, "failed_accounts": failed,
                      "warned_accounts": warned},
            "detail": ("逐账户；warn<=" + format(DRAWDOWN_WARN, ".0%")
                       + " fail<=" + format(DRAWDOWN_FAIL, ".0%"))}


def _check_forecast_scorecard(report: dict | None) -> dict:
    if not report or report.get("error"):
        return {"name": "forecast_scorecard", "status": "fail",
                "value": {"error": (report or {}).get("error")},
                "detail": "记分卡缺失/失败（无数据不是 ok）"}
    status = report.get("status")
    check = ("ok" if status == "ok" else "fail" if status == "fail"
             else "warn")
    horizons = report.get("horizons") or {}
    return {"name": "forecast_scorecard", "status": check,
            "value": {"status": status,
                      "horizons": {k: v.get("status")
                                   for k, v in horizons.items()},
                      "matured": {k: v.get("matured_dates")
                                  for k, v in horizons.items()}},
            "detail": "预测记分卡（record-only；负技能单日即可 fail）"}


def _check_execution_quality(audit_panel: dict | None,
                             latest_trading: str | None) -> dict:
    if not audit_panel or audit_panel.get("error"):
        return {"name": "execution_quality", "status": "fail",
                "value": {"error": (audit_panel or {}).get("error")},
                "detail": "审计报告缺失/失败（无数据不是 ok）"}
    values: dict[str, dict] = {}
    failed, warned = [], []
    high = ("trade_on_rejected_order", "orphan_trade",
            "corporate_action_suspect", "participation_gt_10pct")
    for account, payload in (audit_panel.get("accounts") or {}).items():
        tca = (payload or {}).get("tca") or {}
        summary = tca.get("summary")
        if not summary:
            values[account] = {"status": "fail",
                               "reason": tca.get("reason") or "no_tca"}
            failed.append(account)
            continue
        orders = int(summary.get("orders") or 0)
        trades = int(summary.get("trades") or 0)
        flags = summary.get("flags") or []
        high_flags = [f for f in flags if str(f).startswith(high)]
        if orders == 0 and trades == 0:
            values[account] = {"status": "warn", "reason": "no_orders"}
            warned.append(account)
        elif trades == 0:
            values[account] = {"status": "warn", "reason": "no_fills",
                               "orders": orders}
            warned.append(account)
        elif high_flags or (summary.get("fill_rate") is not None
                            and summary["fill_rate"] < 0.50):
            values[account] = {"status": "warn", "flags": high_flags[:5],
                               "fill_rate": summary.get("fill_rate")}
            warned.append(account)
        else:
            values[account] = {"status": "ok", "trades": trades,
                               "fill_rate": summary.get("fill_rate")}
    status = "fail" if failed else ("warn" if warned else "ok")
    return {"name": "execution_quality", "status": status,
            "value": {"accounts": values, "failed_accounts": failed,
                      "warned_accounts": warned},
            "detail": "TCA 审计（basket 的 0 bps 是机械的；低成交率只 warn）"}


def _check_portfolio_audit(audit_panel: dict | None, business_day: str,
                           logs: Path) -> dict:
    """审计产物必须存在且没有账户级 error；⛔ 没跑不是 ok。"""
    if not audit_panel:
        return {"name": "portfolio_audit_freshness", "status": "fail",
                "value": None, "detail": "audit panel missing"}
    if audit_panel.get("error"):
        return {"name": "portfolio_audit_freshness", "status": "fail",
                "value": {"error": audit_panel["error"]},
                "detail": "audit build failed"}
    accounts = audit_panel.get("accounts") or {}
    errors = {name: (p or {}).get("error") for name, p in accounts.items()
              if (p or {}).get("error")}
    audit_dir = Path(logs) / "audit" / business_day
    present = audit_dir.is_dir() and any(audit_dir.glob("*.json"))
    if not present:
        return {"name": "portfolio_audit_freshness", "status": "fail",
                "value": {"accounts": sorted(accounts), "errors": errors},
                "detail": f"missing audit dir {audit_dir}"}
    if errors:
        return {"name": "portfolio_audit_freshness", "status": "fail",
                "value": {"errors": errors}, "detail": "account audit error"}
    return {"name": "portfolio_audit_freshness", "status": "ok",
            "value": {"as_of": audit_panel.get("as_of"),
                      "accounts": sorted(accounts)},
            "detail": "per-account audit + attribution present"}


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _check_risk_gate_artifact(logs: Path,
                              business_day: str | None = None) -> dict:
    payload = _read_json(Path(logs) / "research" / "panel" / "risk_gate.json")
    if not payload:
        return {"name": "risk_gate_artifact", "status": "warn",
                "value": None, "detail": "risk_gate.json missing"}
    gate = payload.get("risk_gate") or {}
    mode = gate.get("mode")
    reasons = [r.get("code") for r in gate.get("reasons") or []
               if r.get("code") != "var_unknown"]
    value = {"mode": mode, "ok": gate.get("ok"), "reasons": reasons,
             "as_of": payload.get("as_of")}
    if mode == "enforce" and not gate.get("ok"):
        return {"name": "risk_gate_artifact", "status": "fail",
                "value": value, "detail": "enforce breach"}
    if reasons:
        return {"name": "risk_gate_artifact", "status": "warn",
                "value": value, "detail": "shadow breach recorded"}
    age = None
    try:
        if business_day and payload.get("as_of"):
            age = (date.fromisoformat(business_day)
                   - date.fromisoformat(str(payload["as_of"])[:10])).days
    except ValueError:
        age = None
    if age is not None and age > 1:
        value["age_days"] = age
        return {"name": "risk_gate_artifact", "status": "warn",
                "value": value, "detail": f"stale risk_gate artifact: {age}d"}
    return {"name": "risk_gate_artifact", "status": "ok",
            "value": value, "detail": "no projected breach"}


def _check_attribution_artifact(logs: Path) -> dict:
    payload = _read_json(Path(logs) / "research" / "panel"
                         / "paper_accounts.json")
    if not payload:
        return {"name": "attribution_artifact", "status": "warn",
                "value": None, "detail": "paper_accounts.json missing"}
    bad = {}
    for name, acct in (payload.get("accounts") or {}).items():
        attr = (acct or {}).get("attribution") or {}
        if attr.get("error"):
            bad[name] = "error"
        elif attr.get("ok") is False and attr.get("reason") not in (
                "no_snapshot", "no_trades", "no_positions"):
            bad[name] = attr.get("reason") or "not_ok"
    if bad:
        return {"name": "attribution_artifact", "status": "fail",
                "value": bad, "detail": "account attribution failed"}
    return {"name": "attribution_artifact", "status": "ok",
            "value": {"accounts": sorted((payload.get("accounts") or {}))},
            "detail": "attribution present or explicitly empty"}


def _check_strategy_allocation(logs: Path) -> dict:
    payload = _read_json(Path(logs) / "research" / "panel"
                         / "strategy_allocation.json")
    if not payload:
        return {"name": "strategy_allocation", "status": "warn",
                "value": None, "detail": "strategy_allocation.json missing"}
    status = payload.get("status")
    value = {"status": status, "weights": payload.get("weights") or {},
             "rejected": payload.get("rejected") or []}
    if status == "ok":
        return {"name": "strategy_allocation", "status": "ok",
                "value": value, "detail": "eligible strategies allocated (shadow)"}
    return {"name": "strategy_allocation", "status": "warn",
            "value": value, "detail": "no eligible strategy (valid state)"}


def _check_signals(business_day: str, market_db: str) -> dict:
    try:
        conn = _ro(market_db)
        try:
            n = conn.execute("SELECT COUNT(*) FROM strategy_signals"
                             " WHERE date=?", (business_day,)).fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error:
        return {"name": "signal_frequency", "status": "warn", "value": None,
                "detail": "信号表不可读"}
    return {"name": "signal_frequency",
            "status": "warn" if n == 0 else "ok", "value": int(n),
            "detail": "0 条信号需要人看（可能是安静日，也可能是链路静默）"}


def _check_errors(log_dirs: list[Path], now: datetime) -> dict:
    cutoff = now - timedelta(hours=24)
    total = 0
    for log_dir in log_dirs:
        if not log_dir.is_dir():
            continue
        for path in log_dir.glob("*.log"):
            try:
                if datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc) < cutoff:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            total += sum(1 for line in text.splitlines() if ERROR_RE.search(line))
    status = ("fail" if total >= ERROR_FAIL
              else "warn" if total >= ERROR_WARN else "ok")
    return {"name": "error_logs_24h", "status": status, "value": total,
            "detail": f"24h 内日志中的错误行数；warn>={ERROR_WARN} fail>={ERROR_FAIL}"}


def _latest_dated(directory: Path, business_day: str) -> str | None:
    if not directory.is_dir():
        return None
    best = None
    for path in directory.glob("*.json"):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if day <= date.fromisoformat(business_day):
            best = day if best is None or day > best else best
    return best.isoformat() if best else None


def _latest_cross_section_rows(market_db: str, business_day: str) -> int:
    """最近交易日 `stock_daily` 行数；读不到 ⇒ 0。"""
    try:
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    except sqlite3.Error:
        return 0
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=("
            " SELECT MAX(date) FROM stock_daily WHERE date<=?)",
            (business_day,)).fetchone()
        return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0
    finally:
        conn.close()


def _check_structure(report: dict, source_rows: int) -> dict:
    """第 8 项：市场结构报告存在且数据足够。

    源库不足一个完整横截面（如合成库 1 行）⇒ ``warn``（数据缺口），
    ⛔ 不把「没法算」写成「结构报告失败」；源库完整而报告失败/缺失 ⇒ ``fail``。
    """
    if not isinstance(report, dict) or not report.get("as_of"):
        status = "fail" if source_rows >= 1000 else "warn"
        return {"name": "market_structure", "status": status,
                "value": {"as_of": None,
                          "unknowns": (report or {}).get("unknowns"),
                          "source_rows": source_rows},
                "detail": "市场结构报告缺失（源库不足 ⇒ warn）"}
    if report.get("status") != "ok":
        return {"name": "market_structure", "status": "fail",
                "value": {"as_of": report.get("as_of"),
                          "unknowns": report.get("unknowns", [])},
                "detail": "宽度/情绪/行业题材雷达（只做监控，不改订单）"}
    top = (((report.get("themes") or {}).get("industry") or {})
           .get("top") or [])[:5]
    # 普跌日可以没有入选行业：那是有效状态（warn），不是数据缺失（fail）。
    return {"name": "market_structure", "status": "ok" if top else "warn",
            "value": {"as_of": report.get("as_of"), "top": top,
                      "note": report.get("note"),
                      "unknowns": report.get("unknowns", [])},
            "detail": "宽度/情绪/行业题材雷达（只做监控，不改订单）"}


def _check_concept_membership_freshness(business_day: str, market_db: str,
                                        source_rows: int) -> dict:
    """第 9 项：问财/东财 membership 至少一源新鲜；两源都坏才是 fail。

    源库本身不足一个完整横截面（合成库/半天）⇒ warn，⛔ 不把「没法判」
    写成「membership 坏了」。
    """
    try:
        from src.analysis.board_membership import source_status
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        try:
            status = source_status(conn, business_day)
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return {"name": "concept_membership_freshness", "status": "fail",
                "value": {"error": type(exc).__name__},
                "detail": "membership 状态读取失败"}
    ths = status["sources"]["iwencai_web"]
    em = status["sources"]["em_slist"]
    value = {"iwencai_web": ths, "em_slist": em}
    if source_rows < 1000:
        return {"name": "concept_membership_freshness", "status": "warn",
                "value": value, "detail": "源库不足一个完整横截面（无法判）"}
    if ths.get("fresh"):
        return {"name": "concept_membership_freshness", "status": "ok",
                "value": value, "detail": "问财网页快照新鲜"}
    if em.get("fresh"):
        return {"name": "concept_membership_freshness", "status": "warn",
                "value": {"degraded": "ths_web_stale", **value},
                "detail": "问财快照过龄，回退东财 slist"}
    return {"name": "concept_membership_freshness", "status": "fail",
            "value": value, "detail": "两源都不可用（陈旧/半天/缺表）"}


def _check_announcement_freshness(business_day: str, market_db: str,
                                  source_rows: int) -> dict:
    """第 10 项：公告新鲜度；陈旧期 fail 是数据缺口，不是「无事件」。"""
    if source_rows < 1000:
        return {"name": "announcement_freshness", "status": "warn",
                "value": {"max_ann_date": None},
                "detail": "源库不足一个完整横截面（无法判）"}
    try:
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        try:
            row = conn.execute(
                "SELECT MAX(ann_date) FROM apocdata_announcements").fetchone()
            max_ann = str(row[0]) if row and row[0] else None
            if not max_ann:
                return {"name": "announcement_freshness", "status": "fail",
                        "value": {"max_ann_date": None},
                        "detail": "公告表为空/缺失"}
            gap = int(conn.execute(
                "SELECT COUNT(DISTINCT date) FROM stock_daily"
                " WHERE date>? AND date<=?", (max_ann, business_day)
            ).fetchone()[0])
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        return {"name": "announcement_freshness", "status": "fail",
                "value": {"error": type(exc).__name__},
                "detail": "公告表读取失败"}
    value = {"max_ann_date": max_ann, "gap_trading_days": gap,
             "ok_le": 2, "warn_le": 5}
    if gap <= 2:
        return {"name": "announcement_freshness", "status": "ok",
                "value": value, "detail": "公告 lag <= 2 个交易日"}
    if gap <= 5:
        return {"name": "announcement_freshness", "status": "warn",
                "value": value, "detail": "公告 lag 3-5 个交易日 ⇒ 事件规则不告警"}
    return {"name": "announcement_freshness", "status": "fail",
            "value": value, "detail": "公告 lag > 5 个交易日（数据缺口）"}


def _check_artifacts(business_day: str, paths: dict) -> dict:
    missing = []
    if _latest_dated(paths["selection"], business_day) is None:
        missing.append("selection")
    if _latest_dated(paths["forecast"], business_day) is None:
        missing.append("forecast")
    basket = paths["basket"] / f"{business_day}.report.json"
    if not basket.is_file():
        missing.append("basket_report")
    status = "warn" if missing else "ok"
    return {"name": "missing_runs", "status": status,
            "value": {"missing": missing},
            "detail": "选股/预测/组合报告的当日产物（缺失为 warn，非 fail）"}


def build_digest(business_day: str, *, market_db: str = MARKET_DB,
                 org_dir: str | Path | None = None,
                 logs_root: str | Path | None = None,
                 digest_dir: str | Path | None = None,
                 panel_dir: str | Path | None = None,
                 notify: bool = False, notify_on_fail: bool = False,
                 now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    root = Path(__file__).resolve().parents[1]
    org = Path(org_dir) if org_dir else root / "logs" / "agent_org"
    logs = Path(logs_root) if logs_root else root / "logs"
    source_rows = _latest_cross_section_rows(market_db, business_day)
    try:
        from src.analysis import market_structure
        structure = market_structure.build_structure(
            business_day, market_db=market_db)
        market_structure.write_structure(structure, logs_root=logs)
    except Exception as exc:  # noqa: BLE001 - digest must still report
        structure = {"status": "alert", "as_of": None,
                     "unknowns": [f"structure_build_failed:"
                                  f"{type(exc).__name__}"]}
    try:
        from src.forecast.scorecard import build_scorecard
        scorecard = build_scorecard(
            logs / "forecast", market_db, as_of=business_day,
            out_dir=logs / "forecast" / "scorecard")
    except Exception as exc:  # noqa: BLE001
        scorecard = {"status": "fail",
                     "error": f"{type(exc).__name__}: {exc}"}
    paper_schema = _has_paper_schema(market_db)
    latest_trading = _latest_trading_day(market_db, business_day)
    audit_panel = None
    by_account: dict[str, list[dict]] = {}
    if paper_schema:
        try:
            from scripts.run_paper_audit import build_audit
            audit_panel = build_audit(market_db, business_day,
                                      snapshot=True, out_root=logs)
        except Exception as exc:  # noqa: BLE001 - digest must still report
            audit_panel = {"error": f"{type(exc).__name__}: {exc}"}
        by_account = _series_by_account(market_db)
    skipped = {"status": "warn", "value": None,
               "detail": "skipped:no_paper_schema"}
    checks = [
        _check_syncs(business_day, org),
        _check_freshness(business_day, market_db),
        (_check_exposure(by_account, latest_trading) if paper_schema else
         {"name": "exposure_p95", **skipped}),
        (_check_drawdown(by_account, latest_trading) if paper_schema else
         {"name": "drawdown_7d", **skipped}),
        _check_signals(business_day, market_db),
        _check_errors([org, logs / "research"], now),
        _check_artifacts(business_day, {
            "selection": logs / "selection",
            "forecast": logs / "forecast",
            "basket": logs / "basket"}),
        _check_structure(structure, source_rows),
        _check_concept_membership_freshness(business_day, market_db,
                                            source_rows),
        _check_announcement_freshness(business_day, market_db, source_rows),
        (_check_execution_quality(audit_panel, latest_trading)
         if paper_schema else {"name": "execution_quality", **skipped}),
        _check_forecast_scorecard(scorecard),
        (_check_portfolio_audit(audit_panel, business_day, logs)
         if paper_schema else {"name": "portfolio_audit_freshness", **skipped}),
        _check_risk_gate_artifact(logs, business_day),
        _check_attribution_artifact(logs),
        _check_strategy_allocation(logs),
    ]
    failed = [c["name"] for c in checks if c["status"] == "fail"]
    warned = [c["name"] for c in checks if c["status"] == "warn"]
    result = {"status": "alert" if failed else "ok",
              "date": business_day,
              "checks": checks,
              "failed": failed, "warned": warned,
              "generated_at": now.isoformat(timespec="seconds")}
    out_dir = Path(digest_dir) if digest_dir else logs / "digest"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{business_day}.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    lines = [f"# FinAgent 日报 {business_day}", "",
             f"status: **{result['status']}**", ""]
    for check in checks:
        lines.append(f"- [{check['status']}] {check['name']}: {check['value']} "
                     f"（{check['detail']}）")
    (out_dir / f"{business_day}.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    panel = Path(panel_dir) if panel_dir else logs / "research" / "panel"
    panel.mkdir(parents=True, exist_ok=True)
    (panel / "daily_digest.json").write_text(
        json.dumps({"date": business_day, "as_of": business_day,
                    "generated_at": result.get("generated_at"),
                    "status": result["status"],
                    "failed": failed, "warned": warned,
                    "checks": checks}, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    ops = {"as_of": business_day, "digest": result["status"],
           "failed": failed, "warned": warned,
           "checks": {c["name"]: {"status": c["status"],
                                  "detail": c.get("detail"),
                                  "value": c.get("value")} for c in checks}}
    for name in ("paper_accounts", "risk_gate", "strategy_allocation",
                 "forecast", "tradability", "sector_forecast"):
        payload = _read_json(panel / f"{name}.json")
        ops[name] = ({"present": payload is not None,
                      "status": (payload or {}).get("status")}
                     if isinstance(payload, dict) else {"present": False})
    risk_payload = _read_json(panel / "risk_gate.json") or {}
    risk_gate = risk_payload.get("risk_gate") or {}
    ops["risk_gate"].update({"mode": risk_gate.get("mode"),
                             "ok": risk_gate.get("ok"),
                             "as_of": risk_payload.get("as_of")})
    try:
        from src.research import strategy_library as _lib
        names = set()
        lib_path = Path(logs) / "research" / "library" / "strategies.jsonl"
        for line in lib_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                names.add(json.loads(line)["name"])
        lib_rows = []
        for name in sorted(names):
            entry = _lib.latest(name, root=Path(logs) / "research")
            st = _lib.status(name, int(entry["version"]),
                             root=Path(logs) / "research")
            lib_rows.append({"name": name, "version": int(entry["version"]),
                             "state": st.get("state"),
                             "reason": st.get("reason")})
        ops["library"] = lib_rows
    except Exception as exc:  # noqa: BLE001
        ops["library"] = {"error": f"{type(exc).__name__}: {exc}"}
    tuning = {}
    for p in sorted((Path(logs) / "research" / "digest").glob(
            "tuning_exhausted*.json")):
        payload = _read_json(p) or {}
        tuning[p.name] = {"validated": payload.get("validated"),
                          "verdicts": payload.get("verdicts"),
                          "reason": payload.get("reason")}
    ops["tuning_exhausted"] = tuning
    nightly = Path(logs) / "research" / "FinAgent_Research_Nightly.log"
    last = None
    try:
        for line in reversed(nightly.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                last = line
                break
    except OSError:
        pass
    ops["research_task"] = {
        "last_line": last,
        "digest_present": ((Path(logs) / "research" / "panel"
                            / "daily_digest.json").is_file()
                           or (Path(logs) / "research" / "panel"
                               / "digest.json").is_file())}
    paper_daily = _read_json(Path(logs) / "research" / "paper_daily"
                             / f"{business_day}.json")
    ops["strategy_paper"] = paper_daily or {"present": False}
    try:
        from src.research import public_catalog
        summary = public_catalog.build_all(
            panel=panel, library_root=Path(logs) / "research",
            ledger_db=Path(logs) / "research" / "ledger.db",
            market_db=market_db)
        ops["research_catalog"] = summary
    except Exception as exc:  # noqa: BLE001 - catalog is best-effort
        ops["research_catalog"] = {"error": type(exc).__name__}
    (panel / "ops.json").write_text(
        json.dumps(ops, ensure_ascii=False, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    try:
        from scripts import beta_snapshot
        out = beta_snapshot.build(panel=panel)
        beta_snapshot.write(out, panel=panel)
    except Exception:  # noqa: BLE001 - beta page is best-effort
        pass
    push = notify or os.environ.get("DIGEST_PUSH") == "1"
    if push and (not notify_on_fail or result["status"] == "alert"):
        from src.utils.notify import get_notifier
        text = "\n".join(f"{c['name']}: {c['status']} {c['value']}" for c in checks)
        get_notifier().send(f"FinAgent 日报 {business_day} [{result['status']}]",
                            text)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="daily closed-loop digest")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--market-db", default=MARKET_DB)
    parser.add_argument("--org-dir", default=None)
    parser.add_argument("--logs-root", default=None)
    parser.add_argument("--digest-dir", default=None)
    parser.add_argument("--panel-dir", default=None)
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--notify-on-fail", action="store_true",
                        help="仅 status=alert 时推送")
    args = parser.parse_args(argv)
    try:
        result = build_digest(args.date, market_db=args.market_db,
                              org_dir=args.org_dir, logs_root=args.logs_root,
                              digest_dir=args.digest_dir,
                              panel_dir=args.panel_dir, notify=args.notify,
                              notify_on_fail=args.notify_on_fail)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"date": result["date"], "status": result["status"],
                      "failed": result["failed"],
                      "warned": result["warned"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
