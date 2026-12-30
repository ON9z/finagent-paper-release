# -*- coding: utf-8 -*-
"""Score matured forecasts: direction Brier/BSS, quantile coverage, vol, event.

Rules
-----
* A forecast is scored only when the exit session exists. Missing future data
  is ``pending``; no forecast file is ``NO_DATA`` -- neither may be reported as
  "calibrated".
* The forward return starts at the session **after** ``as_of`` (the forecast is
  made after that close), matching :mod:`src.forecast.predict`.
* Brier is reported with its **skill score** against the sample base rate:
  ``BSS = 1 - Brier / Brier(base)``. A raw Brier on a skewed sample can look
  good with no skill at all.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.research.panel import load_panel

DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
EVENT_MOVE = 0.095


def _atomic_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _future_dates(db: str, as_of: str, n: int) -> list[str]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT DISTINCT date FROM stock_daily_qfq WHERE date>? AND close>0"
            " ORDER BY date LIMIT ?", (as_of, n)).fetchall()
    finally:
        conn.close()
    return [str(r[0])[:10] for r in rows]


def _load_actuals(db: str, as_of: str, horizon: int):
    dates = _future_dates(db, as_of, horizon + 1)
    if len(dates) < horizon + 1:
        return None, dates
    exit_day = dates[horizon]  # t+1 .. t+1+h; the last is index h
    panel = load_panel(dates[0], exit_day,
                       ["open", "close", "pre_close"],
                       universe="main", db_path=db, assert_end=None)
    if panel.empty:
        return None, dates
    panel["date"] = pd.to_datetime(panel["date"]).astype("datetime64[ns]")
    panel["symbol"] = panel["symbol"].astype(str)
    panel = panel.sort_values(["symbol", "date"], kind="mergesort")
    g = panel.groupby("symbol", sort=False)
    first_open = g["open"].first()
    last_close = g["close"].last()
    daily_ret = g["close"].pct_change()
    realized_daily_vol = daily_ret.groupby(panel["symbol"]).std()
    event = (panel["close"] / panel["pre_close"] - 1.0 >= EVENT_MOVE)
    event_any = event.groupby(panel["symbol"]).any()
    ret = last_close / first_open - 1.0
    realized_h = realized_daily_vol * math.sqrt(horizon)
    return {
        "ret": ret.dropna(),
        "vol": realized_h.dropna(),
        "event": event_any.astype(float),
        "exit_day": exit_day,
    }, dates


def _brier(probs, outcomes) -> float | None:
    if len(probs) == 0:
        return None
    return float(np.mean((np.asarray(probs) - np.asarray(outcomes)) ** 2))


def _bss(probs, outcomes) -> float | None:
    b = _brier(probs, outcomes)
    if b is None:
        return None
    base = float(np.mean(outcomes))
    b0 = _brier([base] * len(outcomes), outcomes)
    if not b0:
        return None
    return float(1.0 - b / b0)


def score_forecast(as_of, *, horizon: int = 5, market_db: str | None = None,
                   forecast_dir: str | None = None,
                   filename: str | None = None,
                   out_dir: str | None = None,
                   dry_run: bool = False) -> dict:
    as_of = as_of.isoformat() if isinstance(as_of, date) else str(as_of)
    db = market_db or os.environ.get("FINAGENT_MARKET_DB") or DEFAULT_MARKET_DB
    root = Path(__file__).resolve().parents[2]
    fdir = Path(forecast_dir) if forecast_dir is not None else root / "logs" / "forecast"
    path = fdir / (filename or f"{as_of}.json")
    if not path.exists():
        return {"status": "NO_DATA", "as_of": as_of, "horizon": horizon,
                "reason": "forecast_missing"}
    try:
        forecast = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {"status": "NO_DATA", "as_of": as_of, "horizon": horizon,
                "reason": "forecast_invalid"}
    if forecast.get("as_of") != as_of:
        return {"status": "NO_DATA", "as_of": as_of, "horizon": horizon,
                "reason": "as_of_violation"}
    rows = forecast.get("rows") or []
    actuals, dates = _load_actuals(db, as_of, horizon)
    if actuals is None:
        return {"status": "pending", "as_of": as_of, "horizon": horizon,
                "reason": "future_dates_missing", "future_n": len(dates)}
    ret = actuals["ret"]
    matched = [row for row in rows if row.get("symbol") in ret.index]
    if not matched:
        return {"status": "NO_DATA", "as_of": as_of, "horizon": horizon,
                "reason": "no_symbols_matched", "n_forecast": len(rows)}
    y_up = [1.0 if float(ret[row["symbol"]]) > 0 else 0.0 for row in matched]
    p_up = [float(row["p_up"]) for row in matched]
    direction_hits = []
    for row in matched:
        change = float(ret[row["symbol"]])
        d = row.get("direction")
        direction_hits.append(
            (d == "up" and change > 0) or (d == "down" and change < 0)
            or (d == "flat" and abs(change) <= 0.01))
    q_rows = [row for row in matched
              if row.get("q10") is not None and row.get("q90") is not None]
    coverage = None
    interval_score = None
    if q_rows:
        covered = 0
        scores = []
        for row in q_rows:
            change = float(ret[row["symbol"]])
            lo, hi = float(row["q10"]), float(row["q90"])
            covered += int(lo <= change <= hi)
            alpha = 0.20
            score = (hi - lo)
            if change < lo:
                score += (2.0 / alpha) * (lo - change)
            elif change > hi:
                score += (2.0 / alpha) * (change - hi)
            scores.append(score)
        coverage = covered / len(q_rows)
        interval_score = float(np.mean(scores))
    vol_rows = [row for row in matched
                if row.get("vol_pred") is not None and row["symbol"] in actuals["vol"].index]
    vol_mae = None
    qlike = None
    if vol_rows:
        errs = []
        ql = []
        for row in vol_rows:
            pred = float(row["vol_pred"])
            real = float(actuals["vol"][row["symbol"]])
            errs.append(abs(pred - real))
            if pred > 0 and real > 0:
                ql.append(math.log(pred * pred) + (real * real) / (pred * pred))
        vol_mae = float(np.mean(errs))
        qlike = float(np.mean(ql)) if ql else None
    event_rows = [row for row in matched
                  if row.get("event_p") is not None
                  and row["symbol"] in actuals["event"].index]
    event_brier = event_precision = event_recall = None
    if event_rows:
        probs = [float(row["event_p"]) for row in event_rows]
        outcomes = [float(actuals["event"][row["symbol"]]) for row in event_rows]
        event_brier = _brier(probs, outcomes)
        predicted = [p >= 0.5 for p in probs]
        tp = sum(1 for p, o in zip(predicted, outcomes) if p and o > 0)
        fp = sum(1 for p, o in zip(predicted, outcomes) if p and o == 0)
        fn = sum(1 for p, o in zip(predicted, outcomes) if not p and o > 0)
        event_precision = tp / (tp + fp) if tp + fp else None
        event_recall = tp / (tp + fn) if tp + fn else None
    buckets = []
    edges = np.linspace(0.0, 1.0, 11)
    for i in range(10):
        lo, hi = edges[i], edges[i + 1]
        idx = [j for j, p in enumerate(p_up) if lo <= p < hi or (i == 9 and p == 1.0)]
        if not idx:
            continue
        buckets.append({"lo": round(lo, 2), "hi": round(hi, 2), "n": len(idx),
                        "hit_rate": round(float(np.mean([y_up[j] for j in idx])), 6)})
    metrics = {
        "n": len(matched),
        "direction_hit_rate": round(float(np.mean(direction_hits)), 6),
        "brier": None if (b := _brier(p_up, y_up)) is None else round(b, 6),
        "brier_skill": None if (s := _bss(p_up, y_up)) is None else round(s, 6),
        "quantile_coverage": None if coverage is None else round(coverage, 6),
        "interval_score": None if interval_score is None else round(interval_score, 6),
        "vol_mae": None if vol_mae is None else round(vol_mae, 6),
        "qlike": None if qlike is None else round(qlike, 6),
        "event_brier": None if event_brier is None else round(event_brier, 6),
        "event_precision": event_precision,
        "event_recall": event_recall,
    }
    result = {"status": "ok", "as_of": as_of, "horizon": horizon,
              "exit_day": actuals["exit_day"], "metrics": metrics,
              "buckets": buckets}
    if not dry_run:
        out = Path(out_dir) if out_dir is not None else root / "logs" / "forecast" / "scores"
        _atomic_json(out / f"{as_of}.json", result)
        _atomic_json(root / "logs" / "research" / "panel" / "forecast_scores.json",
                     result)
    return result


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="score a matured forecast")
    parser.add_argument("--date", required=True)
    parser.add_argument("--horizon", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--db", default=None)
    parser.add_argument("--forecast-dir", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args(argv)
    try:
        result = score_forecast(args.date, horizon=args.horizon, market_db=args.db,
                                forecast_dir=args.forecast_dir,
                                out_dir=args.out_dir, dry_run=args.dry_run)
    except (sqlite3.Error, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
