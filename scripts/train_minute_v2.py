#!/usr/bin/env python
"""Minute LSTM v2 — Multi-Head Attention + Multi-Scale Features + Microstructure.

Upgrades over V1 (64.1% test acc):
  1. Multi-Head Attention (4 heads) pooling — capture key timesteps
  2. Multi-scale features: bar, 3-bar(15min), 6-bar(30min), 12-bar(60min)
  3. Microstructure: order-flow proxy, price impact, vol imbalance, bar anatomy
  4. BiLSTM 128×3 → MultiheadAttention → classifier
  5. Cosine annealing + gradient clipping + early stopping

No multi-DF merge — all features computed on 5-min axis.
"""
import sys, os, time, gc, json, sqlite3
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim

from src.utils.config_loader import get_data_dir
from src.utils.logging_config import get_logger, setup_logging

setup_logging(level="INFO")
logger = get_logger(__name__)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
MODELS_DIR = get_data_dir() / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
SEQ_LEN = 20  # 20 bars = 100 minutes of trading

# ═══════════════════════════════════════════════════════════════
# Model: BiLSTM + MultiheadAttention + Classifier
# ═══════════════════════════════════════════════════════════════

class AttentionLSTM(nn.Module):
    """BiLSTM with Multi-Head Attention pooling.

    LSTM(3×128, bidirectional) → MultiheadAttention(4 heads)
    → query-pooled context → MLP(256→128→64→32→1)
    """

    def __init__(self, input_dim: int, hidden_dim: int = 128,
                 num_layers: int = 3, num_heads: int = 4, dropout: float = 0.35):
        super().__init__()
        lstm_out = hidden_dim * 2  # bidirectional

        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers,
                            batch_first=True, bidirectional=True,
                            dropout=dropout if num_layers > 1 else 0.0)

        self.attn = nn.MultiheadAttention(lstm_out, num_heads,
                                          dropout=dropout, batch_first=True)
        self.attn_norm = nn.LayerNorm(lstm_out)

        # Learnable query for attention pooling
        self.query = nn.Parameter(torch.randn(1, 1, lstm_out) * 0.02)

        self.classifier = nn.Sequential(
            nn.Linear(lstm_out, 128), nn.GELU(), nn.Dropout(dropout),
            nn.Linear(128, 64), nn.GELU(), nn.Dropout(dropout * 0.7),
            nn.Linear(64, 32), nn.GELU(),
            nn.Linear(32, 1), nn.Sigmoid(),
        )

    def forward(self, x):
        # x: (batch, seq_len, features)
        out, _ = self.lstm(x)                      # (B, S, 2H)
        attn_out, _ = self.attn(out, out, out)      # self-attention
        attn_out = self.attn_norm(out + attn_out)    # residual + norm

        # Query-based pooling
        q = self.query.expand(x.size(0), -1, -1)    # (B, 1, 2H)
        pooled, _ = self.attn(q, attn_out, attn_out)
        context = pooled.squeeze(1)                  # (B, 2H)

        return self.classifier(context)


# ═══════════════════════════════════════════════════════════════
# Feature Engineering
# ═══════════════════════════════════════════════════════════════

