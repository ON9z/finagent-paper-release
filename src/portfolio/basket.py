# -*- coding: utf-8 -*-
"""Paper basket construction and one-shot rebalancing.

Rules follow the A-share constraints the plan cites:
* integer lots, sell before buy, no same-symbol buy+sell in one run;
* a cash floor, a single-name cap and an industry cap;
* T+1: only ``available_qty`` can be sold; no chasing after the run.

The basket lives in its own paper account (``basket_paper``). It never touches
``agent_paper``, so the org's shadow/go-live counters are unaffected.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

from src.agent import risk_state as risk_mod
from src.agent.decision_ledger import append_event
from src.agent.llm_proposal import load_selection_for
from src.research.strategy_engine import _apply_caps
from src.portfolio.risk_gate import evaluate_targets

LOT = 100
ACCOUNT = "basket_paper"
DEFAULT_CONFIG = {
    "top_n": 10,
    "max_weight": 0.10,
    "industry_cap": 0.30,
    "cash_floor": 0.05,
    "weighting": "equal",       # equal | score | vol_inv | risk_parity
    "cov_window": 60,
    "commission": 0.00025,
    "min_commission": 5.0,
    "stamp_sell": 0.0005,
    "transfer": 0.00001,
}


def _fee(side: str, value: float, cfg: dict) -> float:
    fee = max(float(cfg["min_commission"]),
              abs(value) * float(cfg["commission"]))
    fee += abs(value) * float(cfg["transfer"])
    if side == "SELL":
        fee += abs(value) * float(cfg["stamp_sell"])
    return fee


def _weights(rows: list[dict], cfg: dict,
             returns=None) -> tuple[dict[str, float], str]:
    """``(weights, reason)``；``reason`` 是回退说明（成功时为空）。"""
    from src.research.weights import vol_inv_weights
    from src.portfolio.weights import risk_parity_weights

    picked = rows[: int(cfg["top_n"])]
    if not picked:
        return {}, "no_rows"
    symbols = [str(r["symbol"]) for r in picked]
    equal = {s: 1.0 / len(symbols) for s in symbols}
    scheme = cfg.get("weighting", "equal")
    if scheme == "score":
        if all(isinstance(r.get("score"), (int, float)) for r in picked):
            raw = {str(r["symbol"]): max(0.0, float(r["score"]))
                   for r in picked}
            total = sum(raw.values())
            if total > 0:
                return {s: v / total for s, v in raw.items()}, ""
        return equal, "score_missing"
    if scheme == "vol_inv":
        if returns is None or getattr(returns, "empty", True):
            return equal, "no_returns"
        vols = returns[symbols].rolling(20, min_periods=5).std(ddof=1).iloc[-1]
        if vols.isna().all():
            return equal, "vol_all_missing"
        return vol_inv_weights(symbols, vols.to_dict()), ""
    if scheme == "risk_parity":
        if returns is None or getattr(returns, "empty", True):
            return equal, "no_returns"
        weights, reason = risk_parity_weights(
            symbols, returns, window=int(cfg.get("cov_window", 60)))
        if weights is None:
            return equal, reason
        return weights, ""
    if scheme != "equal":
        return equal, f"unknown_weighting:{scheme}"
    return equal, ""


def build_plan(rows: list[dict], *, equity: float, cash: float,
               positions: dict[str, dict], prices: dict[str, float],
               industries: dict[str, str],
               config: dict | None = None, returns=None,
               target_weights: dict[str, float] | None = None,
               risk_mode: str | None = None,
               risk_limits: dict | None = None) -> dict:
    """Pure target/leg calculation; no I/O.

    ``positions``: ``{symbol: {"qty": int, "available": int}}``.
    ``prices``: latest close per symbol (the execution price is re-checked by
    pretrade at submit time).
    ``target_weights``: final weights from a strategy spec. When given, they
    are used **as-is** (the engine already applied max_weight/industry_cap and
    the cash floor) and are neither re-normalized nor re-capped here.
    """
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(config or {})
    if target_weights is not None:
        weights = {str(symbol): float(weight)
                   for symbol, weight in target_weights.items()
                   if str(symbol) in prices and prices[str(symbol)] > 0
                   and float(weight) > 0}
        if not weights:
            return {"ok": False, "reason": "no_usable_rows", "legs": [],
                    "equity": equity, "cash": cash}
        weights_reason = "explicit_targets"
        investable = max(0.0, float(equity))
    else:
        usable = [row for row in rows
                  if str(row.get("symbol")) in prices and prices[str(row["symbol"])] > 0]
        weights, weights_reason = _weights(usable, cfg, returns)
        if not weights:
            return {"ok": False, "reason": "no_usable_rows", "legs": [],
                    "equity": equity, "cash": cash}
        weights = _apply_caps(weights, industries, float(cfg["max_weight"]),
                              float(cfg["industry_cap"]))
        investable = max(0.0, equity * (1.0 - float(cfg["cash_floor"])))

    gate = None
    if risk_mode:
        gate = evaluate_targets(
            positions, weights, prices, industries, nav=equity, cash=cash,
            returns=returns, limits=risk_limits, mode=risk_mode)
        if risk_mode == "enforce" and not gate["ok"]:
            return {"ok": False, "reason": "risk_gate", "legs": [],
                    "equity": equity, "cash": cash, "weights": weights,
                    "risk_gate": gate}

    targets: dict[str, int] = {}
    for symbol, weight in weights.items():
        price = float(prices[symbol])
        targets[symbol] = int((investable * weight) / price / LOT) * LOT

    legs: list[dict] = []
    # 1) Sells: held names outside the target, then target reductions.
    for symbol, pos in positions.items():
        qty = int(pos.get("qty") or 0)
        available = int(pos.get("available") or 0)
        target = targets.get(symbol, 0)
        if qty <= 0:
            continue
        if symbol not in targets:
            if available > 0:
                legs.append({"symbol": symbol, "side": "SELL",
                             "qty": available, "price": prices.get(symbol),
                             "reason": "exit_not_in_target"})
            continue
        delta = qty - target
        if delta > 0 and available > 0:
            legs.append({"symbol": symbol, "side": "SELL",
                         "qty": min(delta, available),
                         "price": prices.get(symbol), "reason": "rebalance_down"})
    sell_proceeds = sum(
        (leg["price"] or 0.0) * leg["qty"] - _fee("SELL", (leg["price"] or 0.0) * leg["qty"], cfg)
        for leg in legs)
    # 2) Buys, in weight order, bounded by cash + proceeds - cash floor - fees.
    budget = cash + sell_proceeds - float(cfg["cash_floor"]) * equity
    for symbol, weight in sorted(weights.items(), key=lambda kv: -kv[1]):
        target = targets[symbol]
        held = int((positions.get(symbol) or {}).get("qty") or 0)
        delta = target - held
        if delta <= 0:
            continue
        price = float(prices[symbol])
        while delta > 0:
            cost = price * delta
            fee = _fee("BUY", cost, cfg)
            if cost + fee <= budget:
                break
            delta -= LOT
        if delta <= 0:
            continue
        cost = price * delta
        budget -= cost + _fee("BUY", cost, cfg)
        legs.append({"symbol": symbol, "side": "BUY", "qty": delta,
                     "price": price, "reason": "rebalance_up"})
    # 3) Same symbol may not be bought and sold in the same run.
    sides: dict[str, set] = {}
    for leg in legs:
        sides.setdefault(leg["symbol"], set()).add(leg["side"])
    if any(len(v) > 1 for v in sides.values()):
        return {"ok": False, "reason": "same_symbol_two_sides", "legs": [],
                "equity": equity, "cash": cash}
    legs.sort(key=lambda leg: 0 if leg["side"] == "SELL" else 1)
    return {"ok": True, "reason": None, "legs": legs, "equity": equity,
            "cash": cash, "weights": weights, "weights_reason": weights_reason,
            "targets": targets, "investable": investable, "risk_gate": gate}


def _ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def ensure_accounts(market_db: str, control_db: str,
                    initial_capital: float = 200_000.0,
                    account: str = ACCOUNT) -> int:
    """Provision a paper account idempotently (basket or strategy version)."""
    conn = sqlite3.connect(market_db)
    try:
        row = conn.execute("SELECT id FROM sim_portfolios WHERE name=?",
                           (account,)).fetchone()
        if row:
            return int(row[0])
        # ``sim_portfolios`` has NOT NULL fee columns without SQL defaults;
        # these are the same values ``PaperPortfolio`` uses when it creates an
        # account. ``is_active=1`` marks it as the active paper portfolio.
        cur = conn.execute(
            "INSERT INTO sim_portfolios(name, cash, initial_capital,"
            " commission_rate, min_commission, stamp_tax_rate, is_active)"
            " VALUES(?,?,?,?,?,?,?)",
            (account, float(initial_capital), float(initial_capital),
             0.00025, 5.0, 0.0005, 1))
        conn.commit()
        pid = int(cur.lastrowid)
    finally:
        conn.close()
    ctl = sqlite3.connect(control_db)
    try:
        try:
            ctl.execute(
                "INSERT INTO agent_accounts(name, mode, enabled, initial_capital, notes)"
                " SELECT ?, 'paper_agent', 1, ?, ?"
                " WHERE NOT EXISTS (SELECT 1 FROM agent_accounts WHERE name=?)",
                (account, float(initial_capital), f"paper account {account}",
                 account))
            ctl.commit()
        except sqlite3.OperationalError:
            pass  # registry schema not initialised; the market row is enough
    finally:
        ctl.close()
    return pid


def _positions(market_db: str, pid: int) -> dict[str, dict]:
    conn = _ro(market_db)
    try:
        rows = conn.execute(
            "SELECT symbol, COALESCE(total_qty,0), COALESCE(available_qty,0)"
            " FROM sim_positions WHERE portfolio_id=?", (pid,)).fetchall()
    finally:
        conn.close()
    return {str(code): {"qty": int(qty), "available": int(avail)}
            for code, qty, avail in rows}


def _latest_prices(market_db: str, as_of: str) -> dict[str, float]:
    conn = _ro(market_db)
    try:
        day = conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE date<=?", (as_of,)).fetchone()
        if not day or not day[0]:
            return {}
        rows = conn.execute(
            "SELECT code, close FROM stock_daily WHERE date=? AND close>0",
            (day[0],)).fetchall()
    finally:
        conn.close()
    return {str(code): float(close) for code, close in rows}


def _returns(market_db: str, as_of: str, symbols: list[str], *,
             window: int = 60):
    """前复权收盘价的日收益（date × symbol）；读不到 ⇒ ``None``。"""
    if not symbols:
        return None
    conn = _ro(market_db)
    try:
        marks = ",".join("?" for _ in symbols)
        rows = conn.execute(
            f"SELECT date, code, close FROM stock_daily_qfq"
            f" WHERE code IN ({marks}) AND date<=? AND close>0 ORDER BY date",
            (*symbols, as_of)).fetchall()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    if not rows:
        return None
    import pandas as pd
    frame = pd.DataFrame(rows, columns=["date", "code", "close"])
    pivot = frame.pivot_table(index="date", columns="code", values="close",
                              aggfunc="last").sort_index()
    return pivot.pct_change(fill_method=None).tail(int(window))


def _risk_config() -> dict:
    path = Path(__file__).resolve().parents[2] / "config" / "portfolio_risk.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"mode": "shadow", "enforce_accounts": [], "limits": {}}


def _kill_switch_probe(control_db: str, market_db: str,
                       account: str) -> list[str]:
    """Shadow-only: what would ``kill_switch`` halt on? Never blocks here."""
    try:
        from src.agent.kill_switch import check_kill_switch
        ctl = sqlite3.connect(f"file:{control_db}?mode=ro", uri=True)
        ctl.row_factory = sqlite3.Row
        mkt = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        mkt.row_factory = sqlite3.Row
        try:
            return check_kill_switch(ctl, account=account, market_conn=mkt)
        finally:
            mkt.close()
            ctl.close()
    except Exception as exc:  # noqa: BLE001 - probe is advisory
        return [f"probe_error:{type(exc).__name__}"]


def _industries(market_db: str) -> dict[str, str]:
    conn = _ro(market_db)
    try:
        rows = conn.execute("SELECT code, industry_sw_l1 FROM stocks").fetchall()
    finally:
        conn.close()
    return {str(code): str(industry or "unknown") for code, industry in rows}


def _find_portfolio_id(market_db: str, account: str) -> int | None:
    conn = _ro(market_db)
    try:
        row = conn.execute("SELECT id FROM sim_portfolios WHERE name=?",
                           (account,)).fetchone()
    finally:
        conn.close()
    return int(row[0]) if row else None


def plan(as_of: str, *, market_db: str, control_db: str,
         account: str = ACCOUNT, config: dict | None = None,
         selection_root: str | None = None, provision: bool = True) -> dict:
    rows, reason = load_selection_for(as_of, root=selection_root)
    if not rows:
        return {"ok": False, "reason": reason or "selection_missing",
                "legs": [], "as_of": as_of, "account": account}
    pid = _find_portfolio_id(market_db, account)
    if pid is None:
        if not provision:
            return {"ok": False, "reason": "account_missing",
                    "legs": [], "as_of": as_of, "account": account}
        pid = ensure_accounts(market_db, control_db, account=account)
    conn = _ro(market_db)
    try:
        row = conn.execute("SELECT cash FROM sim_portfolios WHERE id=?",
                           (pid,)).fetchone()
        cash = float(row[0]) if row and row[0] is not None else 0.0
    finally:
        conn.close()
    positions = _positions(market_db, pid)
    prices = _latest_prices(market_db, as_of)
    equity = cash + sum(
        (positions.get(sym) or {}).get("qty", 0) * prices.get(sym, 0.0)
        for sym in positions)
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(config or {})
    risk_cfg = _risk_config()
    risk_mode = ("enforce" if account in set(risk_cfg.get("enforce_accounts") or [])
                 else "shadow")
    returns = None
    if (cfg["weighting"] in ("vol_inv", "risk_parity")
            or risk_mode):
        symbols = [str(r.get("symbol")) for r in rows[: int(cfg["top_n"])]]
        returns = _returns(market_db, as_of, symbols,
                           window=int(cfg.get("cov_window", 60)))
    built = build_plan(rows, equity=equity, cash=cash, positions=positions,
                       prices=prices, industries=_industries(market_db),
                       config=cfg, returns=returns,
                       risk_mode=risk_mode,
                       risk_limits=risk_cfg.get("limits"))
    built["kill_switch_would_halt"] = _kill_switch_probe(
        control_db, market_db, account)
    built.update({"as_of": as_of, "account": account, "portfolio_id": pid,
                  "selection_source_reason": reason})
    return built


def record_artifact(control_db: str, kind: str, payload: dict,
                    *, as_of: str | None = None) -> str | None:
    """Persist a BasketPlan/BasketReport artifact (immutable per run hash)."""
    import hashlib
    from datetime import datetime, timezone
    from src.agent.artifacts import append_artifact, init_schema as art_schema
    from src.agent.turn_contract import ArtifactOut

    run_hash = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()[:12]
    # A run token keeps repeated plans from colliding with an immutable
    # artifact that has the same content hash but slightly different fields.
    import time
    run_token = hashlib.sha256(
        f"{run_hash}:{time.time_ns()}".encode()).hexdigest()[:8]
    conn = sqlite3.connect(control_db)
    try:
        art_schema(conn)
        art = ArtifactOut(
            type=kind, payload=payload,
            as_of=as_of or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            source_event_ids=[], evidence_refs=[])
        return append_artifact(conn, f"basket:{run_hash}:{run_token}",
                               "portfolio_basket", art)
    finally:
        conn.close()


def execute_plan(built: dict, *, market_db: str, control_db: str,
                 trade_date: str, submit_fn=None, pretrade_fn=None,
                 today: str | None = None, price_fn=None,
                 minute_db: str | None = None, account: str = ACCOUNT,
                 decision_prefix: str = "basket",
                 required_sources: dict | None = None) -> dict:
    """Submit each leg through the same gateway; no leg may be chased."""
    if not built.get("ok"):
        return {"ok": False, "reason": built.get("reason"), "results": []}
    from src.agent import pretrade as pretrade_mod
    from src.agent.gateway_adapter import submit_signal
    from src.simulation.portfolio import PaperPortfolio

    submit_fn = submit_fn or submit_signal
    pretrade_fn = pretrade_fn or pretrade_mod.check
    today = today or trade_date
    ctl = sqlite3.connect(control_db)
    ctl.row_factory = sqlite3.Row
    # Writable: the gateway backfills sim_orders.decision_id and the paper
    # broker persists fills in this DB.
    market = sqlite3.connect(market_db)
    market.row_factory = sqlite3.Row
    bars = (sqlite3.connect(f"file:{minute_db}?mode=ro", uri=True)
            if minute_db else None)
    if price_fn is None and bars is not None:
        price_fn = lambda symbol: pretrade_mod.live_price(
            bars, symbol, trade_date)
    results = []
    try:
        state = risk_mod.get_state(ctl, account)
        if str(getattr(state, "value", state)) != "NORMAL":
            return {"ok": False, "reason": f"risk_state:{state}", "results": []}
        # The gateway refuses orders whose snapshot is missing or stale. The
        # basket is not an org sync, so it registers its own source snapshot for
        # this run (data time = now; it is a paper rebalance, not a quote feed).
        snapshot_id = None
        try:
            from src.agent.decision_ledger import utc_now
            from src.agent.pit_snapshot import register_data_snapshot
            snapshot_id = register_data_snapshot(
                ctl, source=account, data_time=utc_now(),
                payload_ref=f"{decision_prefix}:{trade_date}")
        except Exception:  # noqa: BLE001 - the gateway will reject if required
            snapshot_id = None

        def loader(account: str):
            return PaperPortfolio(use_sqlite3=True, db_path=market_db,
                                  name=account)

        for leg in built["legs"]:
            decision_id = f"{trade_date}:{decision_prefix}:{leg['symbol']}"
            prior = ctl.execute(
                "SELECT 1 FROM agent_events WHERE event_type='OrderSubmitted'"
                " AND decision_id=? LIMIT 1", (decision_id,)).fetchone()
            if prior:
                results.append({"symbol": leg["symbol"], "side": leg["side"],
                                "status": "skipped_idempotent"})
                continue
            # Execution price: the live quote when the caller supplies one
            # (the scheduled basket runs at 09:35), otherwise the plan's close.
            # A missing live quote is a skip, never a fill at a stale close.
            price = None
            if price_fn is not None:
                try:
                    price = price_fn(leg["symbol"])
                except Exception:  # noqa: BLE001
                    price = None
                if not price or float(price) <= 0:
                    results.append({"symbol": leg["symbol"], "side": leg["side"],
                                    "status": "skipped_no_live_price"})
                    continue
            price = price or leg.get("price")
            if not price or price <= 0:
                results.append({"symbol": leg["symbol"], "side": leg["side"],
                                "status": "skipped_no_price"})
                continue
            # The gateway requires a ledger decision for every order; write it
            # under the same business key the order cites (idempotent).
            try:
                from src.agent import proposal_builder
                proposal_builder.propose(
                    ctl, account=account, stage=decision_prefix,
                    symbol=leg["symbol"], intent=leg["side"],
                    hypothesis=f"{decision_prefix} rebalance", confidence=0.6,
                    confidence_source="rule",
                    snapshot_id=snapshot_id or f"{trade_date}:{decision_prefix}",
                    actor=f"portfolio_{decision_prefix}", decision_key=decision_id,
                    trade_date=trade_date)
            except Exception as exc:  # noqa: BLE001 - fail closed per leg
                results.append({"symbol": leg["symbol"], "side": leg["side"],
                                "status": f"decision_error:{type(exc).__name__}"})
                continue
            ok, code, detail = pretrade_fn(
                market, leg["symbol"], leg["side"], float(price),
                trade_date, today=today,
                bars_conn=bars, require_today_quote=bool(price_fn))
            if not ok:
                results.append({"symbol": leg["symbol"], "side": leg["side"],
                                "status": f"pretrade:{code}", "detail": detail})
                continue
            result = submit_fn(
                ctl,
                intent_kwargs={
                    "decision_id": decision_id, "account": account,
                    "symbol": leg["symbol"], "side": leg["side"],
                    "quantity": int(leg["qty"]),
                    "snapshot_id": snapshot_id or f"{trade_date}:{decision_prefix}",
                    "order_type": "LIMIT", "limit_price": float(price),
                    "notes": f"phase6 {decision_prefix}",
                },
                shadow=False, portfolio_loader=loader, market_conn=market,
                required_sources=required_sources)
            results.append({"symbol": leg["symbol"], "side": leg["side"],
                            "status": "submitted" if result.success else "rejected",
                            "reason": getattr(result, "reason", "")})
    finally:
        if bars is not None:
            bars.close()
        market.close()
        ctl.close()
    # A pretrade rejection (limit-up lock, ST, T+1) is an expected skip, not a
    # failed run. Only an unexpected rejection or a decision-write error fails.
    failed = [r for r in results
              if str(r.get("status", "")).startswith(("rejected", "decision_error"))]
    return {"ok": not failed, "results": results, "legs": len(built["legs"]),
            "failed": len(failed)}
