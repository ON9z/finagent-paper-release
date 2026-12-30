"""Multi-factor stock screener for A-share market.

Filters stocks based on configurable criteria:
- Valuation: PE, PB, PS, dividend yield
- Quality: ROE, revenue growth, debt ratio
- Technical: price vs MA, volume, momentum
- Market: market cap, turnover, industry
"""

from typing import Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def screen_stocks(
    stock_data: pd.DataFrame,
    filters: Optional[dict] = None,
    sort_by: str = "composite_score",
    top_n: int = 20,
) -> pd.DataFrame:
    """Screen stocks using multi-factor filters.

    Args:
        stock_data: DataFrame with columns:
            code, name, market, industry_sw_l1,
            close, change_pct, volume, turnover,
            pe_ttm, pb, total_mv, circ_mv,
            (and optional technical columns: sma_20, sma_60, rsi_14, etc.)
        filters: Dict of filter conditions. If None, uses defaults.
        sort_by: Column to sort by.
        top_n: Return top N results.

    Returns:
        Filtered and ranked DataFrame.
    """
    if stock_data.empty:
        return pd.DataFrame()

    df = stock_data.copy()

    # Default filters
    if filters is None:
        filters = {
            "exclude_st": True,
            "min_market_cap": 50,        # 最小50亿市值
            "min_turnover": 0.5,         # 最小换手率0.5%
            "max_pe": 100,               # 最大PE 100
            "min_pe": 0,                 # PE必须为正（盈利公司）
            "min_volume_amount": 5000,   # 最小成交额5000万
        }

    # Apply filters
    mask = pd.Series(True, index=df.index)

    # Exclude ST stocks
    if filters.get("exclude_st") and "is_st" in df.columns:
        mask &= (df["is_st"] == 0)

    # Market cap filter: total_mv 单位「万元」; 筛选值以「亿」表达 → ×1e4 (50亿=500000万元)。
    # 修复: 原直接比较 total_mv>=50, 把「亿」当「万元」用, 量纲差 1e4(50万元≈无门槛)。
    if "min_market_cap" in filters and "total_mv" in df.columns:
        mask &= (df["total_mv"] >= filters["min_market_cap"] * 1e4)
    # max_market_cap 原从未读取(small_cap 预设里写死 200 却从不生效), 现补上。
    if "max_market_cap" in filters and "total_mv" in df.columns:
        mask &= (df["total_mv"] <= filters["max_market_cap"] * 1e4)

    # Turnover filter: turnover 单位「分数」(0.03=3%); 筛选值以「%」表达 → ×0.01。
    # 修复: 原直接比较 turnover>=0.5(分数)=50%换手, 量纲差 100 倍(几乎筛掉全部)。
    if "min_turnover" in filters and "turnover" in df.columns:
        mask &= (df["turnover"] >= filters["min_turnover"] * 0.01)

    # PE filter
    if "max_pe" in filters and "pe_ttm" in df.columns:
        mask &= (df["pe_ttm"] <= filters["max_pe"])
    if "min_pe" in filters and "pe_ttm" in df.columns:
        mask &= (df["pe_ttm"] >= filters["min_pe"])

    # PB filter
    if "max_pb" in filters and "pb" in df.columns:
        mask &= (df["pb"] <= filters["max_pb"])

    # Volume amount filter: amount 单位「元」; 筛选值以「万」表达 → ×1e4 (5000万=5e7元)。
    # 修复: 原直接比较 amount>=5000(元)≈无门槛, 量纲差 1e4。
    if "min_volume_amount" in filters and "amount" in df.columns:
        mask &= (df["amount"] >= filters["min_volume_amount"] * 1e4)

    # Industry filter
    if "industries" in filters and "industry_sw_l1" in df.columns:
        industries = filters["industries"]
        if isinstance(industries, str):
            industries = [industries]
        mask &= (df["industry_sw_l1"].isin(industries))

    # Market filter
    if "markets" in filters and "market" in df.columns:
        markets = filters["markets"]
        if isinstance(markets, str):
            markets = [markets]
        mask &= (df["market"].isin(markets))

    # Price above MA20
    if filters.get("above_ma20") and "sma_20" in df.columns:
        mask &= (df["close"] > df["sma_20"])

    # Price above MA60
    if filters.get("above_ma60") and "sma_60" in df.columns:
        mask &= (df["close"] > df["sma_60"])

    # RSI range
    if "rsi_min" in filters and "rsi_14" in df.columns:
        mask &= (df["rsi_14"] >= filters["rsi_min"])
    if "rsi_max" in filters and "rsi_14" in df.columns:
        mask &= (df["rsi_14"] <= filters["rsi_max"])

    df = df[mask].copy()

    if df.empty:
        return df

    # Compute composite score
    df["composite_score"] = _compute_composite_score(df, filters)

    # Sort and limit
    df = df.sort_values(sort_by, ascending=False).head(top_n)

    return df