def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build multi-scale + microstructure features on 5-min data.

    Multi-scale (captures 5m/15m/30m/60m context without merging):
      - ret_N: price change over N bars (1/3/6/12/24 bars)
      - ma_N_dist: distance from N-bar moving average
      - vol_N: rolling volatility over N bars

    Microstructure:
      - range_pct, body_pct, upper/lower_shadow — bar anatomy
      - close_loc — buy/sell pressure proxy (0=low, 1=high)
      - amihud — illiquidity = |return|/volume
      - vol_imbalance — up vs down volume ratio
      - ret_autocorr — short-term momentum/reversal signal
    """
    df = df.copy()
    g = df.groupby("code", sort=False)
    c, v = df["close"], df["volume"]

    # ── Multi-scale returns ──
    for n in [1, 3, 6, 12, 24]:
        df[f"ret_{n}"] = g["close"].pct_change(n).fillna(0).clip(-0.15, 0.15)

    # ── Moving average distances ──
    for n in [5, 15, 30]:
        ma = g["close"].transform(lambda x: x.rolling(n, min_periods=1).mean())
        df[f"ma_dist_{n}"] = ((c - ma) / ma.replace(0, np.nan)).fillna(0).clip(-0.1, 0.1)

    # ── Volatility ──
    for n in [5, 15, 30]:
        df[f"vol_{n}"] = g["close"].transform(
            lambda x: x.pct_change().rolling(n, min_periods=1).std()
        ).fillna(0)

    # ── Volume features ──
    vma_20 = g["volume"].transform(lambda x: x.rolling(20, min_periods=1).mean())
    df["vol_ratio"] = (v / (vma_20 + 1)).fillna(1).clip(0, 5)
    vma_60 = g["volume"].transform(lambda x: x.rolling(60, min_periods=1).mean())
    df["vol_ratio_60"] = (v / (vma_60 + 1)).fillna(1).clip(0, 5)

    # ── Bar anatomy (microstructure) ──
    o, h, l = df["open"], df["high"], df["low"]
    bar_range = (h - l).replace(0, np.nan)
    df["range_pct"] = (bar_range / c).fillna(0).clip(0, 0.2)
    df["body_pct"] = (abs(c - o) / c).fillna(0).clip(0, 0.1)
    df["upper_shadow"] = ((h - np.maximum(o, c)) / bar_range).fillna(0.5)
    df["lower_shadow"] = ((np.minimum(o, c) - l) / bar_range).fillna(0.5)
    df["close_loc"] = ((c - l) / bar_range).fillna(0.5)  # 0=at low, 1=at high

    # ── Volume imbalance (up vs down vol) ──
    signed_ret = g["close"].pct_change().fillna(0)
    up_vol = (v * (signed_ret > 0).astype(float)).rolling(10, min_periods=1).sum()
    dn_vol = (v * (signed_ret < 0).astype(float)).rolling(10, min_periods=1).sum()
    df["vol_imbalance"] = ((up_vol - dn_vol) / (up_vol + dn_vol + 1)).fillna(0)

    # ── Amihud illiquidity ──
    df["amihud"] = (abs(signed_ret) / (v * c + 1)).clip(0, 1e-8)

    # ── Return autocorrelation (rolling 10-bar) ──
    df["ret_autocorr"] = g["close"].transform(
        lambda x: x.pct_change().rolling(10, min_periods=3).apply(
            lambda w: w.autocorr() if len(w.dropna()) > 2 else 0, raw=False
        )
    ).fillna(0)

    # ── Target: next bar up? ──
    df["target"] = (g["close"].shift(-1) > c).astype(float)

    return df


# ═══════════════════════════════════════════════════════════════
# Training
# ═══════════════════════════════════════════════════════════════

def train():
    print("=" * 60)
    print("  Minute LSTM v2 — Attention + Multi-Scale + Microstructure")
    print(f"  Device: {DEVICE}  |  Seq len: {SEQ_LEN}")
    print("=" * 60)

    # ── Load ──
    db_path = str(get_data_dir() / "minute_bars.db")
    conn = sqlite3.connect(db_path)
    total_bars = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
    print(f"\n  Loading {total_bars:,} bars for top 400 stocks...")

    top_codes = [r[0] for r in conn.execute(
        "SELECT code FROM minute_bars GROUP BY code ORDER BY COUNT(*) DESC LIMIT 400"
    ).fetchall()]

    placeholders = ",".join("?" * len(top_codes))
    df = pd.read_sql_query(f"""
        SELECT code,
               substr(timestamp,1,10) as day,
               cast(substr(timestamp,12,2) as integer)*60
               + cast(substr(timestamp,15,2) as integer) as minute_of_day,
               open, high, low, close, volume, amount
        FROM minute_bars WHERE code IN ({placeholders})
        ORDER BY code, day, minute_of_day
    """, conn, params=top_codes)
    conn.close()

    # 5-min aggregation
    for col in ["open","high","low","close","volume","amount"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close"])
    df = df[df["close"] > 0]
    df["bar_5m"] = (df["minute_of_day"] // 5) * 5

    df_raw = df.groupby(["code","day","bar_5m"], sort=False).agg(
        open=("open","first"), high=("high","max"), low=("low","min"),
        close=("close","last"), volume=("volume","sum"), amount=("amount","sum")
    ).reset_index()
    df_raw = df_raw.sort_values(["code","day","bar_5m"])

    print(f"  5-min bars: {len(df_raw):,} × {len(top_codes)} stocks")

    # ── Feature engineering ──
    df_feat = build_features(df_raw)
    df_feat = df_feat.dropna()

    exclude = {"code","day","bar_5m","open","high","low","close","volume","amount","target"}
    feat_cols = [c for c in df_feat.columns if c not in exclude]
    print(f"  Features: {len(feat_cols)}")

    # ── To numpy ──
    X = np.nan_to_num(df_feat[feat_cols].values.astype(np.float32),
                      nan=0., posinf=1., neginf=-1.)
    y = np.nan_to_num(df_feat["target"].values.astype(np.float32), nan=0.5)

    means = X.mean(axis=0)
    stds = X.std(axis=0) + 1e-8
    X = (X - means) / stds

    # ── Chronological split → sequences ──
    n = len(X)
    tr_end, va_end = int(n*0.6), int(n*0.8)

    def to_seq(xs, ys):
        Xo, yo = [], []
        for i in range(len(xs)-SEQ_LEN):
            Xo.append(xs[i:i+SEQ_LEN]); yo.append(ys[i+SEQ_LEN-1])
        return (np.array(Xo,dtype=np.float32), np.array(yo,dtype=np.float32)) if Xo else (np.empty(0), np.empty(0))

    X_tr,y_tr = to_seq(X[:tr_end], y[:tr_end])
    X_va,y_va = to_seq(X[tr_end:va_end], y[tr_end:va_end])
    X_te,y_te = to_seq(X[va_end:], y[va_end:])

    print(f"  Train: {len(X_tr):,} seqs | Val: {len(X_va):,} | Test: {len(X_te):,}")

    if len(X_tr) < 500:
        return {"status": "insufficient", "seqs": len(X_tr)}

    # ── Train on GPU ──
    gc.collect(); torch.cuda.empty_cache()

    Xt  = torch.tensor(X_tr).to(DEVICE); yt  = torch.tensor(y_tr).unsqueeze(1).to(DEVICE)
    Xv  = torch.tensor(X_va).to(DEVICE); yv  = torch.tensor(y_va).unsqueeze(1).to(DEVICE)
    Xte = torch.tensor(X_te).to(DEVICE); yte = torch.tensor(y_te).unsqueeze(1).to(DEVICE)

    model = AttentionLSTM(len(feat_cols), 128, 3, 4, 0.35).to(DEVICE)
    params = sum(p.numel() for p in model.parameters())
    print(f"  Params: {params:,}")

    opt = optim.AdamW(model.parameters(), lr=0.001, weight_decay=1e-5)
    sched = optim.lr_scheduler.CosineAnnealingWarmRestarts(opt, T_0=20, T_mult=2)
    crit = nn.BCELoss()
    best_val, best_state, patience, no_imp = 0, None, 15, 0
    B = 128  # Batch size — keep small for laptop GPU (8GB VRAM)

    t0 = time.time()
    for ep in range(80):
        model.train()
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), B):
            idx = perm[i:i+B]
            opt.zero_grad()
            loss = crit(model(Xt[idx]), yt[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        sched.step()

        # Validation in batches (avoid OOM on large validation set)
        model.eval()
        correct, total = 0, 0
        with torch.no_grad():
            for i in range(0, len(Xv), B * 2):
                end = min(i + B * 2, len(Xv))
                vp = model(Xv[i:end])
                correct += ((vp > 0.5).float() == yv[i:end]).float().sum().item()
                total += (end - i)
        acc = correct / total if total > 0 else 0
        if acc > best_val:
            best_val = acc
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            no_imp = 0
        else:
            no_imp += 1

        if (ep+1) % 10 == 0:
            print(f"  Epoch {ep+1:3d}/80 | val={acc:.4f} | best={best_val:.4f} | lr={sched.get_last_lr()[0]:.6f}")

        if no_imp >= patience:
            print(f"  Early stop at epoch {ep+1}")
            break

    model.load_state_dict(best_state)
    model.eval()
    # Test in batches
    correct_test, total_test = 0, 0
    correct_train, total_train = 0, 0
    with torch.no_grad():
        for i in range(0, len(Xte), B * 2):
            end = min(i + B * 2, len(Xte))
            tp = model(Xte[i:end])
            correct_test += ((tp > 0.5).float() == yte[i:end]).float().sum().item()
            total_test += (end - i)
        for i in range(0, min(len(Xt), len(Xte)), B * 2):
            end = min(i + B * 2, min(len(Xt), len(Xte)))
            trp = model(Xt[i:end])
            correct_train += ((trp > 0.5).float() == yt[i:end]).float().sum().item()
            total_train += (end - i)
    test_acc = correct_test / total_test if total_test > 0 else 0
    train_acc = correct_train / total_train if total_train > 0 else 0

    elapsed = time.time() - t0

    # ── Save ──
    # ⛔⛔ 2026-11-05 修【出件路径】（实测，非推想）：本脚本原先写 `ml_model_minute.pt`,
    #   那正是**线上件**的路径 —— 而两者存盘格式**不兼容**：
    #     · 线上件（`src/ml/trainer.py:train_minute_model`）存的是**裸** `model.state_dict()`，
    #       `src/ml/predictor.py:predict_minute` 按裸 state_dict 加载，且固定 **12** 个特征（`MINUTE_FEATS`）；
    #     · 本脚本存的是一个 checkpoint dict（`{"model_state_dict":…, "input_dim":…}`），
    #       特征数是 `len(feat_cols)`（≠ 12）。
    #   ⇒ 一旦有人跑本脚本，线上 `load_state_dict` 会失败 ⇒ `minute_ready=False`
    #     ⇒ `predict_minute` **静默返回 None**，分钟信号整条消失。
    #   ⚠ 它至今没出事，只是因为**没有人跑过它** —— 那是被「默认值」挡着的隐患（准则 20）。
    #   ✅ 改：出件改走 v3 专用路径，⛔ 永不碰线上件。v3 的设计见
    #      `docs/research/minute-model-v3-design-20261105.md`。
    path = MODELS_DIR / "ml_model_minute_v3.pt"
    # ⭐ 不变式（⛔ 不是注释，是断言）：上面那行被谁改回去，这里当场炸，而不是静默覆盖线上件。
    assert path.name != "ml_model_minute.pt", (
        "⛔ 禁止覆盖线上分钟模型：存盘格式与本脚本不兼容（裸 state_dict vs checkpoint dict，"
        "且特征数 12 vs len(feat_cols)）—— 覆盖后 predict_minute 会静默返回 None")
    torch.save({
        "model_state_dict": model.state_dict(),
        "input_dim": len(feat_cols),
        "hidden_dim": 128, "num_layers": 3, "num_heads": 4,
        "feature_cols": feat_cols,
        "feature_means": means.tolist(),
        "feature_stds": stds.tolist(),
        "seq_len": SEQ_LEN,
    }, str(path))

    meta = {
        "type": "minute_LSTM_v2",
        "architecture": "BiLSTM(128×3)+MultiheadAttention(4h)+MultiScale+Microstructure",
        "train_acc": round(train_acc,4), "val_acc": round(best_val,4),
        "test_acc": round(test_acc,4), "features": len(feat_cols),
        "params": params, "seqs_train": len(X_tr), "seqs_test": len(X_te),
        "trained_at": str(date.today()),
    }
    json.dump(meta, open(str(path).replace(".pt",".meta.json"), "w"), indent=2)

    print(f"\n  {'='*56}")
    print(f"  V2: train={train_acc:.4f}  val={best_val:.4f}  test={test_acc:.4f}")
    print(f"  Baseline V1: 0.641  |  Δ: {test_acc-0.641:+.1%}")
    print(f"  Features:{len(feat_cols)}  Params:{params:,}  Time:{elapsed:.0f}s")
    print(f"  Saved: {path}")
    print("="*60)
    return {"status":"trained","train_acc":train_acc,"val_acc":best_val,"test_acc":test_acc}


if __name__ == "__main__":
    train()
