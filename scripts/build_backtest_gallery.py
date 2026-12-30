# -*- coding: utf-8 -*-
"""Precompute read-only backtest showcases for the public beta.

    py -3.11 -m scripts.build_backtest_gallery [--panel ...] [--out ...]

This is a *showcase* backtest of already-registered declarative specs, run with
the same A-share frictions as the paper engine:

* T+1, 100-share lots, price limits, ST exclusion, suspension skip;
* commission 0.025% (min 5), stamp tax 0.05% on sells, transfer 0.001%;
* 0.2% slippage on both sides, fills at the current close using the previous
  day's score (signal lag 1 day);
* equal-weight top-k, rebalanced every N trading days.

It does **not** produce a verdict and does not replace the pre-registered
``run_strategy_backtest`` path. Output is one JSON file consumed read-only by
the gateway.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import factor_library as fl  # noqa: E402
from src.research import strategy_engine, strategy_library  # noqa: E402
from src.research.panel import load_panel  # noqa: E402
from src.simulation.constraints import (  # noqa: E402
    check_board_lot, check_circuit_breaker, check_price_limit)
from src.simulation.fee_calculator import calculate_total_fee  # noqa: E402
from src.simulation.matching import apply_slippage  # noqa: E402
from src.simulation.metrics import compute_all_metrics  # noqa: E402

COMMISSION = 0.00025
MIN_COMMISSION = 5.0
STAMP = 0.0005
TRANSFER = 1e-5
SLIPPAGE = 0.002
CAPITAL = 1_000_000.0
PRICE_COLS = ("open", "high", "low", "close", "pre_close", "volume",
              "amount", "industry", "is_st")


def _market(symbol: str) -> str:
    return "SH" if symbol[:1] in ("6", "5") else "SZ"


def _limits(symbol: str, price: float, pre_close, is_st: int):
    if pre_close is None or not math.isfinite(float(pre_close)) or pre_close <= 0:
        return None, None
    info = check_price_limit(symbol, price, float(pre_close), _market(symbol),
                             is_st)
    return info["limit_up_price"], info["limit_down_price"]


def _mark(symbol: str, pos: dict, today: pd.DataFrame) -> float:
    if symbol in today.index:
        close = today.loc[symbol, "close"]
        try:
            value = float(close)
        except (TypeError, ValueError):
            value = float("nan")
        if math.isfinite(value) and value > 0:
            pos["last_price"] = value
    return pos["qty"] * pos.get("last_price", 0.0)


def _fee(amount: float, symbol: str, side: str) -> float:
    fees = calculate_total_fee(amount, symbol, side, COMMISSION, STAMP,
                               TRANSFER, MIN_COMMISSION)
    return float(fees["total"])


def simulate(spec: dict, scores: pd.DataFrame, panel: pd.DataFrame) -> dict:
    spec = dict(spec)
    start, end = str(spec["start"]), str(spec["end"])
    top_k = int(spec["portfolio"]["top_k"])
    rebalance = int(spec["portfolio"]["rebalance_days"])
    df = panel.copy()
    df["date"] = df["date"].astype(str).str[:10]
    df = df[(df["date"] >= start) & (df["date"] <= end)]
    df["symbol"] = df["symbol"].astype(str)
    by_date = {d: g.set_index("symbol") for d, g in df.groupby("date", sort=True)}
    dates = sorted(by_date)
    if len(dates) < 5:
        raise ValueError("not_enough_days")
    score_dates = {str(idx)[:10]: row for idx, row in scores.iterrows()}

    cash = CAPITAL
    positions: dict[str, dict] = {}
    trades: list[dict] = []
    rows: list[dict] = []
    bench = 1.0
    traded_amount = 0.0
    last_equity = CAPITAL

    for i, day in enumerate(dates):
        today = by_date[day]
        for pos in positions.values():
            pos["available"] = pos["qty"]
        equity_before = cash + sum(_mark(s, p, today)
                                   for s, p in positions.items())

        prev_day = dates[i - 1] if i else None
        rebalance_today = bool(prev_day and (i - 1) % rebalance == 0)
        target: list[str] = []
        if rebalance_today:
            row = score_dates.get(prev_day)
            if row is not None:
                row = row.dropna()
                row = row[row.index.astype(str).isin(today.index)]
                row = row.sort_values(ascending=False)
                target = [str(s) for s in row.index[:top_k]]
                tradable = []
                for sym in target:
                    rec = today.loc[sym]
                    if int(rec.get("is_st", 0) or 0) > 0:
                        continue
                    if float(rec.get("volume", 0) or 0) <= 0:
                        continue
                    tradable.append(sym)
                target = tradable

        if target:
            for sym in list(positions):
                if sym in target:
                    continue
                pos = positions[sym]
                if pos["available"] <= 0 or sym not in today.index:
                    continue
                rec = today.loc[sym]
                close = float(rec["close"])
                fill = apply_slippage(close, "SELL", SLIPPAGE)
                limit_up, limit_down = _limits(
                    sym, fill, rec.get("pre_close"), int(rec.get("is_st", 0) or 0))
                if limit_down is not None and not check_circuit_breaker(
                        limit_up is not None and fill >= limit_up,
                        fill <= limit_down, "SELL")[0]:
                    continue
                qty = int(pos["available"])
                valid, qty = check_board_lot(qty, symbol=sym)
                if not valid or qty <= 0:
                    continue
                amount = fill * qty
                fee = _fee(amount, sym, "SELL")
                cash += amount - fee
                traded_amount += amount
                pnl = (fill - pos["avg_cost"]) * qty - fee
                trades.append({"date": day, "symbol": sym, "direction": "SELL",
                               "quantity": qty, "price": round(fill, 4),
                               "fee": round(fee, 2), "pnl": round(pnl, 2),
                               "realized_pnl": round(pnl, 2)})
                del positions[sym]

            alloc = equity_before / max(1, len(target))
            for sym in target:
                if sym not in today.index:
                    continue
                rec = today.loc[sym]
                close = float(rec["close"])
                if close <= 0 or float(rec.get("volume", 0) or 0) <= 0:
                    continue
                fill = apply_slippage(close, "BUY", SLIPPAGE)
                limit_up, limit_down = _limits(
                    sym, fill, rec.get("pre_close"), int(rec.get("is_st", 0) or 0))
                if limit_up is not None and not check_circuit_breaker(
                        fill >= limit_up,
                        limit_down is not None and fill <= limit_down, "BUY")[0]:
                    continue
                pos = positions.get(sym)
                held = pos["qty"] if pos else 0
                want = int(math.floor(alloc / fill / 100.0) * 100)
                qty = want - held
                valid, qty = check_board_lot(qty, symbol=sym)
                if not valid or qty <= 0:
                    continue
                amount = fill * qty
                fee = _fee(amount, sym, "BUY")
                if amount + fee > cash:
                    continue
                cash -= amount + fee
                traded_amount += amount
                if pos is None:
                    positions[sym] = {"qty": qty, "available": 0,
                                      "avg_cost": fill + fee / qty,
                                      "last_price": close}
                else:
                    total = pos["qty"] + qty
                    pos["avg_cost"] = (pos["avg_cost"] * pos["qty"] +
                                       (amount + fee)) / total
                    pos["qty"] = total
                    pos["available"] = pos["qty"]
                trades.append({"date": day, "symbol": sym, "direction": "BUY",
                               "quantity": qty, "price": round(fill, 4),
                               "fee": round(fee, 2), "pnl": None})

        equity = cash + sum(_mark(s, p, today) for s, p in positions.items())
        rets = []
        for sym, rec in today.iterrows():
            pre = rec.get("pre_close")
            close = rec.get("close")
            if (pre is not None and close is not None
                    and math.isfinite(float(pre)) and float(pre) > 0
                    and math.isfinite(float(close))):
                rets.append(float(close) / float(pre) - 1.0)
        if rets:
            bench *= 1.0 + sum(rets) / len(rets)
        rows.append({"date": day, "equity": equity, "benchmark": bench})
        last_equity = equity

    equity_df = pd.DataFrame(rows)
    equity_df["total_value"] = equity_df["equity"]
    equity_df["daily_return"] = equity_df["equity"].pct_change()
    trades_df = pd.DataFrame(trades)
    metrics = compute_all_metrics(equity_df, trades_df, CAPITAL)
    sells = [t for t in trades if t["direction"] == "SELL" and t["pnl"] is not None]
    wins = [t for t in sells if t["pnl"] > 0]
    days = max(1, len(rows))
    sample = rows[::5]
    if rows and sample[-1]["date"] != rows[-1]["date"]:
        sample.append(rows[-1])
    return {
        "metrics": metrics,
        "equity": [[r["date"], round(r["equity"] / CAPITAL, 6)] for r in sample],
        "benchmark": [[r["date"], round(r["benchmark"], 6)] for r in sample],
        "monthly": _monthly(rows, CAPITAL),
        "trades": {
            "count": len(trades),
            "sells": len(sells),
            "win_rate": round(len(wins) / len(sells), 4) if sells else None,
            "turnover_daily": round(
                traded_amount / max(1.0, CAPITAL) / days, 4),
        },
        "costs": {"commission": COMMISSION, "min_commission": MIN_COMMISSION,
                  "stamp": STAMP, "transfer": TRANSFER,
                  "slippage": SLIPPAGE},
        "caveats": [
            "A股 T+1、100 股整手、涨跌停与 ST 过滤由共享 constraints 处理",
            "未含冲击成本、停牌排队与融券约束；成交价按当日收盘 + 0.2% 滑点",
            "展示性回测；判决以预注册协议的 DSR/PBO 为准，历史不代表未来",
        ],
    }


def _monthly(rows: list[dict], capital: float) -> dict:
    out: dict[str, float] = {}
    first: dict[str, float] = {}
    last: dict[str, float] = {}
    for row in rows:
        month = row["date"][:7]
        if month not in first:
            first[month] = row["equity"]
        last[month] = row["equity"]
    for month in first:
        out[month] = round(last[month] / first[month] - 1.0, 4)
    return out


def _run_one(name: str, version: int, market_db: str | None) -> dict:
    spec = strategy_library.load_spec(name, version)
    if "terms" not in (spec.get("score") or {}):
        raise ValueError("code_spec_unsupported")
    need = set(PRICE_COLS)
    for term in spec["score"]["terms"]:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    start = date.fromisoformat(str(spec["start"]))
    panel_start = (start - timedelta(days=260)).isoformat()
    panel = load_panel(panel_start, str(spec["end"]), sorted(need),
                       universe=spec["universe"], db_path=market_db,
                       assert_end=None)
    scores = strategy_engine.compute_scores(panel, spec)
    result = simulate(spec, scores, panel)
    return {
        "id": f"{name}_v{version}",
        "name": f"{name} v{version}",
        "spec_hash": spec.get("spec_hash") or "",
        "start": str(spec["start"]), "end": str(spec["end"]),
        "universe": spec.get("universe"),
        "top_k": spec["portfolio"]["top_k"],
        "rebalance_days": spec["portfolio"]["rebalance_days"],
        **result,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="build backtest showcase gallery")
    ap.add_argument("--panel", default=str(
        _ROOT / "logs" / "research" / "panel"))
    ap.add_argument("--market-db", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--names", default="observing2_pilot,observing3_pilot")
    args = ap.parse_args(argv)
    out = Path(args.out) if args.out else Path(args.panel) / "backtests.json"
    runs, errors = [], {}
    seen: dict[str, dict] = {}
    for name in [n.strip() for n in args.names.split(",") if n.strip()]:
        try:
            latest = strategy_library.latest(name)
            if not latest:
                errors[name] = "not_found"
                continue
            digest = str(latest.get("spec_hash") or "")
            if digest and digest in seen:
                seen[digest].setdefault("aliases", []).append(name)
                continue
            run = _run_one(name, int(latest["version"]), args.market_db)
            runs.append(run)
            if digest:
                seen[digest] = run
        except Exception as exc:  # noqa: BLE001
            errors[name] = type(exc).__name__ + ":" + str(exc)[:120]
    payload = {"generated_at": pd.Timestamp.now(tz="UTC").isoformat(
        timespec="seconds"), "status": "ok" if runs else "unavailable",
        "runs": runs, "errors": errors}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": bool(runs), "out": str(out),
                      "runs": [r["id"] for r in runs], "errors": errors},
                     ensure_ascii=False))
    return 0 if runs else 2


if __name__ == "__main__":
    raise SystemExit(main())
