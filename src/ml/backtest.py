"""ML 模型纸面回测 —— 场景更真实的评估(不只报准确率, 报「能不能赚到钱」)。

背景(2026-08-28): 两个模型裸准确率都被标签不均衡污染(日线0.510/分钟0.588 全是假象,
edge≈0)。裸准确率回答不了「下单能不能赚」。这里用**时序 OOS + 交易成本**做纸面回测:

1. **rank IC**(预测概率 vs 实际收益的秩相关): 直接回答「模型排序有没有信息」。
   IC≈0 = 排序随机 = 无 alpha; IC>0.03 才有交易价值。
2. **分位数收益**(top/bottom 十分位价差): 长多 top / 做空 bottom 的毛收益, 无成本。
3. **top-K 多头组合 PnL**(含 A 股真实成本): 佣金万2.5(最低5元) + 印花税万5(卖出)
   + 滑点万10, T+1(当日买次日才能卖)。对基准(等权全市场)算超额。

约束: 只用「预测日之前」的数据训练(chrono 切分), 无 look-ahead; 用 GBDT(快)做时序 OOS。
评估口径与目标对齐: 目标 = 3日加权超额收益方向(见 compute_target_excess: 权重
0.5/0.3/0.2, 超额 = 个股收益 - 同板块等权收益)。故主指标 IC 用「3日加权超额收益」
(与训练目标严格同口径), 另报 1日/3日原始收益 IC 与 top-K 日度换仓 PnL。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# A 股交易成本(2026 现行): 佣金双边万2.5(最低5元), 印花税卖出万5, 滑点万10/边
COMMISSION_RATE = 0.00025   # 万2.5
STAMP_TAX_RATE = 0.0005     # 万5(卖出)
SLIPPAGE_RATE = 0.0010      # 万10(单边)


def _daily_ic(prob: np.ndarray, ret: np.ndarray, dates: np.ndarray) -> dict:
    """按日算 Spearman 秩相关(IC), 再取均值/IR/胜率。NaN 自动剔除。"""
    prob = np.asarray(prob, dtype=float)
    ret = np.asarray(ret, dtype=float)
    dates = np.asarray(dates)
    valid = np.isfinite(prob) & np.isfinite(ret)
    prob, ret, dates = prob[valid], ret[valid], dates[valid]
    days = np.unique(dates)
    ics = []
    for d in days:
        m = dates == d
        if m.sum() < 20:
            continue
        p, r = prob[m], ret[m]
        if np.std(p) < 1e-12 or np.std(r) < 1e-12:
            continue
        ics.append(np.corrcoef(pd.Series(p).rank(), pd.Series(r).rank())[0, 1])
    ics = np.array([c for c in ics if np.isfinite(c)])
    if len(ics) == 0:
        return {"ic_mean": 0.0, "ic_ir": 0.0, "ic_winrate": 0.0, "n_days": 0}
    return {"ic_mean": round(float(ics.mean()), 5),
            "ic_ir": round(float(ics.mean() / (ics.std() + 1e-12)), 3),
            "ic_winrate": round(float((ics > 0).mean()), 4),
            "n_days": int(len(ics))}


def _quantile_returns(prob: np.ndarray, ret: np.ndarray, dates: np.ndarray, q: int = 5):
    """每日按概率分 q 组, 算各组收益的时序均值。返回 top/bottom 及价差。"""
    prob = np.asarray(prob, dtype=float)
    ret = np.asarray(ret, dtype=float)
    dates = np.asarray(dates)
    valid = np.isfinite(prob) & np.isfinite(ret)
    prob, ret, dates = prob[valid], ret[valid], dates[valid]
    days = np.unique(dates)
    top, bottom = [], []
    for d in days:
        m = dates == d
        if m.sum() < q * 2:
            continue
        p, r = prob[m], ret[m]
        try:
            qidx = pd.qcut(p, q, labels=False, duplicates="drop")
        except Exception:
            continue
        if len(np.unique(qidx)) < 2:
            continue
        top.append(r[qidx == qidx.max()].mean())
        bottom.append(r[qidx == qidx.min()].mean())
    if not top:
        return {"top": 0.0, "bottom": 0.0, "spread": 0.0}
    t, b = float(np.mean(top)), float(np.mean(bottom))
    return {"top": round(t, 5), "bottom": round(b, 5), "spread": round(t - b, 5)}


def _topk_pnl(prob: np.ndarray, ret: np.ndarray, dates: np.ndarray,
              top_k: int = 20) -> dict:
    """每日等权买入预测概率最高的 top_k 只, 拿次日原始收益, 扣成本。

    日度换仓(买入日 t 收盘 → 卖出日 t+1 收盘), 每只股票单边成本 = 双向佣金 + 卖出
    印花税 + 双向滑点, 按「满额换手」上界(悲观)估。对基准 = 等权全市场。
    """
    prob = np.asarray(prob, dtype=float)
    ret = np.asarray(ret, dtype=float)
    dates = np.asarray(dates)
    valid = np.isfinite(prob) & np.isfinite(ret)
    prob, ret, dates = prob[valid], ret[valid], dates[valid]
    days = np.unique(dates)
    day_rets, mkt_rets = [], []
    for d in days:
        m = dates == d
        if m.sum() < top_k:
            continue
        p, r = prob[m], ret[m]
        k = min(top_k, m.sum())
        idx = np.argsort(-p)[:k]
        gross = float(r[idx].mean())
        cost = 2 * COMMISSION_RATE + STAMP_TAX_RATE + 2 * SLIPPAGE_RATE
        day_rets.append(gross - cost)
        mkt_rets.append(float(r.mean()))
    day_rets = np.array(day_rets)
    mkt_rets = np.array(mkt_rets)
    if len(day_rets) == 0:
        return {}
    strat = float(np.prod(1 + day_rets) - 1)
    mkt = float(np.prod(1 + mkt_rets) - 1)
    ann = (1 + strat) ** (252 / len(day_rets)) - 1 if len(day_rets) > 0 else 0.0
    sharpe = float(np.mean(day_rets) / (np.std(day_rets) + 1e-12) * np.sqrt(252))
    cum = np.cumprod(1 + day_rets)
    dd = float(np.min(cum / np.maximum.accumulate(cum) - 1))
    return {"topk_net": round(strat, 4), "topk_ann": round(ann, 4),
            "topk_sharpe": round(sharpe, 3), "topk_maxdd": round(dd, 4),
            "mkt_net": round(mkt, 4), "excess_net": round(strat - mkt, 4),
            "winrate": round(float((day_rets > 0).mean()), 4), "n_days": int(len(day_rets))}


def _realized_returns(df: pd.DataFrame):
    """组内(按 code)算与目标同口径的真实收益, 无 look-ahead(只用未来 close)。

    返回 (d1, d3, excess3):
      d1      = 1日原始收益 close[t+1]/close[t]-1 (日度换仓 PnL 用)
      d3      = 3日持有收益 close[t+3]/close[t]-1 (原始口径)
      excess3 = 3日加权超额收益 (与 compute_target_excess 严格同口径:
                0.5*(c1/c0-1)+0.3*(c2/c0-1)+0.2*(c3/c0-1)
                - [0.5*b1+0.3*b2+0.2*b3], b_h = prod(1+sr[t+1..t+h])-1)
    """
    close = df["close"].values.astype(float)
    sr = df["sector_ret_1d"].values.astype(float)
    g_c = df.groupby("code")["close"]
    g_s = df.groupby("code")["sector_ret_1d"]
    c1 = g_c.shift(-1).values
    c2 = g_c.shift(-2).values
    c3 = g_c.shift(-3).values
    s1 = g_s.shift(-1).values
    s2 = g_s.shift(-2).values
    s3 = g_s.shift(-3).values

    d1 = c1 / close - 1.0
    d3 = c3 / close - 1.0

    b1 = s1
    b2 = (1 + s1) * (1 + s2) - 1.0
    b3 = (1 + s1) * (1 + s2) * (1 + s3) - 1.0
    stock3 = 0.5 * (c1 / close - 1.0) + 0.3 * (c2 / close - 1.0) + 0.2 * (c3 / close - 1.0)
    bench3 = 0.5 * b1 + 0.3 * b2 + 0.2 * b3
    excess3 = stock3 - bench3
    return d1, d3, excess3


def backtest_gbdt(prebuilt: dict = None, top_k: int = 20) -> dict:
    """GBDT 纸面回测(时序 OOS)。

    Args:
        prebuilt: _build_daily_feature_df() 的返回(已含 df/feats); None 则现场构建。
        top_k: 每日多头持仓数。
    Returns:
        dict: 目标同口径 IC(3日加权超额) + 1日/3日原始 IC + 分位数 + top-K PnL。
    """
    from sklearn.ensemble import HistGradientBoostingClassifier
    from src.ml.trainer import TrainingDataPipeline

    pipe = TrainingDataPipeline()
    if prebuilt is None:
        prebuilt = pipe._build_daily_feature_df()
    if prebuilt.get("status") != "ok":
        return prebuilt
    df = prebuilt["df"].copy()
    feats = prebuilt["feats"]

    if "close" not in df.columns or "sector_ret_1d" not in df.columns:
        return {"status": "missing_cols"}

    # 组内 shift 依赖 (code, date) 排序
    df = df.sort_values(["code", "date"]).reset_index(drop=True)
    dates = df["date"].astype(str).values
    _ud = np.unique(dates)
    if len(_ud) < 60:
        return {"status": "insufficient_dates", "dates": int(len(_ud))}
    d_tr = _ud[int(len(_ud) * 0.6)]
    d_va = _ud[int(len(_ud) * 0.8)]

    X = df[feats].values.astype(np.float32)
    y = df["target"].values.astype(int)
    tr = dates < d_tr
    va = (dates >= d_tr) & (dates < d_va)
    te = dates >= d_va

    print(f"回测切分: 训练<{d_tr} | 验证<{d_va} | 测试>={d_va} "
          f"({int(tr.sum())}/{int(va.sum())}/{int(te.sum())} 行)")

    model = HistGradientBoostingClassifier(
        max_iter=250, learning_rate=0.05, max_depth=None,
        min_samples_leaf=50, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.1, random_state=42)
    model.fit(X[tr], y[tr])

    prob_te = model.predict_proba(X[te])[:, 1]
    d_te = dates[te]

    d1, d3, excess3 = _realized_returns(df)
    d1_te, d3_te, ex3_te = d1[te], d3[te], excess3[te]

    out = {
        "status": "ok", "n_test": int(te.sum()), "top_k": top_k,
        # 主指标: 与训练目标严格同口径的 IC / 分位数
        "ic_excess3d": _daily_ic(prob_te, ex3_te, d_te),
        "quantile_excess3d": _quantile_returns(prob_te, ex3_te, d_te),
        # 副指标: 原始收益口径
        "ic_raw_1d": _daily_ic(prob_te, d1_te, d_te),
        "ic_raw_3d": _daily_ic(prob_te, d3_te, d_te),
        "topk_pnl": _topk_pnl(prob_te, d1_te, d_te, top_k),
    }
    return out


if __name__ == "__main__":
    import sys, json
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, r"C:/Users/<USER>\finagent")
    r = backtest_gbdt()
    print(json.dumps(r, ensure_ascii=False, default=str, indent=2))
