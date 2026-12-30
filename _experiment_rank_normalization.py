"""受控 A/B 实验：横截面 rank 归一化能否把日线 GBDT AUC 从 0.496 拉起来。

背景(08-28 定论): GBDT(强模型) 在同特征上 test AUC 0.4957 < 掷硬币, 说明是**特征无信号**
而非模型弱。下一步最可能见效的手段 = 横截面 rank 归一化: 把每个特征转成「当日全市场
分位数」(0~1), 而非原始值, 消除非平稳量纲。金融 ML 处理非平稳数据的标准做法。

为什么 rank 可能见效而 z-score 不行:
  - z-score 用「训练期均值/方差」做全局线性变换, 但特征分布跨 regime 漂移(ret_5d 的
    分布 2024 牛 vs 2026 熊完全不同), 训练期的 mean/std 到测试期就失效。
  - rank 把值映射到「相对全市场的位置」, 只保留横截面排序信息, 天然对 regime 稳健。
    树模型的分裂阈值从「ret_5d > 0.05(绝对值)」变成「ret_5d 排当日前 20%」——相对阈值。

方法(与 train_gbdt_baseline 完全同口径, 只差「特征是否 rank」一个变量):
  - 同一份 _build_daily_feature_df 特征 df(已缓存, 与 GBDT 基线共用)。
  - 同日期的时序切分(60/20/20), 同一 HistGradientBoosting 超参。
  - 三臂: raw(基线) / rank_stock(股票级特征 rank, 日期级特征留原值) / rank_all(全 rank)。
  - rank 按 date 分组(当日收盘全已知, 无未来函数), 逐日自包含, 无跨期泄漏。

不覆盖任何生产模型文件。只读 _build_daily_feature_df + 内存训练 GBDT。
"""
import sys, time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from src.ml.trainer import TrainingDataPipeline
from src.ml.evaluation import balanced_metrics, fmt as _efmt

# 日期级特征(同一交易日全市场所有股票同值, rank 会退化成 0.5 常数)。
# 这类特征是「全局条件」(今天星期几/什么 regime/指数涨跌), 不参与横截面 rank。
DATE_LEVEL_FEATS = {
    "dow", "month",
    "mkt_regime_score", "mkt_is_bull", "mkt_is_bear", "mkt_is_strong",
    "mkt_idx_ret", "mkt_idx_abs_ret",
}


def cross_sectional_rank(df, feats, exclude=None):
    """把每个特征转成「当日全市场分位数」(0~1)。exclude 里的特征保留原值。"""
    out = df.copy()
    exclude = exclude or set()
    to_rank = [f for f in feats if f not in exclude]
    grp = out.groupby("date", sort=False)
    for f in to_rank:
        # rank(pct=True): 1.0=当日最高, 0.0=当日最低。常数特征(如日期级)全 0.5, 无害。
        out[f] = grp[f].rank(pct=True)
    return out


def gbdt_fit_eval(df, feats):
    """同 train_gbdt_baseline 口径: 日期时序切分 + HistGradientBoosting, 返回三集指标。"""
    dates = df["date"].astype(str).values
    _ud = np.unique(dates)
    d_tr = _ud[int(len(_ud) * 0.6)]
    d_va = _ud[int(len(_ud) * 0.8)]

    X = np.nan_to_num(df[feats].values.astype(np.float32),
                      nan=0.0, posinf=1e9, neginf=-1e9)
    y = df["target"].values.astype(int)
    tr = dates < d_tr
    va = (dates >= d_tr) & (dates < d_va)
    te = dates >= d_va

    model = HistGradientBoostingClassifier(
        max_iter=250, learning_rate=0.05, max_depth=None,
        min_samples_leaf=50, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.1, random_state=42)
    model.fit(X[tr], y[tr])

    return {
        "train": balanced_metrics(y[tr], model.predict_proba(X[tr])[:, 1]),
        "val": balanced_metrics(y[va], model.predict_proba(X[va])[:, 1]),
        "test": balanced_metrics(y[te], model.predict_proba(X[te])[:, 1]),
        "d_tr": str(d_tr), "d_va": str(d_va),
        "n_train": int(tr.sum()), "n_test": int(te.sum()),
    }


def main():
    print(f"=== 横截面 rank 归一化 A/B {time.strftime('%H:%M:%S')} ===", flush=True)

    pipe = TrainingDataPipeline()
    _prep = pipe._build_daily_feature_df()
    if _prep.get("status") != "ok":
        print(f"特征构建失败: {_prep}", flush=True)
        return
    df = _prep["df"]
    feats = _prep["feats"]
    print(f"特征 df: {len(df)} 行 / {df['code'].nunique()} 只 / {len(feats)} 特征 "
          f"(日期级 {len(DATE_LEVEL_FEATS & set(feats))} 个不 rank)", flush=True)

    # rank 变换(与切分无关, 逐日自包含, 可先做)
    t0 = time.time()
    df_rank_stock = cross_sectional_rank(df, feats, exclude=DATE_LEVEL_FEATS)
    df_rank_all = cross_sectional_rank(df, feats, exclude=set())
    print(f"rank 变换耗时 {time.time()-t0:.0f}s", flush=True)

    print("\n" + "=" * 70, flush=True)
    for name, d in [("raw(基线)", df),
                    ("rank_stock(股票级rank)", df_rank_stock),
                    ("rank_all(全rank)", df_rank_all)]:
        t1 = time.time()
        r = gbdt_fit_eval(d, feats)
        print(f"[{name}]  test {_efmt(r['test'])}", flush=True)
        print(f"[{name}]  val  {_efmt(r['val'])}  train {_efmt(r['train'])}", flush=True)
        print(f"         切分 train<{r['d_tr']} val<{r['d_va']} test>={r['d_va']} "
              f"(train {r['n_train']}/test {r['n_test']} 行), {time.time()-t1:.0f}s", flush=True)
        print("-" * 70, flush=True)

    print(f"\n=== 完成 {time.strftime('%H:%M:%S')} ===", flush=True)


if __name__ == "__main__":
    main()
