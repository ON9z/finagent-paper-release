"""
技术分析模块 (Technical Analysis Module)
==========================================
为A股市场提供纯计算函数，接受pandas DataFrame作为输入，
返回带有指标列的DataFrame。

所有函数都要求输入DataFrame至少包含以下列:
    date, open, high, low, close, volume
"""

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# 辅助函数 / Helper functions
# ---------------------------------------------------------------------------

def _validate_df(df: pd.DataFrame) -> None:
    """验证DataFrame是否包含必需的列。"""
    required = ['date', 'open', 'high', 'low', 'close', 'volume']
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"DataFrame缺少必需的列: {missing}")


def _ema(series: pd.Series, span: int) -> pd.Series:
    """计算指数移动平均 (EMA)。"""
    return series.ewm(span=span, adjust=False).mean()


def _cross_signal(series_a: pd.Series, series_b: pd.Series) -> pd.Series:
    """检测两条曲线的交叉信号。

    Args:
        series_a: 快线
        series_b: 慢线

    Returns:
        pd.Series: 1表示金叉(快线上穿慢线), -1表示死叉(快线下穿慢线), 0表示无交叉
    """
    prev_a, prev_b = series_a.shift(1), series_b.shift(1)
    # 金叉: 之前 a <= b, 现在 a > b
    golden = ((prev_a <= prev_b) & (series_a > series_b)).astype(int)
    # 死叉: 之前 a >= b, 现在 a < b
    death = ((prev_a >= prev_b) & (series_a < series_b)).astype(int) * -1
    return golden + death


def _true_range(df: pd.DataFrame) -> pd.Series:
    """计算真实波幅 (True Range)。

    TR = max(high - low, |high - prev_close|, |low - prev_close|)
    """
    high_low = df['high'] - df['low']
    high_prev_close = (df['high'] - df['close'].shift(1)).abs()
    low_prev_close = (df['low'] - df['close'].shift(1)).abs()
    tr = pd.concat([high_low, high_prev_close, low_prev_close], axis=1).max(axis=1)
    return tr


# ---------------------------------------------------------------------------
# 指标计算函数 / Indicator computation functions
# ---------------------------------------------------------------------------

def compute_sma(df: pd.DataFrame, periods: list[int] = None) -> pd.DataFrame:
    """计算简单移动平均线 (SMA)。

    简单移动平均线是对过去N个交易日的收盘价进行算术平均，
    用于平滑价格数据，识别趋势方向。

    Args:
        df: 输入DataFrame，需包含 'close' 列
        periods: 移动平均周期列表，默认为 [5, 10, 20, 60, 120, 250]

    Returns:
        pd.DataFrame: 原始数据加上 sma_{period} 列
    """
    if periods is None:
        periods = [5, 10, 20, 60, 120, 250]
    _validate_df(df)
    result = df.copy()

    for p in periods:
        result[f'sma_{p}'] = result['close'].rolling(window=p, min_periods=1).mean()

    return result


def compute_ema(df: pd.DataFrame, periods: list[int] = None) -> pd.DataFrame:
    """计算指数移动平均线 (EMA)。

    指数移动平均线给近期价格更高的权重，比SMA对价格变化更敏感。

    Args:
        df: 输入DataFrame，需包含 'close' 列
        periods: 周期列表，默认为 [12, 26]

    Returns:
        pd.DataFrame: 原始数据加上 ema_{period} 列
    """
    if periods is None:
        periods = [12, 26]
    _validate_df(df)
    result = df.copy()

    for p in periods:
        result[f'ema_{p}'] = _ema(result['close'], p)

    return result


def compute_macd(df: pd.DataFrame,
                 fast: int = 12,
                 slow: int = 26,
                 signal: int = 9) -> pd.DataFrame:
    """计算MACD指标 (异同移动平均线)。

    MACD是趋势跟踪动量指标，通过快慢EMA的差值判断趋势方向和强度。

    - DIF = EMA(fast) - EMA(slow)
    - DEA = EMA(DIF, signal)
    - MACD柱 = 2 * (DIF - DEA)
    - macd_golden_cross: DIF上穿DEA(金叉)，看涨信号
    - macd_death_cross: DIF下穿DEA(死叉)，看跌信号

    Args:
        df: 输入DataFrame，需包含 'close' 列
        fast: 快线周期，默认12
        slow: 慢线周期，默认26
        signal: 信号线周期，默认9

    Returns:
        pd.DataFrame: 原始数据加上 dif, dea, macd_histogram,
                      macd_golden_cross, macd_death_cross 列
    """
    _validate_df(df)
    result = df.copy()

    ema_fast = _ema(result['close'], fast)
    ema_slow = _ema(result['close'], slow)

    result['dif'] = ema_fast - ema_slow
    result['dea'] = _ema(result['dif'], signal)
    result['macd_histogram'] = 2 * (result['dif'] - result['dea'])

    # 金叉/死叉
    cross = _cross_signal(result['dif'], result['dea'])
    result['macd_golden_cross'] = (cross == 1).astype(int)
    result['macd_death_cross'] = (cross == -1).astype(int)

    return result


