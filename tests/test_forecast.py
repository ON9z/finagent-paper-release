"""F1/F2 — forecast shape, calibration accounting and failure honesty."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.forecast import predict as fp
from src.forecast import score as fs


def _panel(days: int = 120, symbols: int = 10):
    rows = []
    start = date(2026, 1, 5)
    dates = [start + timedelta(days=i) for i in range(days)]
    # Weekdays only to look like a calendar; the code only needs order.
    dates = [d for d in dates if d.weekday() < 5][:days]
    rng = np.random.default_rng(7)
    for symbol in range(symbols):
        price = 10.0 + symbol
        for i, day in enumerate(dates):
            drift = 0.002 * np.sin(i / 9.0 + symbol)
            price = max(1.0, price * (1.0 + drift + rng.normal(0, 0.01)))
            rows.append({
                "date": pd.Timestamp(day), "symbol": f"6000{symbol:02d}",
                "open": price, "close": price, "pre_close": price / (1.0 + drift),
                "high": price, "low": price, "volume": 1e6, "amount": 1e8,
                "industry": "银行", "is_st": False,
                "list_date": "2020-01-01", "delist_date": None,
            })
    return pd.DataFrame(rows), [d.isoformat() for d in dates]


def test_predict_rows_and_quantiles(monkeypatch, tmp_path):
    panel, dates = _panel()
    monkeypatch.setattr(fp, "_load", lambda as_of, db: (panel, dates))

    result = fp.predict_universe(dates[-1], horizon=5, top_n=5,
                                 market_db="x", out_dir=str(tmp_path),
                                 dry_run=True)

    assert result["ok"] is True
    assert 1 <= len(result["rows"]) <= 5
    for row in result["rows"]:
        assert 0.0 <= row["p_up"] <= 1.0
        if row["quantile_status"] == "ok":
            assert row["q10"] <= row["q50"] <= row["q90"]
    assert result["meta"]["conformal_k"] >= 0.5


def _write_forecast(root: Path, as_of: str, rows):
    root.mkdir(parents=True, exist_ok=True)
    payload = {"ok": True, "as_of": as_of, "horizon": 5, "rows": rows,
               "meta": {}}
    (root / f"{as_of}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_score_missing_forecast_is_no_data(tmp_path):
    result = fs.score_forecast("2026-12-01", forecast_dir=str(tmp_path),
                               out_dir=str(tmp_path / "scores"), dry_run=True)
    assert result["status"] == "NO_DATA"
    assert result["reason"] == "forecast_missing"


def test_score_as_of_violation_is_rejected(tmp_path):
    # The file is named for the scored date but its payload claims another one.
    (tmp_path / "2026-12-01.json").write_text(
        json.dumps({"ok": True, "as_of": "2026-11-01", "horizon": 5,
                    "rows": []}), encoding="utf-8")
    result = fs.score_forecast("2026-12-01", forecast_dir=str(tmp_path),
                               out_dir=str(tmp_path / "scores"), dry_run=True)
    assert result["status"] == "NO_DATA"
    assert result["reason"] == "as_of_violation"


def test_score_pending_when_future_dates_missing(tmp_path, monkeypatch):
    _write_forecast(tmp_path, "2026-12-01",
                    [{"symbol": "600000", "p_up": 0.6, "direction": "up",
                      "q10": -0.1, "q50": 0.0, "q90": 0.1, "vol_pred": 0.05,
                      "event_p": 0.1}])
    monkeypatch.setattr(fs, "_load_actuals", lambda db, as_of, h: (None, []))
    result = fs.score_forecast("2026-12-01", forecast_dir=str(tmp_path),
                               out_dir=str(tmp_path / "scores"), dry_run=True)
    assert result["status"] == "pending"
    assert result["reason"] == "future_dates_missing"


def test_score_reports_coverage_and_brier_skill(tmp_path, monkeypatch):
    rows = [{"symbol": "600000", "p_up": 0.5, "direction": "flat",
             "q10": -0.02, "q50": 0.0, "q90": 0.02, "vol_pred": 0.05,
             "event_p": 0.1}]
    _write_forecast(tmp_path, "2026-12-01", rows)
    actuals = {"ret": pd.Series({"600000": 0.0}),
               "vol": pd.Series({"600000": 0.06}),
               "event": pd.Series({"600000": 0.0}),
               "exit_day": "2026-12-08"}
    monkeypatch.setattr(fs, "_load_actuals", lambda db, as_of, h: (actuals, []))
    result = fs.score_forecast("2026-12-01", forecast_dir=str(tmp_path),
                               out_dir=str(tmp_path / "scores"), dry_run=True)
    assert result["status"] == "ok"
    metrics = result["metrics"]
    assert metrics["n"] == 1
    assert metrics["quantile_coverage"] == 1.0
    assert metrics["brier"] == 0.25
    # p=0.5 on a single sample has no skill; the base rate is degenerate (0),
    # so the skill is reported as None rather than a made-up number.
    assert metrics["brier_skill"] is None
    assert metrics["vol_mae"] == pytest.approx(0.01)


def test_platt_calibration_is_bounded_and_identity_when_short():
    import numpy as np
    import pandas as pd
    short = pd.DataFrame({"raw_signal": [0.1] * 10, "fwd": [0.01] * 10})
    a, b, n, method = fp._fit_platt(short)
    assert (a, b, n) == (1.0, 0.0, 10)
    assert method.startswith("identity")

    rng = np.random.default_rng(7)
    x = rng.normal(size=500)
    y = (x + rng.normal(scale=0.5, size=500) > 0).astype(float)
    long = pd.DataFrame({"raw_signal": x, "fwd": np.where(y > 0, 0.01, -0.01)})
    a, b, n, method = fp._fit_platt(long)
    assert method == "platt" and n == 500
    assert np.isfinite(a) and np.isfinite(b)
    assert abs(a) < 100.0
