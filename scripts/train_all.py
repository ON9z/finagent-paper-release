#!/usr/bin/env python
"""One-click training pipeline for all 3 FinAgent ML models.

Trains in order:
  1. Daily LSTM   (ml_model_v4.pt)    — from stock_daily data
  2. Real LSTM    (ml_model_real.pt)  — daily bars built from minute data
  3. Minute LSTM  (ml_model_minute.pt) — 5-min bar sequences

GPU-accelerated (RTX 4060). Safe to re-run — models are overwritten.
"""
import sys, os, time, gc
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import torch
import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger, setup_logging
from src.utils.config_loader import get_data_dir
from src.ml.trainer import (
    LSTMPredictor, FeatureEngineer, ModelTrainer,
    DEVICE, _save_model_meta,
)

setup_logging(level="INFO")
logger = get_logger(__name__)

MODELS_DIR = get_data_dir() / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

# ═══════════════════════════════════════════════════════════════
# Model 1: Daily LSTM — from stock_daily across all sources
# ═══════════════════════════════════════════════════════════════

def train_daily_model():
    """Train LSTM on daily stock data from all available DBs."""
    print("\n" + "=" * 60)
    print("  MODEL 1/3: Daily LSTM classifier")
    print("=" * 60)

    import sqlite3

    # Collect daily data from multiple sources
    sources = [
        ("ml_training", str(get_data_dir() / "ml_training.db"), "stock_daily"),
        ("market_data", str(get_data_dir() / "database" / "market_data.db"), "stock_daily"),
    ]

    all_dfs = []
    for src_name, db_path, table in sources:
        if not os.path.exists(db_path):
            print(f"  [SKIP] {src_name} — not found")
            continue
        try:
            conn = sqlite3.connect(db_path)
            df = pd.read_sql_query(
                f"SELECT code, date, open, high, low, close, volume, amount FROM \"{table}\"",
                conn
            )
            conn.close()
            # Normalize date format (handle both 20260728 and 2026-07-28)
            df["date"] = df["date"].astype(str).str.replace("-", "").str[:8]
            df = df[df["date"].str.match(r"^\d{8}$")]
            all_dfs.append(df)
            print(f"  [{src_name}] {len(df):,} rows from {df['code'].nunique()} stocks")
        except Exception as e:
            print(f"  [SKIP] {src_name} — {e}")

    if not all_dfs:
        print("  No daily data available. Fetching from Sina...")
        # Try fetching via data pipeline
        from src.ml.data_pipeline import MLDataPipeline
        pipe = MLDataPipeline()
        pipe.fetch_all_stocks()
        # Try again
        conn = sqlite3.connect(str(get_data_dir() / "ml_training.db"))
        df = pd.read_sql_query(
            "SELECT code, date, open, high, low, close, volume, amount FROM stock_daily",
            conn
        )
        conn.close()
        if len(df) < 1000:
            return {"status": "insufficient_data", "note": "Run data pipeline first"}
        all_dfs = [df]

    df_all = pd.concat(all_dfs, ignore_index=True)
    df_all = df_all.drop_duplicates(subset=["code", "date"])
    df_all = df_all.sort_values(["code", "date"])

    # Ensure numeric types
    for col in ["open", "high", "low", "close", "volume", "amount"]:
        df_all[col] = pd.to_numeric(df_all[col], errors="coerce")
    df_all = df_all.dropna(subset=["close"])

    stocks = df_all["code"].nunique()
    rows = len(df_all)
    date_min = df_all["date"].min()
    date_max = df_all["date"].max()
    print(f"\n  Combined: {rows:,} rows × {stocks} stocks [{date_min} ~ {date_max}]")

    if rows < 5000:
        print("  Insufficient data for daily model (< 5K rows).")
        return {"status": "insufficient_data", "rows": rows, "stocks": stocks}

    # Train
    trainer = ModelTrainer(use_lstm=True)
    t0 = time.time()
    result = trainer.train(df_all, epochs=60)
    elapsed = time.time() - t0

    print(f"\n  {'=' * 56}")
    print(f"  Daily LSTM: train={result.get('train_accuracy', 0):.3f} "
          f"val={result.get('val_accuracy', 0):.3f} "
          f"test={result.get('test_accuracy', 0):.3f}")
    print(f"  Samples: {result.get('samples', 0):,} | Features: {result.get('features', 0)}")
    print(f"  Time: {elapsed:.0f}s | Device: {DEVICE}")
    print(f"  Saved: {MODELS_DIR / 'ml_model_v4.pt'}")
    return result


# ═══════════════════════════════════════════════════════════════
# Model 2: Real data LSTM — daily bars built from minute data
# ═══════════════════════════════════════════════════════════════

