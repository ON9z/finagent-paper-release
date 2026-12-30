"""横截面 rank 探针(2026-08-29): 目标从「涨跌方向」换成「跑赢当日全市场中位数」。

背景: 日线 ML 三次证伪(GBDT 0.496 / LSTM 0.503 / 分钟=永远猜跌), 绝对方向不可学。
唯一没试的杠杆 = 横截面排序: 不预测「明天涨不涨」, 预测「明天比别人强不强」。
这里用完全相同的特征(复用盘缓存)与日期切分, 只改 label 定义, 隔离「题面」一个变量:

  A. 绝对方向:  target = 1 if 未来3日加权收益 > 0        (原 compute_target, 退化猜跌)
  B. 超额方向:  target = 1 if 个股收益 > 板块收益          (现役 compute_target_excess, AUC 0.52)
  C. 横截面rank: target = 1 if 个股收益 > 当日全市场中位数  (本探针, 平衡label, 天然长多空)

判读: C 的 test AUC 若显著 > 0.50(比如 >0.54) → 排序题面有 signal, 值得转生产;
      若仍 ~0.50 → 特征对「选强」也无信息, 认命转事件驱动。
"""
import sys, time, json
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, ".")
import numpy as np
import pandas as pd

from src.ml import trainer as T
T._ENABLE_VALUATION_FEATURES = False   # 对齐 --val off, 复用盘缓存(快)

from src.ml.trainer import TrainingDataPipeline
pipe = TrainingDataPipeline()

print(f"=== 横截面 rank 探针 {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
_prep = pipe._build_daily_feature_df()
if _prep.get("status") != "ok":
    print("PREP FAIL:", _prep); sys.exit(1)
df = _prep["df"]
feats = _prep["feats"]
print(f"df rows={len(df)} feats={len(feats)}")

# 重算目标: 未来3日加权收益(同 compute_target_excess 口径 0.5/0.3/0.2), 每股内部 shift
df = df.sort_values(["code", "date"]).reset_index(drop=True)
c0 = df["close"]
g = df.groupby("code")["close"]
c1 = g.shift(-1); c2 = g.shift(-2); c3 = g.shift(-3)
fwd = 0.5*(c1/c0 - 1.0) + 0.3*(c2/c0 - 1.0) + 0.2*(c3/c0 - 1.0)
df["_fwd"] = fwd

sub = df[df["_fwd"].notna()].copy()
sub["_med"] = sub.groupby("date")["_fwd"].transform("median")
sub["target_rank"] = (sub["_fwd"] > sub["_med"]).astype(int)
print(f"valid rows={len(sub)} (dropped {len(df)-len(sub)} NaN 末3日)  label平衡度={sub['target_rank'].mean():.3f}")

# 日期切分(与 GBDT 基线同 60/80)
dates = sub["date"].astype(str).values
_ud = np.unique(dates)
d_tr = _ud[int(len(_ud)*0.6)]; d_va = _ud[int(len(_ud)*0.8)]
X = sub[feats].values.astype(np.float32)
y = sub["target_rank"].values.astype(int)
tr = dates < d_tr; va = (dates >= d_tr) & (dates < d_va); te = dates >= d_va
print(f"切分: 训练<{d_tr} | 验证<{d_va} | 测试>={d_va} ({int(tr.sum())}/{int(va.sum())}/{int(te.sum())} 行)")

from sklearn.ensemble import HistGradientBoostingClassifier
model = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.05, max_depth=None,
    min_samples_leaf=50, l2_regularization=1.0, early_stopping=True,
    validation_fraction=0.1, random_state=42)
model.fit(X[tr], y[tr])

from src.ml.evaluation import balanced_metrics, fmt as _efmt
for lbl, msk in [("train", tr), ("val", va), ("test", te)]:
    m = balanced_metrics(y[msk], model.predict_proba(X[msk])[:, 1])
    print(f"  RANK {lbl}: {_efmt(m)}")

try:
    from sklearn.inspection import permutation_importance
    _sub = min(int(va.sum()), 20000)
    _r = permutation_importance(model, X[va][:_sub], y[va][:_sub], n_repeats=5, random_state=42, n_jobs=1)
    imp = sorted(zip(feats, _r.importances_mean), key=lambda t: -t[1])[:15]
    print("  top_importance:", [(f, round(float(i),4)) for f, i in imp])
except Exception as e:
    print("  importance fail:", e)

print("=== DONE ===")