def _rank_neutral(s: pd.Series, ascending: bool = True) -> pd.Series:
    """百分位 rank，**缺失值取中性 0.5**（而非 NaN 或 0）。

    为什么要中性填充（#96 的第二半）:
      ① 填 0/NaN 都错。`NaN` 会让 `score += NaN` 把整行 `composite_score` 变 NaN ⇒
         `sort_values` 把它排到最后 ⇒ **等价于静默剔除**。但 `momentum` 预设根本
         **没有** pe/pb 闸 —— 在这些预设里把「PE 未知」当负分是**引入了不存在的判据**。
      ② 打分是**启发式排序**，不是事实陈述 ⇒ 「未知」的诚实表达是「不偏不倚」(0.5)。
         事实层的「未知」仍是 NaN（见 `screen_stocks` 的过滤：NaN 比较恒 False ⇒ 保守剔除）。
      ⇒ 判据：**事实层不伪造，打分层取中性。**
    """
    return s.rank(pct=True, ascending=ascending).fillna(0.5)


# ═══ 因子方向表 —— **方向类缺陷的唯一事实源** ═══════════════════════════════
# 为什么单独抽出来：**方向是因子的性质**（低 PE = 便宜 = 好），与「哪个预设」无关；
# **权重才是预设的选择**。两者混在一起写，就会出现 2026-09-19 那类自相矛盾
# （注释写 `lower is better` 而代码写 `ascending=True`，两处独立文档都写对、
#  代码写反 ⇒ 实测 value 预设 top20 平均 PE=18.28，而 max_pe 闸就是 20）。
#
# 值 = 传给 pandas `rank(pct=True, ascending=...)` 的实参。**pandas 语义实测**：
#     ascending=True  → 把 1.0 给**最大值**（越大越好）
#     ascending=False → 把 1.0 给**最小值**（越小越好）
# ⚠ 别凭直觉写这一列；改任何一行前先跑 tests/...::test_value_preset_prefers_lower_pe。
_FACTOR_ASCENDING: dict[str, bool] = {
    "pe_ttm":     False,   # 低 = 便宜 = 好（value 方向）
    "pb":         False,   # 低 = 便宜 = 好
    "change_pct": True,    # 高 = 动量强
    "turnover":   True,    # 高 = 可交易性好
    "amount":     True,    # 高 = 可交易性好
    "rsi_14":     False,   # 低 = 越超卖（**仅 `oversold_bounce` 走 rank 时用**；
                           #   momentum/high_quality 走 "rsi_sweet"，不查这一行）
}

# ═══ 预设权重表：`(权重, 计分方式)` ═════════════════════════════════════════
# 计分方式只有两种：
#   "rank"      —— 按 `_FACTOR_ASCENDING` 的秩（**方向不在这里重复写**）
#   "rsi_sweet" —— RSI ≈ 55 最优（趋势健康），不是秩
#
# ⚠ 每个预设的权重必须**和为 1.0**（有测试守着）。
# ⚠ 只给「该预设真的筛、真的在意」的因子权重。**旧版对 5 个预设用同一组常量**，
#   于是 momentum / oversold_bounce / small_cap **明明没设 pe/pb 闸，
#   却有 40% 的分数来自 pe(.25)+pb(.15)** —— 一个「动量」筛选器四成权重在考便不便宜。
_PRESET_WEIGHTS: dict[str, dict[str, tuple[float, str]]] = {
    "momentum": {
        "change_pct": (0.45, "rank"),
        "turnover":   (0.15, "rank"),
        "amount":     (0.15, "rank"),
        "rsi_14":     (0.25, "rsi_sweet"),   # 趋势健康（不是「越低越好」）
    },
    "value": {
        "pe_ttm":     (0.40, "rank"),
        "pb":         (0.25, "rank"),
        "change_pct": (0.15, "rank"),
        "turnover":   (0.10, "rank"),
        "amount":     (0.10, "rank"),
    },
    "oversold_bounce": {
        # ⚠ 这里必须是 "rank"（越低越好），**不能**是 "rsi_sweet"：
        #   闸是 `rsi_max: 35`，而 sweet 公式 `1-|rsi-55|/55` 在 [0,35] 区间内
        #   **给 rsi=35 最高分** ⇒ 一个叫「超卖反弹」的预设会把**最不超卖**的排第一。
        "rsi_14":     (0.45, "rank"),
        "turnover":   (0.20, "rank"),
        "amount":     (0.20, "rank"),
        "change_pct": (0.15, "rank"),
    },
    "high_quality": {
        "pe_ttm":     (0.25, "rank"),
        "pb":         (0.15, "rank"),
        "change_pct": (0.20, "rank"),
        "rsi_14":     (0.20, "rsi_sweet"),
        "turnover":   (0.10, "rank"),
        "amount":     (0.10, "rank"),
    },
    "small_cap": {
        "pe_ttm":     (0.20, "rank"),
        "pb":         (0.10, "rank"),
        "change_pct": (0.20, "rank"),
        "turnover":   (0.25, "rank"),
        "amount":     (0.25, "rank"),
    },
}