def train_real_model():
    """Train LSTM on daily bars aggregated from minute data."""
    print("\n" + "=" * 60)
    print("  MODEL 2/3: Real-data LSTM (minute → daily aggregation)")
    print("=" * 60)

    import sqlite3

    db_path = str(get_data_dir() / "minute_bars.db")
    if not os.path.exists(db_path):
        return {"status": "no_data"}

    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT COUNT(DISTINCT code) FROM minute_bars")
    stock_count = cur.fetchone()[0]
    cur = conn.execute("SELECT COUNT(*) FROM minute_bars")
    total_bars = cur.fetchone()[0]

    print(f"  minute_bars: {total_bars:,} rows × {stock_count} stocks")

    if stock_count < 10 or total_bars < 50000:
        conn.close()
        return {"status": "insufficient", "stocks": stock_count, "bars": total_bars}

    # Aggregate minute → daily
    print("  Aggregating minute → daily bars...")
    df = pd.read_sql_query("""
        SELECT code,
               substr(timestamp, 1, 10) as date,
               AVG(open) as open,
               MAX(high) as high,
               MIN(low) as low,
               AVG(close) as close,
               SUM(volume) as volume,
               SUM(amount) as amount,
               COUNT(*) as bar_count
        FROM minute_bars
        GROUP BY code, date
        HAVING bar_count >= 10
        ORDER BY code, date
    """, conn)
    conn.close()

    print(f"  Daily bars: {len(df):,} rows from {df['code'].nunique()} stocks")

    if len(df) < 1000:
        return {"status": "insufficient_rows", "rows": len(df)}

    df = df.sort_values(["code", "date"])
    for col in ["open", "high", "low", "close", "volume", "amount"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close"])

    # Feature engineering
    fe = FeatureEngineer()
    df = fe.compute_all(df)
    df = fe.compute_target(df)
    df = df.dropna()

    if len(df) < 5000:
        return {"status": "insufficient_after_features", "rows": len(df)}

    feats = fe.get_feature_columns(df)
    X = np.nan_to_num(df[feats].values.astype(np.float32), nan=0.0, posinf=1.0, neginf=-1.0)
    y = np.nan_to_num(df["target"].values.astype(np.float32), nan=0.5)
    means = X.mean(axis=0)
    stds = X.std(axis=0) + 1e-8
    X = np.nan_to_num((X - means) / stds, nan=0.0)

    # Chronological split → sequences
    n = len(X)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)
    seq_len = 10

    def make_seq(Xs, ys):
        Xo, yo = [], []
        for i in range(len(Xs) - seq_len):
            Xo.append(Xs[i:i + seq_len])
            yo.append(ys[i + seq_len - 1])
        if not Xo:
            return np.array([]), np.array([])
        return np.array(Xo, dtype=np.float32), np.array(yo, dtype=np.float32)

    X_tr, y_tr = make_seq(X[:train_end], y[:train_end])
    X_va, y_va = make_seq(X[train_end:val_end], y[train_end:val_end])
    X_te, y_te = make_seq(X[val_end:], y[val_end:])

    if len(X_tr) < 100:
        return {"status": "insufficient_sequences", "seqs": len(X_tr)}

    # Train on GPU
    gc.collect()
    torch.cuda.empty_cache()

    Xt = torch.tensor(X_tr).to(DEVICE)
    yt = torch.tensor(y_tr).unsqueeze(1).to(DEVICE)
    Xv = torch.tensor(X_va).to(DEVICE)
    yv = torch.tensor(y_va).unsqueeze(1).to(DEVICE)
    Xte = torch.tensor(X_te).to(DEVICE)
    yte = torch.tensor(y_te).unsqueeze(1).to(DEVICE)

    model = LSTMPredictor(len(feats), hidden_dim=64, num_layers=2).to(DEVICE)
    opt = torch.optim.Adam(model.parameters(), lr=0.001)
    crit = torch.nn.BCELoss()
    best_val = 0
    best_state = None
    BS = 512

    t0 = time.time()
    for epoch in range(50):
        model.train()
        for i in range(0, len(Xt), BS):
            end = min(i + BS, len(Xt))
            opt.zero_grad()
            loss = crit(model(Xt[i:end]), yt[i:end])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            vp = model(Xv)
            acc = ((vp > 0.5).float().squeeze() == yv.squeeze()).float().mean().item()
            if acc > best_val:
                best_val = acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}
        if (epoch + 1) % 10 == 0:
            print(f"    Epoch {epoch+1}/50 | best_val={best_val:.4f}")

    if best_state:
        model.load_state_dict(best_state)
    model.eval()

    with torch.no_grad():
        tp = model(Xte)
        test_acc = ((tp > 0.5).float().squeeze() == yte.squeeze()).float().mean().item()
        trp = model(Xt)
        train_acc = ((trp > 0.5).float().squeeze() == yt.squeeze()).float().mean().item()

    elapsed = time.time() - t0

    path = MODELS_DIR / "ml_model_real.pt"
    torch.save(model.state_dict(), str(path))
    _save_model_meta(str(path), {
        "type": "real_minute_LSTM",
        "stocks": df["code"].nunique(),
        "train_acc": round(train_acc, 3),
        "test_acc": round(test_acc, 3),
        "rows": len(df),
        "trained_at": str(date.today()),
        "features": len(feats),
    })

    result = {
        "status": "trained",
        "type": "real_minute_LSTM",
        "rows": len(df),
        "stocks": df["code"].nunique(),
        "train_acc": round(train_acc, 3),
        "test_acc": round(test_acc, 3),
    }
    print(f"\n  {'=' * 56}")
    print(f"  Real LSTM: train={train_acc:.3f} test={test_acc:.3f}")
    print(f"  Rows: {len(df):,} | Stocks: {df['code'].nunique()} | Time: {elapsed:.0f}s")
    print(f"  Saved: {path}")
    return result