def compute_rsi(df: pd.DataFrame, periods: list[int] = None) -> pd.DataFrame:
    """计算RSI相对强弱指标 (Relative Strength Index)。

    RSI衡量价格变动的速度和幅度，用于识别超买超卖状态。
    计算公式: RSI = 100 - 100 / (1 + RS)
    其中 RS = 平均上涨幅度 / 平均下跌幅度

    - rsi_*_oversold: 超卖区域 (RSI < 30)
    - rsi_*_overbought: 超买区域 (RSI > 70)

    Args:
        df: 输入DataFrame，需包含 'close' 列
        periods: 周期列表，默认为 [6, 14, 24]

    Returns:
        pd.DataFrame: 原始数据加上 rsi_{period}, rsi_{period}_oversold,
                      rsi_{period}_overbought 列
    """
    if periods is None:
        periods = [6, 14, 24]
    _validate_df(df)
    result = df.copy()

    delta = result['close'].diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)

    for p in periods:
        avg_gain = gain.ewm(alpha=1 / p, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / p, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        # 当avg_loss为0且avg_gain>0时，RSI应为100
        rsi = np.where((avg_loss == 0) & (avg_gain > 0), 100.0, rsi)
        # 当avg_gain为0且avg_loss>0时，RSI应为0
        rsi = np.where((avg_gain == 0) & (avg_loss > 0), 0.0, rsi)
        # 当两者都为0时(无变化)，RSI为50
        rsi = np.where((avg_gain == 0) & (avg_loss == 0), 50.0, rsi)

        result[f'rsi_{p}'] = rsi
        result[f'rsi_{p}_oversold'] = (rsi < 30).astype(int)
        result[f'rsi_{p}_overbought'] = (rsi > 70).astype(int)

    return result


def compute_kdj(df: pd.DataFrame,
                n: int = 9,
                k_period: int = 3,
                d_period: int = 3) -> pd.DataFrame:
    """计算KDJ随机指标 (Stochastic Oscillator)。

    KDJ是动量振荡指标，结合了动量、趋势和波动率的概念。

    - RSV = (close - low_n) / (high_n - low_n) * 100
    - K = EMA(RSV, k_period)，其中EMA使用2/(k_period+1)作为alpha
    - D = EMA(K, d_period)
    - J = 3*K - 2*D
    - kdj_golden_cross: K上穿D(金叉)
    - kdj_death_cross: K下穿D(死叉)

    Args:
        df: 输入DataFrame，需包含 high, low, close 列
        n: RSV计算周期，默认9
        k_period: K值平滑周期，默认3
        d_period: D值平滑周期，默认3

    Returns:
        pd.DataFrame: 原始数据加上 k, d, j,
                      kdj_golden_cross, kdj_death_cross 列
    """
    _validate_df(df)
    result = df.copy()

    low_n = result['low'].rolling(window=n, min_periods=1).min()
    high_n = result['high'].rolling(window=n, min_periods=1).max()
    denom = high_n - low_n

    # RSV: 处理分母为0的情况
    rsv = np.where(denom != 0, (result['close'] - low_n) / denom * 100, 50.0)
    rsv = pd.Series(rsv, index=result.index)

    # K, D, J — standard: alpha = 2/(period+1) for EMA smoothing
    k = rsv.ewm(alpha=2.0 / (k_period + 1), adjust=False).mean()
    d = k.ewm(alpha=2.0 / (d_period + 1), adjust=False).mean()
    j = 3 * k - 2 * d

    result['k'] = k
    result['d'] = d
    result['j'] = j

    # 金叉/死叉
    cross = _cross_signal(k, d)
    result['kdj_golden_cross'] = (cross == 1).astype(int)
    result['kdj_death_cross'] = (cross == -1).astype(int)

    return result


def compute_bollinger(df: pd.DataFrame,
                      period: int = 20,
                      std_dev: float = 2.0) -> pd.DataFrame:
    """计算布林带 (Bollinger Bands)。

    布林带由中轨(移动平均线)和上下轨(标准差通道)组成，
    用于衡量价格波动性和识别超买超卖状态。

    - boll_mid: 中轨 = MA(close, period)
    - boll_upper: 上轨 = mid + std_dev * std
    - boll_lower: 下轨 = mid - std_dev * std
    - boll_width: 带宽 = (upper - lower) / mid * 100
    - boll_pct_b: %B指标 = (close - lower) / (upper - lower)

    Args:
        df: 输入DataFrame，需包含 'close' 列
        period: 中轨计算周期，默认20
        std_dev: 标准差倍数，默认2.0

    Returns:
        pd.DataFrame: 原始数据加上 boll_mid, boll_upper, boll_lower,
                      boll_width, boll_pct_b 列
    """
    _validate_df(df)
    result = df.copy()

    mid = result['close'].rolling(window=period, min_periods=1).mean()
    std = result['close'].rolling(window=period, min_periods=1).std()

    upper = mid + std_dev * std
    lower = mid - std_dev * std

    result['boll_mid'] = mid
    result['boll_upper'] = upper
    result['boll_lower'] = lower
    result['boll_width'] = (upper - lower) / mid.replace(0, np.nan) * 100

    # %B 指标: 处理上下轨相等的情况
    denom = upper - lower
    result['boll_pct_b'] = np.where(
        denom != 0,
        (result['close'] - lower) / denom,
        0.5  # 上下轨相等时%B无意义，设为0.5(中轨)
    )

    return result


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """计算平均真实波幅ATR (Average True Range)。

    ATR衡量市场波动性，不指示价格方向。
    通常14日ATR表示过去14个交易日的平均波动范围。

    Args:
        df: 输入DataFrame，需包含 high, low, close 列
        period: 计算周期，默认14

    Returns:
        pd.DataFrame: 原始数据加上 tr, atr_{period} 列
    """
    _validate_df(df)
    result = df.copy()

    result['tr'] = _true_range(result)
    result[f'atr_{period}'] = result['tr'].ewm(alpha=1.0 / period, adjust=False).mean()

    return result


def compute_volume_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """计算成交量指标。

    包含以下指标:

    - volume_ma5: 5日成交量均线
    - volume_ma20: 20日成交量均线
    - volume_ratio: 量比 = volume / volume_ma5 (当日成交量与5日均量之比)
    - obv: 能量潮 (On-Balance Volume)
      - 若收盘价 > 前收盘价，OBV = 前OBV + 当日成交量
      - 若收盘价 < 前收盘价，OBV = 前OBV - 当日成交量
      - 若收盘价 = 前收盘价，OBV = 前OBV
    - mfi: 资金流量指标 (Money Flow Index), period=14
      典型价格 = (high + low + close) / 3
      资金流量 = 典型价格 * 成交量
      正向资金流: 当典型价格 > 前典型价格
      负向资金流: 当典型价格 < 前典型价格
      MFI = 100 - 100 / (1 + 正向资金流总和 / 负向资金流总和)

    Args:
        df: 输入DataFrame，需包含 high, low, close, volume 列

    Returns:
        pd.DataFrame: 原始数据加上 volume_ma5, volume_ma20,
                      volume_ratio, obv, mfi 列
    """
    _validate_df(df)
    result = df.copy()

    # 成交量均线
    result['volume_ma5'] = result['volume'].rolling(window=5, min_periods=1).mean()
    result['volume_ma20'] = result['volume'].rolling(window=20, min_periods=1).mean()

    # 量比: 处理 volume_ma5 为0的情况
    result['volume_ratio'] = np.where(
        result['volume_ma5'] != 0,
        result['volume'] / result['volume_ma5'],
        np.nan
    )

    # OBV (能量潮)
    close_diff = result['close'].diff()
    direction = np.where(
        close_diff > 0, 1,
        np.where(close_diff < 0, -1, 0)
    )
    obv = (direction * result['volume']).cumsum()
    result['obv'] = obv

    # MFI (资金流量指标) period=14
    typical_price = (result['high'] + result['low'] + result['close']) / 3.0
    raw_money_flow = typical_price * result['volume']
    tp_diff = typical_price.diff()

    positive_flow = np.where(tp_diff > 0, raw_money_flow, 0.0)
    negative_flow = np.where(tp_diff < 0, raw_money_flow, 0.0)
    # tp_diff == 0 时两边都不加

    positive_flow = pd.Series(positive_flow, index=result.index)
    negative_flow = pd.Series(negative_flow, index=result.index)

    # 14日滚动求和
    pos_sum = positive_flow.rolling(window=14, min_periods=1).sum()
    neg_sum = negative_flow.rolling(window=14, min_periods=1).sum()

    money_ratio = pos_sum / neg_sum.replace(0, np.nan)
    mfi = 100.0 - (100.0 / (1.0 + money_ratio))

    # 边界情况
    mfi = np.where((neg_sum == 0) & (pos_sum > 0), 100.0, mfi)
    mfi = np.where((pos_sum == 0) & (neg_sum > 0), 0.0, mfi)
    mfi = np.where((pos_sum == 0) & (neg_sum == 0), 50.0, mfi)

    result['mfi'] = mfi

    return result


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """一次性计算所有技术指标。

    包含 SMA, EMA, MACD, RSI, KDJ, 布林带, ATR, 成交量指标。
    只拷贝一次数据，避免各子函数重复拷贝。

    Args:
        df: 输入DataFrame，至少包含 date, open, high, low, close, volume 列

    Returns:
        pd.DataFrame: 原始数据加上所有技术指标列
    """
    _validate_df(df)
    # Single copy — sub-functions modify in place on the returned DataFrame
    result = df.copy()

    # Inline computation to avoid 8 redundant copies from sub-functions
    # (each sub-function would internally call .copy() again)
    close = result['close']

    # SMA
    for p in [5, 10, 20, 60, 120, 250]:
        result[f'sma_{p}'] = close.rolling(window=p, min_periods=1).mean()

    # EMA
    for p in [12, 26]:
        result[f'ema_{p}'] = _ema(close, p)

    # MACD
    ema_fast = _ema(close, 12)
    ema_slow = _ema(close, 26)
    result['dif'] = ema_fast - ema_slow
    result['dea'] = _ema(result['dif'], 9)
    result['macd_histogram'] = 2 * (result['dif'] - result['dea'])
    cross = _cross_signal(result['dif'], result['dea'])
    result['macd_golden_cross'] = (cross == 1).astype(int)
    result['macd_death_cross'] = (cross == -1).astype(int)

    # RSI
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    for p in [6, 14, 24]:
        avg_gain = gain.ewm(alpha=1 / p, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / p, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        rsi = np.where((avg_loss == 0) & (avg_gain > 0), 100.0, rsi)
        rsi = np.where((avg_gain == 0) & (avg_loss > 0), 0.0, rsi)
        rsi = np.where((avg_gain == 0) & (avg_loss == 0), 50.0, rsi)
        result[f'rsi_{p}'] = rsi
        result[f'rsi_{p}_oversold'] = (rsi < 30).astype(int)
        result[f'rsi_{p}_overbought'] = (rsi > 70).astype(int)

    # KDJ
    low_n = result['low'].rolling(window=9, min_periods=1).min()
    high_n = result['high'].rolling(window=9, min_periods=1).max()
    denom = high_n - low_n
    rsv = np.where(denom != 0, (close - low_n) / denom * 100, 50.0)
    rsv = pd.Series(rsv, index=result.index)
    k = rsv.ewm(alpha=2.0 / 4, adjust=False).mean()
    d = k.ewm(alpha=2.0 / 4, adjust=False).mean()
    result['k'] = k; result['d'] = d; result['j'] = 3 * k - 2 * d
    cross = _cross_signal(k, d)
    result['kdj_golden_cross'] = (cross == 1).astype(int)
    result['kdj_death_cross'] = (cross == -1).astype(int)

    # Bollinger
    mid = close.rolling(window=20, min_periods=1).mean()
    std = close.rolling(window=20, min_periods=1).std()
    upper = mid + 2.0 * std
    lower = mid - 2.0 * std
    result['boll_mid'] = mid; result['boll_upper'] = upper; result['boll_lower'] = lower
    result['boll_width'] = (upper - lower) / mid.replace(0, np.nan) * 100
    denom_bb = upper - lower
    result['boll_pct_b'] = np.where(denom_bb != 0, (close - lower) / denom_bb, 0.5)

    # ATR
    result['tr'] = _true_range(result)
    result['atr_14'] = result['tr'].ewm(alpha=1.0 / 14, adjust=False).mean()

    # Volume
    result['volume_ma5'] = result['volume'].rolling(window=5, min_periods=1).mean()
    result['volume_ma20'] = result['volume'].rolling(window=20, min_periods=1).mean()
    result['volume_ratio'] = np.where(result['volume_ma5'] != 0,
                                      result['volume'] / result['volume_ma5'], np.nan)
    close_diff = close.diff()
    direction = np.where(close_diff > 0, 1, np.where(close_diff < 0, -1, 0))
    result['obv'] = (direction * result['volume']).cumsum()
    tp = (result['high'] + result['low'] + close) / 3.0
    rmf = tp * result['volume']
    tp_diff = tp.diff()
    pf = pd.Series(np.where(tp_diff > 0, rmf, 0.0), index=result.index)
    nf = pd.Series(np.where(tp_diff < 0, rmf, 0.0), index=result.index)
    ps = pf.rolling(window=14, min_periods=1).sum()
    ns = nf.rolling(window=14, min_periods=1).sum()
    mr = ps / ns.replace(0, np.nan)
    mfi = 100.0 - (100.0 / (1.0 + mr))
    mfi = np.where((ns == 0) & (ps > 0), 100.0, mfi)
    mfi = np.where((ps == 0) & (ns > 0), 0.0, mfi)
    mfi = np.where((ps == 0) & (ns == 0), 50.0, mfi)
    result['mfi'] = mfi

    return result


# ---------------------------------------------------------------------------
# 汇总与背离检测 / Summary and divergence detection
# ---------------------------------------------------------------------------

def get_indicator_summary(df: pd.DataFrame) -> dict:
    """获取最近一个交易日所有指标的快照值。

    适用于单体股票，取DataFrame最后一行提取指标值。

    Args:
        df: 输入DataFrame（通常已经通过 compute_all_indicators 计算过指标）

    Returns:
        dict: 包含各指标最新值的字典。如果DataFrame为空或无有效数据则返回空字典。
    """
    if df is None or df.empty:
        return {}

    # 最后一行
    latest = df.iloc[-1]

    # Fixed indicator columns (exact matches) + prefix-based matches
    exact_cols = {'dif', 'dea', 'macd_histogram', 'k', 'd', 'j',
                  'tr', 'obv', 'mfi', 'volume_ma5', 'volume_ma20',
                  'volume_ratio', 'boll_mid', 'boll_upper', 'boll_lower',
                  'boll_width', 'boll_pct_b',
                  'macd_golden_cross', 'macd_death_cross',
                  'kdj_golden_cross', 'kdj_death_cross'}
    prefixes = ('sma_', 'ema_', 'rsi_', 'atr_')

    summary = {}
    for col in df.columns:
        if col in exact_cols or col.startswith(prefixes):
            val = latest[col]
            if isinstance(val, (np.integer,)):
                val = int(val)
            elif isinstance(val, (np.floating,)):
                val = None if np.isnan(val) else float(val)
            elif isinstance(val, (bool,)):
                val = bool(val)
            elif hasattr(np, 'bool_') and isinstance(val, np.bool_):
                val = bool(val)
            elif isinstance(val, float):  # Plain Python float with NaN
                import math
                val = None if math.isnan(val) else float(val)
            summary[col] = val

    return summary


def detect_divergence(df: pd.DataFrame,
                      indicator_col: str = 'rsi_14',
                      price_col: str = 'close',
                      lookback: int = 20) -> str:
    """检测价格与指标之间的背离（改进版：基于局部极值点而非粗糙对半切分）。

    背离是趋势反转的重要信号:

    - 底背离 (bullish_divergence):
      价格创更低的低点，但指标在对应位置创更高的低点 → 看涨反转信号

    - 顶背离 (bearish_divergence):
      价格创更高的高点，但指标在对应位置创更低的高点 → 看跌反转信号

    Args:
        df: 输入DataFrame，需包含 price_col 和 indicator_col 列
        indicator_col: 指标列名，默认 'rsi_14'
        price_col: 价格列名，默认 'close'
        lookback: 回溯窗口大小，默认20个交易日

    Returns:
        str: 'bullish_divergence' (底背离),
             'bearish_divergence' (顶背离),
             'none' (无背离)
    """
    if df is None or df.empty or len(df) < lookback:
        return 'none'

    if indicator_col not in df.columns or price_col not in df.columns:
        return 'none'

    recent = df.tail(lookback).copy()
    prices = recent[price_col].values
    indicators = recent[indicator_col].values
    n = len(prices)

    # Find local maxima/minima using simple peak detection
    # (more robust than arbitrary half-half split)
    def find_local_extrema(series, find_max=True):
        extrema = []
        for i in range(2, n - 2):
            if find_max:
                if series[i] >= series[i-1] and series[i] >= series[i-2] and \
                   series[i] >= series[i+1] and series[i] >= series[i+2]:
                    extrema.append((i, series[i]))
            else:
                if series[i] <= series[i-1] and series[i] <= series[i-2] and \
                   series[i] <= series[i+1] and series[i] <= series[i+2]:
                    extrema.append((i, series[i]))
        return extrema

    # Bullish divergence: price makes lower low, indicator makes higher low
    price_lows = find_local_extrema(prices, find_max=False)
    ind_lows = find_local_extrema(indicators, find_max=False)
    if len(price_lows) >= 2 and len(ind_lows) >= 2:
        p1, p2 = price_lows[-2], price_lows[-1]  # Two most recent lows
        i1, i2 = ind_lows[-2], ind_lows[-1]
        if p2[1] < p1[1] and i2[1] > i1[1]:
            return 'bullish_divergence'

    # Bearish divergence: price makes higher high, indicator makes lower high
    price_highs = find_local_extrema(prices, find_max=True)
    ind_highs = find_local_extrema(indicators, find_max=True)
    if len(price_highs) >= 2 and len(ind_highs) >= 2:
        p1, p2 = price_highs[-2], price_highs[-1]
        i1, i2 = ind_highs[-2], ind_highs[-1]
        if p2[1] > p1[1] and i2[1] < i1[1]:
            return 'bearish_divergence'

    return 'none'


# ═══════════════════════════════════════════════════════════════
# Dynamic Stop-Loss & Microstructure (数学引擎升级)
# ═══════════════════════════════════════════════════════════════


def dynamic_stop_loss(high: pd.Series, low: pd.Series, close: pd.Series,
                      period: int = 14, multiplier: float = 1.5) -> float:
    """ATR-based dynamic stop-loss — adapts to volatility.

    Replaces fixed 3% stop with volatility-aware threshold.
    High ATR → wider stop (avoids noise whipsaw).
    Low ATR → tighter stop (protects profits).
    Returns decimal (e.g. 0.045 = 4.5%). Clamped to [1.5%, 8%].
    """
    if len(close) < period:
        return 0.03
    # compute_atr requires date/open/volume — add dummy columns
    n = len(close)
    df = pd.DataFrame({
        'date': pd.date_range('2020-01-01', periods=n, freq='D'),
        'open': close,
        'high': high, 'low': low, 'close': close,
        'volume': [1e6] * n,
    })
    result = compute_atr(df, period)
    atr_val = float(result[f'atr_{period}'].iloc[-1])
    cur = float(close.iloc[-1])
    if cur <= 0 or pd.isna(atr_val):
        return 0.03
    sl = (multiplier * atr_val) / cur
    return max(0.015, min(0.08, sl))


def efficiency_ratio(high: pd.Series, low: pd.Series,
                     close: pd.Series, period: int = 10) -> float:
    """Efficiency Ratio — trend purity. >0.6=trending, <0.3=choppy.

    Used by Hunter to filter fake breakouts: skip trade if ER < 0.3.
    """
    if len(close) < period:
        return 0.5
    direction = abs(float(close.iloc[-1]) - float(close.iloc[-period]))
    volatility = sum(abs(float(close.iloc[-i]) - float(close.iloc[-i-1]))
                     for i in range(1, min(period, len(close)-1)))
    return min(1.0, direction / (volatility + 1e-8))


def opening_deviation(open_today: float, close_yesterday: float,
                      current_price: float) -> dict:
    """Intraday momentum vs overnight gap decomposition.

    'new_energy' > 0 = fresh intraday buying pushing beyond overnight gap.
    """
    if close_yesterday <= 0:
        return {'overnight_gap': 0, 'intraday_momentum': 0, 'new_energy': 0}
    og = (open_today - close_yesterday) / close_yesterday
    im = (current_price - open_today) / open_today if open_today > 0 else 0
    return {
        'overnight_gap': round(og, 4),
        'intraday_momentum': round(im, 4),
        'new_energy': round(im - og, 4),
    }
