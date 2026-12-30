# -*- coding: utf-8 -*-
"""策略仿真盘：把一个**已保存的库版本**接到纸面/仅信号执行（Qube 仿真盘的最小诚实版）。

边界（照实）：
- **不改** `run_spec` 的回测循环；逐日目标只用公开的
  `strategy_engine.targets_for_signal`（同一天、同一面板、同一 `_targets`）。
- 每个 `(name, version)` **独立账户**：`strategy_paper_<slug>_v<version>`；
  换版本 = 新账户；同账户 `--rebind` 才重置。
- **仅看信号**默认：只写 `strategy_signals` + run log，⛔ 不下单；
  `--paper` 显式才走 `basket.execute_plan`，且只允许 `validated` 版本 +
  协议 hash 与 spec hash 一致。
- 纸面结果**不**写入 `research_experiments` / 策略库；那两处是研究证据，不是 P&L。
- 风险退出用 `position_maintenance` 维护的 `peak_price/holding_days`；
  ⛔ 不用日历天近似 time-stop。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time as _time
from datetime import date, datetime, time, timezone
from pathlib import Path

import pandas as pd

from src.agent import position_maintenance
from src.portfolio import basket
from src.research import panel, protocol, strategy_library as lib
from src.research.spec import canonical_hash, validate_spec
from src.research.strategy_engine import targets_for_signal

__all__ = ["account_for", "resolve_signal_date", "run", "slug"]

_BASE_COLUMNS = ("close", "open", "amount", "industry", "is_st")
_MAX_EXECUTION_TIME = time(10, 0)   # 开盘后 30 分钟内执行；更晚需显式接受偏差
_LOOKBACK_DAYS = 120


def slug(name: str) -> str:
    text = re.sub(r"[^0-9A-Za-z_]+", "_", str(name or "")).strip("_")
    return (text or "strategy")[:32]


def account_for(name: str, version: int) -> str:
    return f"strategy_paper_{slug(name)}_v{int(version)}"


def _state_root(root: str | Path | None = None) -> Path:
    env = os.environ.get("FINAGENT_STRATEGY_ROOT")
    return Path(root or env or (Path(__file__).resolve().parents[2]
                                / "logs" / "strategy"))


def _state_path(account: str, root: str | Path | None = None) -> Path:
    return _state_root(root) / account / "state.json"


def _runs_path(account: str, root: str | Path | None = None) -> Path:
    return _state_root(root) / account / "runs.jsonl"


def load_state(account: str, root: str | Path | None = None) -> dict:
    path = _state_path(account, root)
    if not path.exists():
        return {"schema_version": 1, "account": account, "run_count": 0}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(state: dict, account: str, root: str | Path | None = None) -> None:
    path = _state_path(account, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _runs(account: str, root: str | Path | None = None) -> list[dict]:
    path = _runs_path(account, root)
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _run_fill_count(record: dict) -> int:
    execution = record.get("execution") or {}
    submitted = execution.get("submitted")
    if isinstance(submitted, int):
        return submitted
    return sum(1 for r in execution.get("results") or []
               if str(r.get("status")) in ("submitted", "filled"))


def _append_run(record: dict, account: str, root: str | Path | None = None) -> None:
    path = _runs_path(account, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def _ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _trading_days(conn: sqlite3.Connection, end: str,
                  n: int = _LOOKBACK_DAYS) -> list[str]:
    rows = conn.execute(
        "SELECT date FROM stock_daily WHERE date<=? GROUP BY date"
        " ORDER BY date DESC LIMIT ?", (end, n)).fetchall()
    return sorted(str(r[0]) for r in rows)


def resolve_signal_date(conn: sqlite3.Connection, as_of: str | None = None) -> str:
    row = conn.execute("SELECT MAX(date) FROM stock_daily WHERE date<=?",
                       (as_of or "9999-12-31",)).fetchone()
    if not row or not row[0]:
        raise ValueError("stock_daily 没有可用交易日")
    return str(row[0])


def _required_columns(spec: dict) -> list[str]:
    from src.agent import factor_library as fl
    need = set(_BASE_COLUMNS)
    for term in spec["score"]["terms"]:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    return sorted(need)


def _positions_hash(positions: dict[str, dict]) -> str:
    payload = json.dumps({s: [int(p.get("qty") or 0),
                              int(p.get("available") or 0)]
                          for s, p in positions.items()},
                         ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _holding_rows(conn: sqlite3.Connection, pid: int) -> dict[str, dict]:
    rows = conn.execute(
        "SELECT symbol, COALESCE(total_qty,0), COALESCE(available_qty,0),"
        " COALESCE(avg_cost,0), COALESCE(current_price,0),"
        " COALESCE(peak_price,0), COALESCE(holding_days,0)"
        " FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pid,)
    ).fetchall()
    return {str(r[0]): {"qty": int(r[1]), "available": int(r[2]),
                        "avg_cost": float(r[3]), "price": float(r[4]),
                        "peak_price": float(r[5]),
                        "holding_days": int(r[6])} for r in rows}


def _risk_exits(holdings: dict[str, dict], frame, risk: dict) -> set[str]:
    """Stop/trailing/time-stop on the signal-date cross-section (no calendar)."""
    exits = set()
    for symbol, pos in holdings.items():
        if symbol not in frame.index:
            continue
        close = float(frame.loc[symbol].get("close") or 0)
        if close <= 0:
            continue
        avg = float(pos.get("avg_cost") or 0)
        peak = float(pos.get("peak_price") or 0) or max(avg, close)
        stop = risk.get("stop_loss_pct")
        if stop is not None and avg > 0 and close / avg - 1.0 <= -float(stop):
            exits.add(symbol)
        trail = risk.get("trailing_pct")
        if trail is not None and peak > 0 and close / peak - 1.0 <= -float(trail):
            exits.add(symbol)
        time_stop = risk.get("time_stop_days")
        if time_stop is not None and int(pos.get("holding_days") or 0) >= int(time_stop):
            exits.add(symbol)
    return exits


def _rebalance_due(conn: sqlite3.Connection, state: dict, signal_date: str,
                   rebalance_days: int) -> tuple[bool, str | None]:
    anchor = state.get("anchor_signal_date")
    if not anchor:
        return True, signal_date
    days = _trading_days(conn, signal_date, n=3000)
    if anchor not in days or signal_date not in days:
        return True, signal_date   # 锚点不在日历里 ⇒ 重新锚定（可见地）
    diff = days.index(signal_date) - days.index(anchor)
    return (diff % max(1, int(rebalance_days)) == 0), anchor


def _write_signals(market_db: str, trade_date: str, strategy_name: str,
                   spec_hash: str, weights: dict[str, float],
                   holdings: dict[str, dict]) -> str:
    """Best-effort ``strategy_signals``; missing table ⇒ visible reason."""
    try:
        conn = sqlite3.connect(market_db)
    except sqlite3.Error as exc:
        return f"unavailable:{type(exc).__name__}"
    try:
        try:
            conn.execute("SELECT 1 FROM strategy_signals LIMIT 1")
        except sqlite3.Error:
            return "no_strategy_signals_table"
        rows = []
        for symbol in sorted(set(weights) | set(holdings)):
            held = symbol in holdings
            target = symbol in weights
            side = "BUY" if target and not held else (
                "SELL" if held and not target else "HOLD")
            conf = 1.0 if side != "HOLD" else 0.5
            rows.append((trade_date, symbol, strategy_name, side, weight_of(weights, symbol),
                         conf, f"spec={spec_hash[:12]}"))
        for r in rows:
            prior = conn.execute(
                "SELECT id FROM strategy_signals WHERE date=? AND symbol=?"
                " AND strategy_name=?", (r[0], r[1], r[2])).fetchone()
            if prior:
                conn.execute("UPDATE strategy_signals SET signal_type=?,"
                             " strength=?, confidence=?, reason=? WHERE id=?",
                             (r[3], r[4], r[5], r[6], prior[0]))
            else:
                conn.execute(
                    "INSERT INTO strategy_signals(date,symbol,strategy_name,"
                    "signal_type,strength,confidence,reason,is_executed,created_at)"
                    " VALUES(?,?,?,?,?,?,?,0,?)",
                    (*r, datetime.now(timezone.utc).isoformat(timespec="seconds")))
        conn.commit()
        return "ok"
    finally:
        conn.close()


def weight_of(weights: dict[str, float], symbol: str) -> float:
    return float(weights.get(symbol, 0.0))


def run(name: str, version: int, *, signal_date: str | None = None,
        as_of: str | None = None, paper: bool = False,
        initial_capital: float = 200_000.0,
        market_db: str = r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
        control_db: str = "", minute_db: str | None = None,
        root: str | Path | None = None, state_root: str | Path | None = None,
        accepted_fill_deviation: bool = False, now: datetime | None = None,
        dry_run: bool = False, retry_unfilled: bool = False,
        execution_date: str | None = None,
        submit_fn=None, pretrade_fn=None, price_fn=None) -> dict:
    """Run one signal date for a library version; signal-only by default."""
    now = now or datetime.now()
    entry = lib.get(name, int(version), root=root)
    spec = lib.load_spec(name, int(version), root=root)
    spec_hash = canonical_hash(spec)
    account = account_for(name, int(version))
    state = load_state(account, state_root)
    conn0 = _ro(market_db)
    try:
        sig = signal_date or resolve_signal_date(conn0, as_of)
        exec_date = execution_date or sig
        days_all = _trading_days(conn0, sig)
        if not days_all:
            return {"ok": False, "reason": "no_trading_days", "account": account}
    finally:
        conn0.close()
    run_id = hashlib.sha256(
        f"{name}|{int(version)}|{spec_hash}|{sig}|{exec_date}|{paper}"
        .encode()).hexdigest()[:16]
    prior = next((r for r in reversed(_runs(account, state_root))
                  if r.get("run_id") == run_id), None)
    retry_of = None
    if prior is not None:
        # A paper run that submitted nothing (e.g. every leg had no live
        # price) may be retried once on the next live session. A run that
        # already submitted anything, or one that is itself a retry, stays
        # a duplicate so a retry loop cannot place orders twice.
        if (retry_unfilled and str(prior.get("mode")) == "paper"
                and _run_fill_count(prior) == 0
                and not prior.get("retry_of")):
            retry_of = prior.get("run_id")
        else:
            return {"ok": True, "duplicate": True, "run_id": run_id,
                    "account": account}

    ledger_path = Path(root or protocol.research_dir()) / "ledger.db"
    status = lib.status(name, int(version), root=root, db_path=ledger_path)
    if status["state"] == "orphan":
        return {"ok": False, "reason": "orphan_spec", "account": account}
    if paper:
        if status["state"] != "validated":
            return {"ok": False, "reason": f"paper_requires_validated:"
                                           f"{status['state']}", "account": account}
        try:
            proto = protocol.load(entry["protocol_id"], dir=root)
            impl = (proto.get("implemented_by") or {}).get("hash")
            if impl != entry["spec_hash"]:
                return {"ok": False, "reason": "protocol_hash_mismatch",
                        "account": account}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "reason": f"protocol_unreadable:"
                                           f"{type(exc).__name__}", "account": account}
        if spec["execution"].get("fill") != "next_open" and not accepted_fill_deviation:
            return {"ok": False, "reason": "fill_deviation", "account": account}
        if now.time() > _MAX_EXECUTION_TIME and not accepted_fill_deviation:
            return {"ok": False, "reason": "late_execution", "account": account}

    days = days_all
    start = days[0]
    df = panel.load_panel(date.fromisoformat(start), date.fromisoformat(sig),
                          columns=_required_columns(spec),
                          universe=spec["universe"], db_path=market_db)
    target = targets_for_signal(df, spec, sig)
    weights = {s: float(w) for s, w in target["weights"].items() if w > 0}
    dates, frames, _work = _prepare_safe(df)
    frame = frames[pd.Timestamp(sig)]

    pid = basket._find_portfolio_id(market_db, account)
    if pid is None:
        if not paper:
            holdings: dict[str, dict] = {}
            cash = 0.0
            pid = None
        else:
            pid = basket.ensure_accounts(market_db, control_db,
                                         initial_capital,
                                         account=account)
    if pid is not None:
        conn = sqlite3.connect(market_db)
        conn.row_factory = sqlite3.Row
        try:
            cash = float(conn.execute(
                "SELECT cash FROM sim_portfolios WHERE id=?", (pid,)
            ).fetchone()[0] or 0.0)
            holdings = _holding_rows(conn, pid)
        finally:
            conn.close()
    else:
        holdings = {}
        cash = 0.0

    # 风险退出：纸面先维护 peak_price/holding_days/available_qty
    if paper and control_db:
        conn = sqlite3.connect(market_db)
        try:
            maint = position_maintenance.maintain(
                conn, days[-2] if len(days) > 1 else days[-1], account=account)
        finally:
            conn.close()
        if isinstance(maint, dict) and maint.get("error"):
            return {"ok": False, "reason": f"stale_risk_state:"
                                           f"{maint['error']}", "account": account}
        conn = sqlite3.connect(market_db)
        try:
            holdings = _holding_rows(conn, pid)
        finally:
            conn.close()
    exits = _risk_exits(holdings, frame, spec["risk"])

    conn_rb = _ro(market_db)
    try:
        due, anchor = _rebalance_due(
            conn_rb, state, sig, int(spec["portfolio"]["rebalance_days"]))
    finally:
        conn_rb.close()
    if due:
        for symbol in exits:
            weights.pop(symbol, None)
        plan_weights = weights
    else:
        plan_weights = {}

    prices = basket._latest_prices(market_db, sig)
    equity = cash + sum((p.get("qty") or 0) * prices.get(s, 0.0)
                        for s, p in holdings.items())
    base_positions = {s: {"qty": p["qty"], "available": p["available"]}
                      for s, p in holdings.items()}
    plan_config = {"cash_floor": float(spec["risk"]["cash_floor"]),
                   "max_weight": float(spec["portfolio"]["max_weight"]),
                   "industry_cap": float(spec["portfolio"]["industry_cap"])}
    risk_cfg = basket._risk_config()
    risk_mode = ("enforce" if account in set(risk_cfg.get("enforce_accounts") or [])
                 else "shadow")
    if due and plan_weights:
        gate_returns = basket._returns(
            market_db, sig, sorted(plan_weights),
            window=int(spec["portfolio"].get("cov_window", 60)))
        built = basket.build_plan(
            [], equity=equity, cash=cash, positions=base_positions,
            prices=prices, industries=basket._industries(market_db),
            config=plan_config, target_weights=plan_weights,
            returns=gate_returns, risk_mode=risk_mode,
            risk_limits=risk_cfg.get("limits"))
    else:
        built = {"ok": True, "reason": None, "legs": [], "equity": equity,
                 "cash": cash, "weights": plan_weights,
                 "weights_reason": ("explicit_targets" if due
                                    else "hold_positions"), "targets": {}}
    if exits:
        built["legs"] = ([leg for leg in built.get("legs", [])
                         if leg["symbol"] not in exits]
                        + [{"symbol": s, "side": "SELL",
                            "qty": holdings[s]["available"],
                            "price": prices.get(s), "reason": "risk_exit"}
                           for s in exits
                           if s in holdings and holdings[s]["available"] > 0])
    if not built.get("ok", True):
        return {"ok": False, "reason": built.get("reason"),
                "account": account}

    if paper and state.get("last_cash") is not None:
        if abs(float(state["last_cash"]) - float(cash)) > 0.01:
            return {"ok": False, "reason": "state_drift:cash",
                    "account": account}
        if (state.get("last_positions_hash")
                and state["last_positions_hash"] != _positions_hash(holdings)):
            return {"ok": False, "reason": "state_drift:positions",
                    "account": account}

    if dry_run:
        return {"ok": True, "dry_run": True, "account": account,
                "signal_date": sig, "targets": weights,
                "legs": built.get("legs", []), "due_rebalance": due,
                "exits": sorted(exits), "regime": target["regime"],
                "risk_gate": built.get("risk_gate")}

    execution = {"submitted": 0, "results": []}
    if paper and built.get("legs"):
        execution = basket.execute_plan(
            built, market_db=market_db, control_db=control_db,
            trade_date=exec_date,
            submit_fn=submit_fn, pretrade_fn=pretrade_fn,
            price_fn=price_fn,
            minute_db=minute_db, account=account,
            decision_prefix=f"strategy_{slug(name)}_v{int(version)}")
    signals = _write_signals(
        market_db, sig, f"{name}@v{int(version)}", spec_hash, weights,
        holdings)
    conn = sqlite3.connect(market_db)
    conn.row_factory = sqlite3.Row
    try:
        actual = _holding_rows(conn, pid) if pid is not None else {}
        cash_after = float(conn.execute(
            "SELECT cash FROM sim_portfolios WHERE id=?", (pid,)
        ).fetchone()[0] or 0.0) if pid is not None else cash
    finally:
        conn.close()
    actual_weights = {s: (p["qty"] * prices.get(s, 0.0) /
                          max(1.0, cash_after + sum(
                              q["qty"] * prices.get(k, 0.0)
                              for k, q in actual.items())))
                      for s, p in actual.items()}
    reconciliation = [
        {"symbol": s,
         "target_weight": round(weights.get(s, 0.0), 6),
         "actual_weight": round(actual_weights.get(s, 0.0), 6),
         "drift": round(weights.get(s, 0.0) -
                        actual_weights.get(s, 0.0), 6)}
        for s in sorted(set(weights) | set(actual_weights))]

    state.update({
        "run_count": int(state.get("run_count", 0)) + 1,
        "anchor_signal_date": state.get("anchor_signal_date") or sig,
        "last_rebalance_signal_date": sig if due else
        state.get("last_rebalance_signal_date"),
        "last_execution_date": sig,
    })
    if paper:
        state.update({"last_cash": round(cash_after, 6),
                      "last_positions_hash": _positions_hash(actual)})
    save_state(state, account, state_root)
    record = {
        "run_id": run_id, "account": account, "name": name,
        "version": int(version), "spec_hash": spec_hash,
        "signal_date": sig, "execution_date": exec_date,
        "mode": "paper" if paper else "signal",
        "retry_of": retry_of,
        "due_rebalance": due, "anchor": anchor, "regime": target["regime"],
        "targets": weights, "exits": sorted(exits),
        "plan_weights": plan_weights, "legs": built.get("legs", []),
        "risk_gate": built.get("risk_gate"),
        "execution": execution, "reconciliation": reconciliation,
        "signals": signals, "equity": round(equity, 6),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _append_run(record, account, state_root)
    return {"ok": bool(built.get("ok", True)), "duplicate": False,
            "run_id": run_id, "account": account, "record": record}


def _prepare_safe(df):
    from src.research.strategy_engine import _prepare
    return _prepare(df)