# 调用方自带的 `filters` 字典（非 5 个内置预设）没有得到「预设意图」⇒ 用这组中性权重。
# 数值沿用旧版的常量，以免静默改变自定义调用方的行为。
_DEFAULT_WEIGHTS: dict[str, tuple[float, str]] = {
    "pe_ttm":     (0.25, "rank"),
    "pb":         (0.15, "rank"),
    "change_pct": (0.25, "rank"),
    "turnover":   (0.10, "rank"),
    "amount":     (0.10, "rank"),
    "rsi_14":     (0.15, "rsi_sweet"),
}


def _compute_composite_score(df: pd.DataFrame, filters: dict) -> pd.Series:
    """按**该预设自己的**权重表算综合分（`filters["weights"]`；无则用 `_DEFAULT_WEIGHTS`）。

    与旧版的三个区别：
      ① 权重随预设走，不再对 5 个预设用同一组常量；
      ② 方向统一取自 `_FACTOR_ASCENDING`，不再在每个分支各写一遍 `ascending=`；
      ③ 分**按实际可用因子重归一化** ⇒ `composite_score` 回到 [0,1] 量纲。

    ⚠ ③ 的准确作用：**它不改变排序** —— `used`（权重和）只取决于「哪些列存在」，
      对每一行都是同一个常数，除以它是单调变换。它修的是**量纲**：
      缺列的预设此前最高分只有 ~0.75，而 CLI 会把 `Score` **打印给用户看**
      （`analyze_commands.py:239`）⇒ 不同预设的分数不可比。排序不受影响这件事
      必须说清楚，免得后人以为它是正确性修复。
    """
    spec = filters.get("weights") or _DEFAULT_WEIGHTS
    score = pd.Series(0.0, index=df.index)
    used = 0.0
    for col, (w, kind) in spec.items():
        if col not in df.columns:
            continue                      # 该因子缺席：不静默塞 0，交给重归一化
        if kind == "rsi_sweet":
            rsi = df[col]
            term = (1.0 - (rsi.fillna(50) - 55).abs() / 55).clip(0, 1)
        else:
            asc = _FACTOR_ASCENDING.get(col)
            if asc is None:
                # 宁可响亮失败，也不猜一个方向 —— 猜错就是 09-19 那类 bug
                raise KeyError(f"因子 {col!r} 未在 _FACTOR_ASCENDING 登记方向")
            term = _rank_neutral(df[col], ascending=asc)
        score += term * w
        used += w
    if used > 0:
        score = score / used
    return score


# Pre-built screener configurations
# ⚠ 每个预设**必须**带 `weights`（`_PRESET_WEIGHTS` 里同名那份）—— 否则会静默落到
#   `_DEFAULT_WEIGHTS`，即「动量预设用一组跟它无关的权重」。
#   有测试守着：test_every_preset_declares_its_own_weights。
SCREENER_PRESETS = {
    "momentum": {
        "weights": _PRESET_WEIGHTS["momentum"],
        "exclude_st": True,
        "min_market_cap": 100,
        "min_turnover": 1.0,
        "above_ma20": True,
        "rsi_min": 50,
        "sort_by": "composite_score",
    },
    "value": {
        "weights": _PRESET_WEIGHTS["value"],
        "exclude_st": True,
        "max_pe": 20,
        "min_pe": 1,
        "max_pb": 3,
        "min_market_cap": 50,
        "min_turnover": 0.3,
        "sort_by": "composite_score",
    },
    "oversold_bounce": {
        "weights": _PRESET_WEIGHTS["oversold_bounce"],
        "exclude_st": True,
        "rsi_max": 35,
        "min_turnover": 0.5,
        "min_market_cap": 30,
        "sort_by": "composite_score",
    },
    "high_quality": {
        "weights": _PRESET_WEIGHTS["high_quality"],
        "exclude_st": True,
        "max_pe": 30,
        "min_pe": 5,
        "max_pb": 5,
        "min_market_cap": 200,
        "min_turnover": 0.5,
        "above_ma60": True,
        "sort_by": "composite_score",
    },
    "small_cap": {
        "weights": _PRESET_WEIGHTS["small_cap"],
        "exclude_st": True,
        "min_market_cap": 20,
        "max_market_cap": 200,
        "min_turnover": 2.0,
        "sort_by": "composite_score",
    },
}
