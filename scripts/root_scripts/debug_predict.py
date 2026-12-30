import sys, sqlite3, traceback
import numpy as np
import pandas as pd
sys.path.insert(0, ".")
from src.ml.predictor import MLPredictor
from src.ml.trainer import FeatureEngineer

p = MLPredictor()
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
df = pd.read_sql_query(
    "SELECT date, open, high, low, close, volume, amount "
    "FROM stock_daily WHERE code='600519' ORDER BY date DESC LIMIT 80",
    c,
)
c.close()
df = df.iloc[::-1].reset_index(drop=True)

fe = FeatureEngineer()
df2 = fe.compute_all(df)
feats = fe.get_feature_columns(df2)
print("特征数:", len(feats))
print("特征:", feats)

daily_input = p.daily_model.lstm.weight_ih_l0.shape[1] if p.daily_model else None
print("daily_model input_dim:", daily_input)

X = df2[feats].values[-10:].astype(np.float32)
print("X shape:", X.shape)

try:
    X = np.nan_to_num(X, 0)
    if p._norm_means is not None and p._norm_stds is not None:
        print("用训练归一化")
        means = np.array(p._norm_means[:X.shape[1]], dtype=np.float32)
        stds = np.array(p._norm_stds[:X.shape[1]], dtype=np.float32)
        stds[stds < 1e-8] = 1.0
        X = (X - means) / stds
    else:
        print("用 per-sample 归一化（无训练 stats）")
        X = (X - X.mean()) / (X.std() + 1e-8)
    import torch
    Xt = torch.tensor(X.reshape(1, 10, -1)).to(p.daily_model.lstm.weight_ih_l0.device)
    with torch.no_grad():
        prob = p.daily_model(Xt).item()
    print("predict_daily 结果:", prob)
except Exception:
    traceback.print_exc()
