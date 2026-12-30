"""ML 评估标准化 —— 解决「裸准确率在标签不均衡下骗人」的问题。

背景(2026-08-28 实锤): 两个模型都是 ~零真实方向技能。
  - 日线 test 0.510 vs 基线(永远猜多数类) 0.509 → edge +0.001 ≈ 掷硬币。
  - 分钟 test 0.588 vs 基线 0.588 → edge 0.000, MCC=0.0151≈0。
    分钟模型其实是「永远猜跌」的退化分类器(预测下跌 99.51%), 因为测试期是下跌市
    (58.81% 的 bar 是下跌), 一个哑分类器光靠「永远猜跌」就能拿 58.8%。

教训: 裸准确率把「标签不均衡 + 永远猜多数类」误报成「有预测力」。任何一次重训,
都必须同时报告基线、edge(超基线)、平衡准确率、MCC、AUC 五个数, 缺一不可。

用法:
    from src.ml.evaluation import baseline_accuracy, balanced_metrics
    m = balanced_metrics(y_true, y_prob)
    # m == {acc, baseline, edge, balanced_acc, mcc, auc, n}
"""
from __future__ import annotations

import numpy as np


def baseline_accuracy(y) -> float:
    """多数类占比 = 「永远猜多数类」分类器的准确率。

    标签越不均衡, 这个数越高(下跌市里「永远猜跌」就能拿 58.8%)。
    一个模型至少要显著超过这个数, 才算有真实方向技能。
    """
    y = np.asarray(y).ravel()
    if len(y) == 0:
        return 0.0
    y = (y > 0.5).astype(int) if y.dtype != bool else y.astype(int)
    p1 = float(np.mean(y == 1))
    return round(max(p1, 1.0 - p1), 4)


def _balanced_accuracy(y_true, y_pred) -> float:
    """(敏感度 + 特异度) / 2, 对类不均衡稳健。0.5=随机。"""
    tp = np.sum((y_true == 1) & (y_pred == 1))
    tn = np.sum((y_true == 0) & (y_pred == 0))
    p = np.sum(y_true == 1)
    n = np.sum(y_true == 0)
    sens = tp / p if p > 0 else 0.0
    spec = tn / n if n > 0 else 0.0
    return float((sens + spec) / 2.0)


def _mcc(y_true, y_pred) -> float:
    """Matthews 相关系数, [-1,1], 0=随机, 对类不均衡稳健。"""
    tp = float(np.sum((y_true == 1) & (y_pred == 1)))
    tn = float(np.sum((y_true == 0) & (y_pred == 0)))
    fp = float(np.sum((y_true == 0) & (y_pred == 1)))
    fn = float(np.sum((y_true == 1) & (y_pred == 0)))
    denom = ((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)) ** 0.5
    if denom == 0:
        return 0.0
    return float((tp * tn - fp * fn) / denom)


def _roc_auc(y_true, y_prob) -> float:
    """ROC-AUC, 0.5=随机。只依赖排序, 与阈值无关。"""
    try:
        from sklearn.metrics import roc_auc_score
        if len(np.unique(y_true)) < 2:
            return 0.5
        return float(roc_auc_score(y_true, y_prob))
    except Exception:
        return 0.5


def balanced_metrics(y_true, y_prob) -> dict:
    """一次返回所有诚实指标。

    Args:
        y_true: 真实标签 (0/1 或 bool), shape (n,)
        y_prob: 模型输出的 P(class=1) 连续概率, shape (n,)
    Returns:
        dict: acc(阈值0.5) / baseline(多数类) / edge(acc-baseline) /
              balanced_acc / mcc / auc / n
    """
    y_true = np.asarray(y_true).ravel().astype(int)
    y_prob = np.asarray(y_prob).ravel().astype(float)
    if len(y_true) == 0:
        return {"acc": 0.0, "baseline": 0.0, "edge": 0.0,
                "balanced_acc": 0.5, "mcc": 0.0, "auc": 0.5, "n": 0}

    y_pred = (y_prob > 0.5).astype(int)
    acc = float(np.mean(y_pred == y_true))
    base = baseline_accuracy(y_true)
    return {
        "acc": round(acc, 4),
        "baseline": round(base, 4),
        "edge": round(acc - base, 4),
        "balanced_acc": round(_balanced_accuracy(y_true, y_pred), 4),
        "mcc": round(_mcc(y_true, y_pred), 4),
        "auc": round(_roc_auc(y_true, y_prob), 4),
        "n": int(len(y_true)),
    }


def fmt(metrics: dict) -> str:
    """把 balanced_metrics 的结果格式化成一行可读字符串, 用于日志/简报。"""
    return (f"acc={metrics['acc']:.3f} 基线={metrics['baseline']:.3f} "
            f"edge={metrics['edge']:+.3f} 平衡={metrics['balanced_acc']:.3f} "
            f"MCC={metrics['mcc']:+.3f} AUC={metrics['auc']:.3f} (n={metrics['n']})")
