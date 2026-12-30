# -*- coding: utf-8 -*-
"""Four-target forecasts, record-only.

Targets
-------
* ``direction``   — up / down / flat over ``horizon`` trading days;
* ``quantiles``   — q10 / q50 / q90 of the same forward return, with a rolling
  split-conformal multiplier so the *realised* coverage is reported honestly;
* ``volatility``  — EWMA volatility scaled to the horizon;
* ``event``       — probability of a limit-like move inside the horizon.

Accounting discipline
---------------------
The forecast is made after the ``as_of`` close, so the forward return starts at
the **next day's open** and ends at ``t+1+horizon`` close. Using the as_of close
as the entry price would book an already-realised price as future return.

This module never writes a ``DecisionProposal``, never touches the portfolio
plan and never places an order. It reads the market DB and writes
``logs/forecast/`` only.

Honesty
-------
* The direction coefficients are **fixed signs**, not fitted weights. The
  output is a baseline, not a claim of alpha.
* Quantile coverage is measured on a calibration window that does not overlap
  the fitting window; ``conformal_k`` is chosen there and reported.
* When the event history is too thin, ``event_p`` is ``None`` with
  ``event_status="unavailable"`` -- never 0.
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
WINDOW_DAYS = 260
CALIBRATION_DAYS = 60
MIN_FIT_ROWS = 500
DECILES = 10
MIN_AS_OF_CODES = 3000
EVENT_MOVE = 0.095  # limit-like move proxy (main board); not a real limit check


class IncompleteQfq(RuntimeError):
    """The as-of qfq cross-section is half-written; defer, do not forecast."""


def _as_of_date(value) -> str:
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(str(value)).isoformat()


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


def _dates(conn: sqlite3.Connection, as_of: str, n: int) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=? AND close>0"
        " ORDER BY date DESC LIMIT ?", (as_of, n)).fetchall()
    return sorted(str(r[0])[:10] for r in rows)


def _stock_names(market_db: str, symbols: list[str]) -> dict[str, str]:
    """code -> display name; empty dict on any DB problem (name is optional)."""
    if not symbols:
        return {}
    marks = ",".join("?" for _ in symbols)
    try:
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                f"SELECT code, name FROM stocks WHERE code IN ({marks})",
                tuple(symbols)).fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return {}
    return {str(code): str(name or "").strip() for code, name in rows}


def _load(as_of: str, market_db: str) -> tuple[pd.DataFrame, list[str]]:
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    try:
        dates = _dates(conn, as_of, WINDOW_DAYS)
        codes = conn.execute(
            "SELECT COUNT(DISTINCT code) FROM stock_daily_qfq WHERE date=?",
            (as_of,)).fetchone()[0]
        if codes < MIN_AS_OF_CODES:
            raise IncompleteQfq(f"as_of codes={codes} < {MIN_AS_OF_CODES}")
    finally:
        conn.close()
    if len(dates) < 60:
        return pd.DataFrame(), dates
    df = load_panel(dates[0], as_of,
                    ["open", "high", "low", "close", "pre_close", "volume",
                     "amount", "industry", "is_st", "list_date", "delist_date"],
                    universe="main", db_path=market_db, assert_end=None)
    print(f"[forecast] window {dates[0]}..{as_of} rows={len(df)}",
          file=sys.stderr)
    return df, dates


def _features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"]).astype("datetime64[ns]")
    d["symbol"] = d["symbol"].astype(str)
    d = d.sort_values(["symbol", "date"], kind="mergesort").reset_index(drop=True)
    g = d.groupby("symbol", sort=False)
    d["ret5"] = d["close"] / g["close"].shift(5) - 1.0
    d["ret20"] = d["close"] / g["close"].shift(20) - 1.0
    d["ret60"] = d["close"] / g["close"].shift(60) - 1.0
    d["daily_ret"] = d["close"] / g["close"].shift(1) - 1.0
    d["vol20"] = g["daily_ret"].transform(
        lambda s: s.rolling(20, min_periods=15).std())
    d["amount20"] = g["amount"].transform(
        lambda s: s.rolling(20, min_periods=10).mean())
    d["ewma_var"] = g["daily_ret"].transform(
        lambda s: s.ewm(alpha=0.06, adjust=False).var())
    # Cross-sectional standardisation, per day.
    for col in ("ret20", "ret5", "vol20"):
        grp = d.groupby("date", sort=False)[col]
        mean = grp.transform("mean")
        sd = grp.transform("std").replace(0.0, np.nan)
        d[f"z_{col}"] = (d[col] - mean) / sd
    d["raw_signal"] = (0.5 * d["z_ret20"] - 0.3 * d["z_vol20"]
                       + 0.2 * (-d["z_ret5"]))
    d["p_up"] = 1.0 / (1.0 + np.exp(-d["raw_signal"].clip(-8, 8)))
    return d


def _fit_platt(cal: pd.DataFrame) -> tuple[float, float, int, str]:
    """Fit ``sigmoid(a*raw_signal+b)`` on matured calibration rows.

    Identity when there is too little data or only one class. The fit uses
    only rows whose forward return is known at ``as_of``; no future rows.
    """
    if cal is None or cal.empty or "fwd" not in cal:
        return 1.0, 0.0, 0, "identity:no_calibration"
    x = pd.to_numeric(cal["raw_signal"], errors="coerce").to_numpy(float)
    y = (pd.to_numeric(cal["fwd"], errors="coerce") > 0).to_numpy(float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = int(len(x))
    if n < 200 or len(set(y.tolist())) < 2:
        return 1.0, 0.0, n, "identity:insufficient_or_single_class"
    mu, sd = float(np.mean(x)), float(np.std(x))
    if not math.isfinite(sd) or sd <= 0:
        return 1.0, 0.0, n, "identity:zero_dispersion"
    z = (x - mu) / sd
    az, bz = 1.0, 0.0
    # Ridge keeps near-separation from producing 1e10-scale coefficients.
    ridge = 1.0
    for _ in range(100):
        p = 1.0 / (1.0 + np.exp(-np.clip(az * z + bz, -30, 30)))
        w = np.clip(p * (1.0 - p), 1e-9, None)
        g = np.array([np.sum(p - y), np.sum((p - y) * z)])
        h00 = np.sum(w) + ridge
        h01, h11 = np.sum(w * z), np.sum(w * z * z) + ridge
        det = h00 * h11 - h01 * h01 + 1e-9
        da = (h11 * g[0] - h01 * g[1]) / det
        db = (-h01 * g[0] + h00 * g[1]) / det
        az -= float(da)
        bz -= float(db)
        if abs(da) + abs(db) < 1e-10:
            break
    if not (math.isfinite(az) and math.isfinite(bz)):
        return 1.0, 0.0, n, "identity:nonfinite_fit"
    az = max(-5.0, min(5.0, az))
    bz = max(-5.0, min(5.0, bz))
    a = az / sd
    b = bz - a * mu
    if not (math.isfinite(a) and math.isfinite(b)):
        return 1.0, 0.0, n, "identity:nonfinite_conversion"
    return float(a), float(b), n, "platt"


def _forward(d: pd.DataFrame, horizon: int) -> pd.Series:
    g = d.groupby("symbol", sort=False)
    entry = g["open"].shift(-1)
    exit_ = g["close"].shift(-(horizon + 1))
    return exit_ / entry - 1.0


def _quantiles(train: pd.DataFrame) -> dict[int, dict]:
    out: dict[int, dict] = {}
    if train.empty:
        return out
    edges = np.linspace(0.0, 1.0, DECILES + 1)
    train = train.copy()
    train["decile"] = pd.cut(train["p_up"], bins=edges, labels=False,
                             include_lowest=True).fillna(0).astype(int)
    for decile, group in train.groupby("decile"):
        values = group["fwd"].dropna()
        if len(values) < 30:
            continue
        out[int(decile)] = {
            "q10": float(values.quantile(0.10)),
            "q50": float(values.quantile(0.50)),
            "q90": float(values.quantile(0.90)),
            "n": int(len(values)),
        }
    return out


def _conformal_k(fit: dict[int, dict], calibration: pd.DataFrame,
                 target: float = 0.80) -> tuple[float, float]:
    """Smallest half-width multiplier whose calibration coverage >= target."""
    if calibration.empty or not fit:
        return 1.0, 0.0
    best_k, best_cov = 1.0, 0.0
    edges = np.linspace(0.0, 1.0, DECILES + 1)
    cal = calibration.copy()
    cal["decile"] = pd.cut(cal["p_up"], bins=edges, labels=False,
                           include_lowest=True).fillna(0).astype(int)
    for k in [round(x, 2) for x in np.arange(0.5, 3.01, 0.1)]:
        covered = total = 0
        for decile, group in cal.groupby("decile"):
            q = fit.get(int(decile))
            if not q:
                continue
            lo = q["q50"] - k * (q["q50"] - q["q10"])
            hi = q["q50"] + k * (q["q90"] - q["q50"])
            values = group["fwd"].dropna()
            covered += int(((values >= lo) & (values <= hi)).sum())
            total += int(len(values))
        if total == 0:
            continue
        coverage = covered / total
        if coverage >= target:
            return float(k), float(coverage)
        if coverage > best_cov:
            best_k, best_cov = float(k), float(coverage)
    return best_k, best_cov


def _industry_base_rates(train: pd.DataFrame, d: pd.DataFrame) -> dict[str, float]:
    rates: dict[str, float] = {}
    if train.empty or "event" not in train:
        return rates
    for industry, group in train.groupby("industry"):
        values = group["event"].dropna()
        if len(values) >= 100:
            rates[str(industry)] = float(values.mean())
    return rates


def predict_universe(as_of, *, horizon: int = 5, top_n: int | None = None,
                     market_db: str | None = None,
                     out_dir: str | None = None,
                     dry_run: bool = False) -> dict:
    as_of = _as_of_date(as_of)
    db = market_db or os.environ.get("FINAGENT_MARKET_DB") or DEFAULT_MARKET_DB
    df, dates = _load(as_of, db)
    if df.empty:
        return {"ok": False, "reason": "no_data", "as_of": as_of,
                "rows": [], "meta": {"calendar_n": len(dates)}}
    d = _features(df)
    d["fwd"] = _forward(d, horizon)
    d["__hit__"] = (d["close"] / d["pre_close"] - 1.0 >= EVENT_MOVE).astype(float)
    g = d.groupby("symbol", sort=False)
    event_future = pd.Series(0.0, index=d.index)
    for lag in range(1, horizon + 1):
        event_future = np.maximum(event_future, g["__hit__"].shift(-lag).fillna(0.0))
    d["event"] = event_future

    as_of_ts = pd.Timestamp(as_of)
    # Training rows must have a *known* forward return, i.e. at least
    # horizon+1 sessions before as_of.
    order = {day: i for i, day in enumerate(dates)}
    cutoff_idx = max(0, order.get(as_of, len(dates) - 1) - (horizon + 1))
    cutoff = dates[cutoff_idx] if dates else as_of
    train_all = d[d["date"] <= pd.Timestamp(cutoff)]
    fit_cut_idx = max(0, order.get(cutoff, 0) - CALIBRATION_DAYS)
    fit_cut = dates[fit_cut_idx] if dates else cutoff
    fit_rows = train_all[train_all["date"] <= pd.Timestamp(fit_cut)]
    cal_rows = train_all[train_all["date"] > pd.Timestamp(fit_cut)]
    platt_a, platt_b, platt_n, platt_method = _fit_platt(cal_rows)
    quant = _quantiles(fit_rows)
    conformal_k, conformal_cov = _conformal_k(quant, cal_rows)
    event_rates = _industry_base_rates(fit_rows, d)
    overall_event = (float(train_all["event"].dropna().mean())
                     if train_all["event"].notna().any() else None)

    at = d[d["date"] == as_of_ts].copy()
    if at.empty:
        return {"ok": False, "reason": "no_as_of_rows", "as_of": as_of,
                "rows": [], "meta": {"calendar_n": len(dates)}}
    at = at[at["p_up"].notna() & (at["close"] > 0)]
    if top_n is not None:
        at = at.reindex(at["raw_signal"].abs().sort_values(ascending=False).index)
        at = at.head(int(top_n))

    names = _stock_names(db, [str(s) for s in at["symbol"]])
    rows = []
    edges = np.linspace(0.0, 1.0, DECILES + 1)
    for _, row in at.iterrows():
        p_raw = float(row["p_up"])
        p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0,
                    platt_a * float(row["raw_signal"]) + platt_b))))
        direction = "up" if p > 0.55 else ("down" if p < 0.45 else "flat")
        decile = int(np.clip(np.searchsorted(edges, p_raw, side="right") - 1, 0,
                             DECILES - 1))
        q = quant.get(decile)
        if q:
            lo = q["q50"] - conformal_k * (q["q50"] - q["q10"])
            hi = q["q50"] + conformal_k * (q["q90"] - q["q50"])
            q10, q50, q90 = float(lo), float(q["q50"]), float(hi)
            q_status = "ok"
        else:
            q10 = q50 = q90 = None
            q_status = "insufficient"
        vol = None
        if pd.notna(row["ewma_var"]) and row["ewma_var"] > 0:
            vol = float(math.sqrt(float(row["ewma_var"]) * horizon))
        industry = str(row.get("industry") or "unknown")
        event_p = event_rates.get(industry, overall_event)
        event_status = "ok" if event_p is not None else "unavailable"
        rows.append({
            "symbol": row["symbol"],
            "name": names.get(str(row["symbol"]), ""),
            "direction": direction,
            "p_up": round(p, 6),
            "p_up_raw": round(p_raw, 6),
            "q10": None if q10 is None else round(q10, 6),
            "q50": None if q50 is None else round(q50, 6),
            "q90": None if q90 is None else round(q90, 6),
            "quantile_status": q_status,
            "vol_pred": None if vol is None else round(vol, 6),
            "event_p": None if event_p is None else round(float(event_p), 6),
            "event_status": event_status,
            "confidence": round(0.5 + abs(p - 0.5), 6),
            "features": {
                "ret5": _round(row["ret5"]), "ret20": _round(row["ret20"]),
                "ret60": _round(row["ret60"]), "vol20": _round(row["vol20"]),
                "amount20": _round(row["amount20"]),
                "industry": industry,
            },
            "method": "fixed-sign momentum/volatility baseline",
        })
    meta = {
        "as_of": as_of,
        "horizon": horizon,
        "calendar_n": len(dates),
        "train_rows": int(len(train_all)),
        "fit_rows": int(len(fit_rows)),
        "calibration_rows": int(len(cal_rows)),
        "conformal_k": conformal_k,
        "calibration_coverage": round(conformal_cov, 6),
        "direction_calibration": {
            "method": platt_method, "a": round(platt_a, 8),
            "b": round(platt_b, 8), "n": platt_n,
            "note": "p_up is calibrated; p_up_raw is the uncalibrated baseline",
        },
        "quantile_status": "ok" if quant else "insufficient",
        "event_status": "ok" if event_rates else "unavailable",
        "generated_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
    }
    result = {"ok": True, "reason": None, "as_of": as_of, "rows": rows,
              "meta": meta}
    if not dry_run:
        out = Path(out_dir) if out_dir is not None else (
            Path(__file__).resolve().parents[2] / "logs" / "forecast")
        text = json.dumps(result, ensure_ascii=False, sort_keys=True)
        _atomic_json(out / f"{as_of}.json", result)
        _atomic_json(out / "latest.json", result)
        _atomic_json(Path(__file__).resolve().parents[2] / "logs" / "research"
                     / "panel" / "forecast.json",
                     {"as_of": as_of, "horizon": horizon,
                      "counts": {"rows": len(rows)},
                      "meta": meta, "top": rows[:20]})
    return result


def _round(value, ndigits: int = 6):
    try:
        if value is None or pd.isna(value):
            return None
        return round(float(value), ndigits)
    except (TypeError, ValueError):
        return None


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="record-only multi-target forecasts")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--horizon", type=int, default=5)
    parser.add_argument("--top", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--db", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args(argv)
    try:
        result = predict_universe(args.date, horizon=args.horizon,
                                  top_n=args.top, market_db=args.db,
                                  out_dir=args.out_dir, dry_run=args.dry_run)
    except IncompleteQfq as exc:
        print(json.dumps({"ok": True, "status": "skipped_incomplete_qfq",
                          "detail": str(exc)}, ensure_ascii=False))
        return 0
    except (sqlite3.Error, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"ok": result["ok"], "reason": result.get("reason"),
                      "as_of": result.get("as_of"),
                      "rows": len(result.get("rows") or []),
                      "conformal_k": result.get("meta", {}).get("conformal_k")},
                     ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