# ═══════════════════════════════════════════════════════════════
# Model 3: Minute LSTM — 5-min bar sequences
# ═══════════════════════════════════════════════════════════════

def train_minute_model():
    """Train LSTM on 5-min bar sequences."""
    print("\n" + "=" * 60)
    print("  MODEL 3/3: Minute LSTM (5-min sequences)")
    print("=" * 60)

    import sqlite3

    db_path = str(get_data_dir() / "minute_bars.db")
    if not os.path.exists(db_path):
        return {"status": "no_data"}

    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT COUNT(*) FROM minute_bars")
    total = cur.fetchone()[0]

    if total < 100000:
        conn.close()
        return {"status": "insufficient_data", "bars": total}

    # Fetch 5-min bars for top symbols
    print(f"  Loading {total:,} minute bars...")
    # Get top symbols by bar count
    cur = conn.execute("""
        SELECT code, COUNT(*) as cnt
        FROM minute_bars
        GROUP BY code
        ORDER BY cnt DESC
        LIMIT 200
    """)
    top_codes = [r[0] for r in cur.fetchall()]

    df = pd.read_sql_query(f"""
        SELECT code,
               substr(timestamp, 1, 10) as day,
               cast(substr(timestamp, 12, 2) as integer)*60 + cast(substr(timestamp, 15, 2) as integer) as minute_of_day,
               open, high, low, close, volume, amount
        FROM minute_bars
        WHERE code IN ({','.join('?' for _ in top_codes)})
        ORDER BY code, day, minute_of_day
    """, conn, params=top_codes)
    conn.close()

    print(f"  Loaded {len(df):,} rows from {len(top_codes)} stocks")

    for col in ["open", "high", "low", "close", "volume", "amount"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close"])

    # Group into 5-min bars
    df["minute_bin"] = (df["minute_of_day"] // 5) * 5
    df_5min = df.groupby(["code", "day", "minute_bin"]).agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
        amount=("amount", "sum"),
    ).reset_index()
    df = df_5min.sort_values(["code", "day", "minute_bin"])

    # Feature engineering
    df["return_1"] = df.groupby("code")["close"].pct_change()
    df["return_5"] = df.groupby("code")["close"].pct_change(5)
    vol_ma = df.groupby("code")["volume"].transform(lambda x: x.rolling(20, min_periods=1).mean())
    df["vol_ratio"] = df["volume"] / (vol_ma + 1)
    df["target"] = (df.groupby("code")["close"].shift(-1) > df["close"]).astype(float)

    # Medium-term context (5/10 day — works with ~27 days of data)
    bars_per_day = 48  # 240 min / 5
    df["ret_5d"] = df.groupby("code")["close"].transform(
        lambda x: x.pct_change(5 * bars_per_day))
    df["ret_10d"] = df.groupby("code")["close"].transform(
        lambda x: x.pct_change(10 * bars_per_day))
    df["vol_5d"] = df.groupby("code")["return_1"].transform(
        lambda x: x.rolling(5 * bars_per_day, min_periods=1).std())
    df = df.dropna()

    if len(df) < 5000:
        return {"status": "insufficient_data", "rows": len(df)}

    feats = ["open", "high", "low", "close", "volume", "return_1", "return_5",
             "vol_ratio", "ret_5d", "ret_10d", "vol_5d"]
    X_all = df[feats].values.astype(np.float32)
    y_all = df["target"].values.astype(np.float32)

    means = X_all.mean(axis=0)
    stds = X_all.std(axis=0) + 1e-8
    X_all = (X_all - means) / stds

    n = len(X_all)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)
    seq_len = 20

    def make_seqs(X, y):
        Xs, ys = [], []
        for i in range(len(X) - seq_len):
            Xs.append(X[i:i + seq_len])
            ys.append(y[i + seq_len - 1])
        return np.array(Xs), np.array(ys)

    X_tr, y_tr = make_seqs(X_all[:train_end], y_all[:train_end])
    X_va, y_va = make_seqs(X_all[train_end:val_end], y_all[train_end:val_end])
    X_te, y_te = make_seqs(X_all[val_end:], y_all[val_end:])

    if len(X_tr) < 100:
        return {"status": "insufficient_sequences"}

    gc.collect()
    torch.cuda.empty_cache()

    Xt = torch.tensor(X_tr).to(DEVICE)
    yt = torch.tensor(y_tr).unsqueeze(1).to(DEVICE)
    Xv = torch.tensor(X_va).to(DEVICE)
    yv = torch.tensor(y_va).unsqueeze(1).to(DEVICE)
    Xte = torch.tensor(X_te).to(DEVICE)
    yte = torch.tensor(y_te).unsqueeze(1).to(DEVICE)

    model = LSTMPredictor(len(feats), hidden_dim=64, num_layers=2).to(DEVICE)
    opt = torch.optim.Adam(model.parameters(), lr=0.001)
    crit = torch.nn.BCELoss()
    best_val = 0
    best_state = None
    BS = 512

    t0 = time.time()
    for epoch in range(50):
        model.train()
        for i in range(0, len(Xt), BS):
            end = min(i + BS, len(Xt))
            opt.zero_grad()
            loss = crit(model(Xt[i:end]), yt[i:end])
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            vp = model(Xv)
            acc = ((vp > 0.5).float().squeeze() == yv.squeeze()).float().mean().item()
            if acc > best_val:
                best_val = acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}
        if (epoch + 1) % 10 == 0:
            print(f"    Epoch {epoch+1}/50 | best_val={best_val:.4f}")

    if best_state:
        model.load_state_dict(best_state)
    model.eval()

    with torch.no_grad():
        tp = model(Xte)
        test_acc = ((tp > 0.5).float().squeeze() == yte.squeeze()).float().mean().item()
        trp = model(Xt)
        train_acc = ((trp > 0.5).float().squeeze() == yt.squeeze()).float().mean().item()

    elapsed = time.time() - t0

    path = MODELS_DIR / "ml_model_minute.pt"
    torch.save(model.state_dict(), str(path))
    _save_model_meta(str(path), {
        "type": "minute_LSTM",
        "train_acc": round(train_acc, 3),
        "test_acc": round(test_acc, 3),
        "rows": len(df),
        "stocks": len(top_codes),
        "features": len(feats),
        "seq_len": seq_len,
        "trained_at": str(date.today()),
    })

    result = {
        "status": "trained",
        "type": "minute_LSTM",
        "rows": len(df),
        "stocks": len(top_codes),
        "train_acc": round(train_acc, 3),
        "test_acc": round(test_acc, 3),
    }
    print(f"\n  {'=' * 56}")
    print(f"  Minute LSTM: train={train_acc:.3f} test={test_acc:.3f}")
    print(f"  Rows: {len(df):,} | Stocks: {len(top_codes)} | Time: {elapsed:.0f}s")
    print(f"  Saved: {path}")
    return result


# ═══════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print("  FinAgent ML Training Pipeline")
    print(f"  Device: {DEVICE}")
    print(f"  Models dir: {MODELS_DIR}")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    results = {}

    # 1. Daily model
    results["daily"] = train_daily_model()

    # 2. Real model (minute → daily)
    results["real"] = train_real_model()

    # 3. Minute model
    results["minute"] = train_minute_model()

    # Summary
    print("\n\n" + "=" * 60)
    print("  TRAINING COMPLETE")
    print("=" * 60)
    for name, r in results.items():
        status = r.get("status", "unknown")
        if status == "trained":
            print(f"  [{name:8s}] ✅ train={r.get('train_acc',0):.3f}  test={r.get('test_acc',0):.3f}  ({r.get('rows',0):,} rows)")
        else:
            print(f"  [{name:8s}] ⏭  {status} ({r.get('note', r.get('rows', ''))})")

    # List saved models
    print(f"\n  Saved models in {MODELS_DIR}:")
    for f in sorted(MODELS_DIR.glob("ml_model_*.pt")):
        size_kb = f.stat().st_size / 1024
        print(f"    {f.name}  ({size_kb:.0f} KB)")

    print("=" * 60)


if __name__ == "__main__":
    main()
