"""ML Training Pipeline — Step 1: Daily Data + Multi-Factor Model.

Uses PyTorch for a simple but effective neural classifier.
Strict time-series split — no look-ahead bias.
Features: price momentum, volume patterns, volatility, technical indicators.
Target: Next-day direction (up=1, down=0).

Architecture follows the 3-step anti-cheat framework:
1. Strict chronological train/val/test split
2. Rolling window validation
3. OOS (out-of-sample) final evaluation
"""

import math
import os
import time
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# GPU acceleration
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# 资金流真实数据缓存: _attach_real_money_flow 在 compute_all(每股)里被调用 6000+ 次，
# 满量后 money_flow_daily 有 ~80 万行，若每股重读整表会拖垮训练/预测。进程内只读一次。
_MONEY_FLOW_CACHE = None          # pd.DataFrame 或 None(不可用)
_MONEY_FLOW_CACHE_READY = False   # 是否已判定(避免每股重复查 DB)


class MoneyFlowInvariantError(ValueError):
    """`money_flow_daily` 里**确实有这一行**、但它的值是 NULL ⇒ 数据形状坏了。

    ⚠ 与「该股当日**没有** money_flow 行」是**两件事**（后者是正常的结构性 miss，
    照旧填 0.0）。本条只对前者报警。

    ⚠ 为什么用**专用子类**而不是裸 `ValueError`：`_fetch_real_money_flow_values` 里
    还有别的可能抛 `ValueError` 的地方（例如 `merged` 长度与 `df` 不一致时给
    `.index` 赋值），若按 `ValueError` 捕获就会**把它们一起重新抛出**、
    改变那条既有容错路径的行为。⇒ 按**自己的类型**捕获，两件事不互相污染。
    （继承 `ValueError` 是为了让「以为是 ValueError」的调用方也能接住。）
    """

# 板块相对强弱 alpha 因子缓存 (申万一级行业 + 板块每日等权涨跌)。
# compute_all(每股)被调用 6000+ 次, 板块聚合(join stock_daily×stocks, ~130 万行)进程内只算一次。
_SECTOR_CACHE = None              # (industry_map, sector_returns) 或 ({}, {})
_SECTOR_CACHE_READY = False       # 是否已判定(避免每股重复查 DB)
_ENABLE_SECTOR_FEATURES = True    # 板块相对强弱因子开关(默认开; A/B 回测临时关以对比基线)
_ENABLE_EXCESS_TARGET = True      # 日线目标用「超额收益方向」(默认开; 关掉 A/B 对比绝对涨跌)
_ENABLE_VALUATION_FEATURES = True  # 估值价值因子 PE/PB/PS/PCF(默认开; 关掉 A/B 对比基线)

_DAILY_FEATURE_DF_CACHE = None    # _build_daily_feature_df 的进程内缓存(特征工程 ~12.5min, 同进程复用)

# 分钟模型特征列 —— 单一事实源(训练/推理/在线学习三处共用, 顺序固定)。
# 2026-08-28 修: 旧 ret_1m/ret_3m 用 pct_change(84/252) 按「bar 数」算(5min 一天 48bar,
# 84bar≈1.75天/252bar≈5.25天却被标「1月/3月」), 且隐含「每天恰 48bar」假设。换成
# add_minute_daily_context 的日度上下文 ret_1d/ret_5d/ret_20d/vol_20d(见下)。
MINUTE_FEATS = ["open", "high", "low", "close", "volume",
                "return_1", "return_5", "vol_ratio",
                "ret_1d", "ret_5d", "ret_20d", "vol_20d"]


def _load_sector_cache():
    """进程内一次性加载「股票→申万一级行业」映射 + 「板块每日等权平均涨跌」。

    Returns:
        industry_map:  {code_str(6位): industry_name}
        sector_returns: {industry_name: {date_str: avg_change_pct_decimal}}
    用于板块内相对强弱因子 rel_ret_*(个股收益 - 同板块等权平均收益),
    解决「选对板块选错股」(有 beta 无 alpha)。change_pct 为百分数, /100 转小数对齐 ret_*。
    """
    global _SECTOR_CACHE, _SECTOR_CACHE_READY
    if _SECTOR_CACHE_READY:
        return _SECTOR_CACHE
    try:
        import sqlite3
        conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
        industry_map = {r[0].zfill(6): r[1] for r in conn.execute(
            "SELECT code, industry_sw_l1 FROM stocks "
            "WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1 != '待分类'").fetchall()}
        rows = conn.execute(
            "SELECT s.industry_sw_l1, sd.date, AVG(sd.change_pct) "
            "FROM stock_daily sd JOIN stocks s ON s.code = sd.code "
            "WHERE s.industry_sw_l1 IS NOT NULL AND s.industry_sw_l1 != '待分类' "
            "AND sd.change_pct IS NOT NULL "
            "GROUP BY s.industry_sw_l1, sd.date").fetchall()
        conn.close()
        sector_returns = {}
        for ind, d, avg in rows:
            sector_returns.setdefault(ind, {})[str(d)] = (avg or 0.0) / 100.0
        _SECTOR_CACHE = (industry_map, sector_returns)
    except Exception:
        _SECTOR_CACHE = ({}, {})
    _SECTOR_CACHE_READY = True
    return _SECTOR_CACHE


def _save_model_meta(model_path: str, meta: dict) -> None:
    """Save training metadata alongside the model file."""
    import json
    meta_path = model_path.replace(".pt", ".meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def load_model_meta(model_path: str) -> dict:
    """Load training metadata for a saved model. Returns {} if missing."""
    import json
    meta_path = model_path.replace(".pt", ".meta.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}
if DEVICE.type == "cuda":
    logger.info("GPU enabled: %s", torch.cuda.get_device_name(0))
    torch.set_float32_matmul_precision('high')


# ================================================================
# Feature Engineering
# ================================================================

# 基于 IC 评估的 dead 特征剪枝（IC ≈ 0，无预测信息，只会增加噪声）
# 2026-08-14 IC 评估(top50/60天/horizon3): ret_1d IC=0.0002 → 完全无信息
_DEAD_FEATURES = {"ret_1d"}

class FeatureEngineer:
    """Compute multi-factor features from OHLCV data.
    No look-ahead: all features use only data available at that point.
    Uses pandas-native vectorized operations — no Python list building."""

    @staticmethod
    def compute_all(df: pd.DataFrame) -> pd.DataFrame:
        """Compute technical features from OHLCV DataFrame.
        Columns needed: open, high, low, close, volume.
        Returns DataFrame with features added (single copy)."""
        df = df.copy()
        close_s = df["close"]  # Keep as Series for pandas ops
        high_s = df["high"]
        low_s = df["low"]
        volume_s = df["volume"]
        n = len(df)

        # Returns (1-day, 3-day, 5-day, 10-day) — use pct_change, fill leading NaN with 0
        for w in [1, 3, 5, 10]:
            if n > w:
                df[f"ret_{w}d"] = close_s.pct_change(w).fillna(0.0)

        # Moving averages — compute once, reuse
        mas = {}
        for w in [5, 10, 20]:
            if n >= w:
                ma = close_s.rolling(w, min_periods=1).mean()
                mas[w] = ma
                df[f"ma_{w}"] = ma
                df[f"ma_{w}_dist"] = (close_s - ma) / ma.replace(0, np.nan)

        # Volume features
        if n >= 5:
            vol_ma5 = volume_s.rolling(5, min_periods=1).mean()
            df["vol_ratio"] = volume_s / (vol_ma5 + 1)
        if n >= 20:
            df["vol_ma20"] = volume_s.rolling(20, min_periods=1).mean()

        # Volatility (ATR proxy) — pure pandas vectorized
        if n >= 14:
            prev_close = close_s.shift(1)
            tr = pd.concat([
                high_s - low_s,
                (high_s - prev_close).abs(),
                (low_s - prev_close).abs(),
            ], axis=1).max(axis=1)
            df["atr_14"] = tr.rolling(14, min_periods=1).mean()

        # Price position in range — use np.where for proper edge case handling
        if n >= 20:
            h20 = high_s.rolling(20, min_periods=1).max()
            l20 = low_s.rolling(20, min_periods=1).min()
            rng = h20 - l20
            df["price_position"] = np.where(rng > 0, (close_s - l20) / rng, 0.5)

        # Intraday shape — 收盘在当日区间位置 / 跳空 / 振幅 / 实体。
        # 只用当日 OHLC + 昨日 close, 无未来函数; 捕捉盘中形态(收盘强弱、隔夜跳空、
        # 日内波动、K线实体), 是「分钟聚合特征」在日线粒度的廉价替代(全宇宙可算)。
        if n >= 1:
            prev_close = close_s.shift(1)
            hilo = (high_s - low_s).replace(0, np.nan)
            df["close_pos_1d"] = ((close_s - low_s) / hilo).fillna(0.5)
            pc = prev_close.replace(0, np.nan)
            df["gap_pct"] = ((df["open"] - prev_close) / pc).fillna(0.0)
            df["range_pct"] = ((high_s - low_s) / pc).fillna(0.0)
            df["body_pct"] = ((close_s - df["open"]) / pc).fillna(0.0)

        # RSI (14-period) — Wilder's EMA method
        if n >= 14:
            delta = close_s.diff()
            gain = delta.clip(lower=0)
            loss = (-delta).clip(lower=0)
            avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
            avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()
            rs = avg_gain / avg_loss.replace(0, np.nan)
            rsi = 100.0 - (100.0 / (1.0 + rs))
            rsi = np.where((avg_loss == 0) & (avg_gain > 0), 100.0, rsi)
            rsi = np.where((avg_gain == 0) & (avg_loss > 0), 0.0, rsi)
            df["rsi_14"] = np.where((avg_gain == 0) & (avg_loss == 0), 50.0, rsi)

        # Monthly return features — pct_change handles leading NaN naturally
        for months, label in [(1, "ret_1m"), (3, "ret_3m"), (6, "ret_6m")]:
            days = months * 21
            # 总是生成（数据不足时 pct_change 返回 NaN→0），保证训练/预测特征集一致
            df[label] = close_s.pct_change(days).fillna(0.0)

        # Monthly volatility (21-day std of daily returns)
        if n >= 21:
            df["vol_1m"] = close_s.pct_change().rolling(21, min_periods=5).std()

        # Calendar factors (纯日期函数, 训练/推理一致; 捕捉周内/月度季节性)
        if "date" in df.columns:
            _d = pd.to_datetime(df["date"], errors="coerce")
            df["dow"] = _d.dt.dayofweek.astype(float)   # 0=周一 .. 4=周五
            df["month"] = _d.dt.month.astype(float)     # 1..12

        # Market context factors (per-date, joined from market data)
        df = FeatureEngineer._add_market_factors(df)
        # Sector-relative alpha factors (板块内相对强弱, 解决「选对板块选错股」)
        if _ENABLE_SECTOR_FEATURES:
            df = FeatureEngineer._add_sector_factors(df)
        # Money flow proxy (VWAP-based — transitional until real data accumulates)
        df = FeatureEngineer.compute_money_flow_proxy(df)
        return df

    @staticmethod
    def _add_market_factors(df: pd.DataFrame) -> pd.DataFrame:
        """Join market regime + index return per date as features.

        Reads from market_state_daily and index_daily tables.
        One-hot encodes regime: is_bull, is_bear, is_strong.
        Adds: mkt_idx_ret (SSE return), mkt_regime_score (-2 to +2).
        """
        try:
            import sqlite3
            mdb = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
            ddb = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
            # Load market state
            c = sqlite3.connect(mdb)
            states = {r[0]: r[1] for r in c.execute(
                "SELECT trade_date, market_trend FROM market_state_daily").fetchall()}
            c.close()
            # Load index returns (SSE 000001)
            c2 = sqlite3.connect(ddb)
            idx_rets = {r[0]: float(r[1] or 0) for r in c2.execute(
                "SELECT date, COALESCE(change_pct,0) FROM index_daily WHERE code='000001'").fetchall()}
            c2.close()

            if not states and not idx_rets:
                return df  # No market data available

            # Map date column to string format
            dates = df["date"].astype(str)

            # Regime → numeric score and one-hot
            regime_map = {"STRONG_BULL": 2, "WEAK_BULL": 1, "RANGING": 0,
                         "WEAK_BEAR": -1, "STRONG_BEAR": -2}
            df["mkt_regime_score"] = dates.map(states).map(regime_map).fillna(0).astype(float)
            df["mkt_is_bull"] = (df["mkt_regime_score"] > 0).astype(float)
            df["mkt_is_bear"] = (df["mkt_regime_score"] < 0).astype(float)
            df["mkt_is_strong"] = (df["mkt_regime_score"].abs() >= 2).astype(float)

            # Index return
            df["mkt_idx_ret"] = dates.map(idx_rets).fillna(0).astype(float)
            df["mkt_idx_abs_ret"] = df["mkt_idx_ret"].abs()

        except Exception:
            pass  # Market factors are optional; skip on any error
        return df

    @staticmethod
    def _add_sector_factors(df: pd.DataFrame) -> pd.DataFrame:
        """板块内相对强弱 alpha 因子 (解决「选对板块选错股」, 08-27 第5条反思)。

        加 7 个特征: sector_ret_{1,5,10}d(板块等权动量) + rel_ret_{1,5,10}d(个股-板块相对强弱)
        + sector_known(0/1, 行业分类缺失标记)。
        相对强弱 = 个股收益 - 同板块等权平均收益, 直接捕捉「跑赢本板块」的横截面 alpha。
        无未来函数: 板块当日涨跌收盘时已知, 预测目标是收盘后的未来 3 日。
        输出列集合与顺序固定(无论行业是否有), 保证训练/预测特征集一致。
        """
        import numpy as np
        out_cols = ["sector_ret_1d", "sector_ret_5d", "sector_ret_10d",
                    "rel_ret_1d", "rel_ret_5d", "rel_ret_10d"]
        try:
            if "code" not in df.columns or "date" not in df.columns:
                # 无 code/date 列(如部分 predict_daily 单股) → 板块特征全 0
                for c in out_cols:
                    if c not in df.columns:
                        df[c] = 0.0
                df["sector_known"] = 0.0
                return df

            industry_map, sector_returns = _load_sector_cache()
            industry = industry_map.get(str(df["code"].iloc[0]).zfill(6))

            if industry is None:
                for c in out_cols:
                    if c not in df.columns:
                        df[c] = 0.0
                df["sector_known"] = 0.0
                return df

            sret = sector_returns.get(industry, {})
            df["_sret_1d"] = df["date"].astype(str).map(sret).fillna(0.0).astype(float)
            # 板块 N 日累计收益(log 空间向量化, 等价 rolling cumprod)
            _log1p = np.log1p(df["_sret_1d"])
            for w in (5, 10):
                df[f"_sret_{w}d"] = np.exp(_log1p.rolling(w, min_periods=1).sum()) - 1

            for w in (1, 5, 10):
                df[f"sector_ret_{w}d"] = df[f"_sret_{w}d"]
                df[f"rel_ret_{w}d"] = df.get(f"ret_{w}d", 0.0) - df[f"_sret_{w}d"]
            df["sector_known"] = 1.0
            df.drop(columns=["_sret_1d", "_sret_5d", "_sret_10d"], inplace=True)
        except Exception:
            # 板块因子可选, 出错回退全 0(不阻断训练/预测)
            for c in out_cols + ["sector_known"]:
                if c not in df.columns:
                    df[c] = 0.0
        return df

    @staticmethod
    def compute_money_flow_proxy(df: pd.DataFrame) -> pd.DataFrame:
        """资金流特征: VWAP 代理 + 真实资金流字段(自动切换), 列集合与顺序固定不变。

        关键约束: 无论 money_flow_daily 是否积累满(>=30天且>=5000只), 输出列集合
        AND 列顺序都必须一致。否则闸门激活瞬间特征集/顺序变化, 旧模型输入维度或
        归一化统计按位置错位 → 预测静默失效(直到下次重训)。故真实数据「只取值」,
        由下方循环按固定顺序统一落列。
        """
        if len(df) < 5:
            return df

        # ── VWAP 代理特征 (始终计算, 与真实资金流无关) ──
        typical = (df["high"] + df["low"] + df["close"]) / 3
        vwap = (typical * df["volume"]).rolling(20, min_periods=5).sum() / \
               df["volume"].rolling(20, min_periods=5).sum()
        df["mf_vwap_deviation"] = (df["close"] - vwap) / vwap.replace(0, 1)

        vol_20 = df["volume"].rolling(20, min_periods=5).mean()
        df["mf_large_order"] = ((df["volume"] > vol_20 * 1.5) &
                                (df["close"].pct_change().abs() > 0.02)).astype(float)

        # ── 真实资金流真值(有则 Series, 无则 None) — 只取值不写列 ──
        real_main, real_super = FeatureEngineer._fetch_real_money_flow_values(df)

        # ── 占位字段 + is_missing: 按固定顺序落列, 保证闸门激活前后顺序一致 ──
        for col, real_val in [("main_net_ratio", real_main),
                              ("super_large_ratio", real_super),
                              ("northbound_net", None),
                              ("margin_balance", None)]:
            if real_val is not None:
                df[col] = real_val
            elif col not in df.columns:
                df[col] = 0.0
            # ⚠ `NaN == 0` 是 **False** ⇒ 只判 `== 0` 会把**缺值标成「不缺失」**
            #   （2026-10-07：改动 1 把 996 行置 NULL，它们经 pandas 读出来是 NaN）。
            #   ⇒ 缺值 = `isna() | (== 0)`：NaN 与 0 都算「没有真实值」。
            df[f"{col}_missing"] = (df[col].isna() | (df[col] == 0)).astype(float)

        return df

    @staticmethod
    def _fetch_real_money_flow_values(df: pd.DataFrame):
        """从 money_flow_daily join 真实主力/超大单净流入占比(>=30天且>=5000只才启用)。

        返回 (main_net_series, super_large_series), 无数据时返回 (None, None)。
        只取值不写列, 避免 merge 打乱占位列顺序(否则归一化统计按位置错位)。

        性能: compute_all(每股)被调用 6000+ 次, 满量后 money_flow_daily 约 80 万行,
        用模块级缓存 _MONEY_FLOW_CACHE 进程内只读一次, 避免每股重读整表。
        """
        global _MONEY_FLOW_CACHE, _MONEY_FLOW_CACHE_READY
        try:
            if not _MONEY_FLOW_CACHE_READY:
                import sqlite3
                conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                # 门槛: 至少 30 个交易日, 且每个交易日都覆盖 >=5000 只(全市场~6800)。
                # 不能只看「总 distinct date + 总 distinct symbol」——那样会被
                # 「1 天全市场 + 119 天残缺」的偏斜数据误启用(08-23 实测踩坑:
                # datacenter 快照单日就塞进 5190 只, syms 瞬间破 5000, 但其余
                # 119 天只有 20~431 只)。必须按「满覆盖的交易日数」判断。
                full_days = conn.execute(
                    "SELECT COUNT(*) FROM (SELECT date FROM money_flow_daily "
                    "GROUP BY date HAVING COUNT(DISTINCT symbol) >= 5000)").fetchone()[0]
                conn.close()
                if full_days < 30:
                    _MONEY_FLOW_CACHE = None
                    _MONEY_FLOW_CACHE_READY = True
                    return None, None
                conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                _MONEY_FLOW_CACHE = pd.read_sql_query(
                    "SELECT symbol, date, main_net, super_large FROM money_flow_daily",
                    conn)
                conn.close()
                _MONEY_FLOW_CACHE_READY = True
            mf = _MONEY_FLOW_CACHE
            if mf is None or mf.empty:
                return None, None
            if "code" not in df.columns or "date" not in df.columns:
                return None, None  # 无 code/date 列(如 predict_daily 单股), 无法 join
            merged = df[["date"]].copy()
            merged["code_str"] = df["code"].astype(str).str.zfill(6)
            merged = merged.merge(mf, left_on=["code_str", "date"],
                                  right_on=["symbol", "date"], how="left",
                                  indicator=True)
            # ⭐ `indicator=True` ⇒ `_merge` 列区分「真的 join 上了」与「left-only(没这个键)」。
            #    ⚠ 不能用 `merged["symbol"].notna()`：left-join 之后**恒真**，
            #      区分不了「键不存在」和「键存在但值是 NULL」（2026-10-07 顾问 Q3 指出）。
            joined = merged["_merge"] == "both"
            main_net = merged["main_net"].copy()
            super_large = merged["super_large"].copy()
            # ⭐ 只对【结构性 miss】（该股当日根本没有 money_flow 行）填 0.0 —— 那是既有语义。
            #    ⛔【join 上了但值是 NULL】的行**不填** ⇒ 保持 NaN（那是「有行没值」）。
            main_net[~joined] = 0.0
            super_large[~joined] = 0.0
            # merge 会把 index 重置为 RangeIndex, 而 df(训练 groupby 循环里)是非连续
            # 原索引 → 直接 df[col]=series 会按 label 对齐产生大量 NaN(08-27 实锤:
            # main_net_ratio 96% NaN → dropna 把训练集从 150 万行削到 244 行)。
            # merge 是 left 1:1 保序, 按位置把 index 对齐回 df.index 即可。
            main_net.index = df.index
            super_large.index = df.index
            # ⭐ 不变式（落在**代码路径**上，⛔ 不是写在文档里的一句规矩）：
            #    join 上了却仍缺值 ⇒ 数据形状坏了，⛔ 不许静默当成 0.0 混进特征。
            #    ⚠ 实测（2026-10-07，改动 1 之后）：本判据在合法数据上是**空集**
            #      —— 全表 NULL 恰 996 行，而那 996 行的 (symbol,date)
            #      在 stock_daily / stock_daily_qfq 里命中 **0**（它们正是「无 K 线」的那批）
            #      ⇒ ⛔ 不会在合法数据上恒红（准则 6）。
            bad = joined & (main_net.isna() | super_large.isna())
            if bad.any():
                n = int(bad.sum())
                sample = merged.loc[bad.to_numpy(), ["code_str", "date"]].head(3).to_dict("records")
                raise MoneyFlowInvariantError(
                    "money_flow_daily 有 %d 行【键存在但值为 NULL】⇒ 数据形状坏了, "
                    "⛔ 不许当成 0.0 静默混进特征(样本: %r)" % (n, sample))
            return main_net, super_large
        except MoneyFlowInvariantError:
            raise           # ⭐ 上面的不变式断言 ⛔ 不许被下面这条宽 except 吞掉
        except Exception:
            return None, None

    @staticmethod
    def add_minute_daily_context(df: pd.DataFrame, time_col: str = "day") -> pd.DataFrame:
        """分钟级「日度上下文」特征(基于已完成的交易日, 严格无未来函数)。

        替换旧 ret_1m/ret_3m/vol_daily —— 它们用 ``pct_change(21*4)`` / ``pct_change(21*12)``
        按 **bar 数** 算月收益, 但 5 分钟 bar 一天 48 根: 84 bar ≈ 1.75 天、252 bar ≈ 5.25 天,
        却被标成「1 个月 / 3 个月」; 且隐含「每天恰好 48 根 bar」假设, 停牌/缺 bar 会让
        窗口漂移(隔夜跳空把不同交易日的收盘价拼进同一个 pct_change 窗口)。

        新做法: 每只股票取「每个交易日的收盘价(=当日最后一根 bar 的 close)」组成日度序列,
        在日度序列上算累计收益, 再 ``shift(1)`` 使「当日每一根 bar 只看到前一个已完成
        交易日的收益」(当日 bar 看不到当日 15:00 收盘, 否则是 look-ahead), 最后按
        (code, date) 前向填回每一根 bar。这样 ret_Nd 精确等于「过去 N 个已完成交易日」的
        收益, 与停牌/缺 bar 无关。

        Args:
            df: 含 time_col(时间戳, 形如 'YYYY-MM-DD HH:MM:SS')、close、可选 code 列的
                DataFrame, 已按 (code, time) 排序(或至少 close 语义正确)。
            time_col: 时间列名(训练侧 minute_bars_hist 为 "day", 推理侧 minute_bars 为
                "timestamp")。
        Returns:
            加了 ret_1d/ret_5d/ret_20d/vol_20d 四列(缺失→0)的新 DataFrame。
        """
        import numpy as np
        df = df.copy()
        df["_dt"] = df[time_col].astype(str).str[:10]
        has_code = "code" in df.columns
        group_keys = ["code", "_dt"] if has_code else ["_dt"]
        # 每日收盘价 = 当日最后一根 bar 的 close
        daily = df.groupby(group_keys, sort=False)["close"].last()
        codes = list(daily.index.get_level_values("code").unique()) if has_code else [None]
        rows = []
        for c in codes:
            dc = daily.xs(c, level="code") if has_code else daily
            dc = dc.sort_index()
            r = dc.pct_change().fillna(0.0)   # 日度收益(首日 0)
            d = pd.DataFrame(index=dc.index)
            for N, name in [(1, "ret_1d"), (5, "ret_5d"), (20, "ret_20d")]:
                cum = (1.0 + r).rolling(N, min_periods=1).apply(np.prod, raw=True) - 1.0
                d[name] = cum.shift(1)        # 只看到前一已完成交易日
            d["vol_20d"] = r.rolling(20, min_periods=1).std().shift(1)
            if has_code:
                d["code"] = c
            rows.append(d)
        ctx = pd.concat(rows).reset_index()
        # reset_index 后列名 = 原 index 名(组内 "index"→"_dt" 由 groupby 保证, 这里兜底)
        if "_dt" not in ctx.columns:
            ctx = ctx.rename(columns={"index": "_dt"})
        on = ["code", "_dt"] if has_code else ["_dt"]
        df = df.merge(ctx, on=on, how="left")
        for cname in ("ret_1d", "ret_5d", "ret_20d", "vol_20d"):
            df[cname] = df[cname].fillna(0.0).astype(float)
        df = df.drop(columns=["_dt"])
        return df

    @staticmethod
    def compute_target(df: pd.DataFrame, horizon: int = 3) -> pd.DataFrame:
        """Add target: N-day weighted direction (label smoothing).

        horizon=3: uses 3-day return direction as target.
        Reduces noise vs single-day prediction.
        """
        close = df["close"].values
        n = len(close)
        target = np.full(n, np.nan)
        for i in range(n - horizon):
            # Weighted: day1=0.5, day2=0.3, day3=0.2
            ret = sum((close[i + h] / close[i] - 1) * w
                     for h, w in [(1, 0.5), (2, 0.3), (3, 0.2)])
            target[i] = 1.0 if ret > 0 else 0.0
        df["target"] = target
        return df

    @staticmethod
    def compute_target_excess(df: pd.DataFrame, horizon: int = 3) -> pd.DataFrame:
        """目标 = 超额收益方向(个股收益 - 基准收益), 而非绝对涨跌方向。

        为什么(2026-08-28 实锤): 绝对涨跌方向被「市场 beta」主导。下跌市里一个
        「永远猜跌」的哑分类器光靠贴住多数类就能拿 58.8% 准确率, 模型退化成
        「猜市场方向」, 而不是「这只股票有没有 alpha」。改成超额收益后, 目标变成
        「跑赢/跑输基准」—— 基准跌时个股也跌, 超额方向 ≈ 50/50 —— 逼模型去学
        「为什么能跑赢同板块/市场」的真 alpha。

        基准 = 同板块等权收益(优先, 已由 _add_sector_factors 落成 sector_ret_1d 列);
        无板块数据(sector_known=0)时回退到 0(即绝对收益 = 原 compute_target 语义),
        退化降级不报错。

        Args:
            df: 含 close(以及可选 sector_ret_1d)列, 已按日期排序的**单只股票** DataFrame。
            horizon: 预测窗口(交易日), 加权同 compute_target(0.5/0.3/0.2)。
        """
        import numpy as np
        close = df["close"].values
        n = len(close)
        target = np.full(n, np.nan)
        if "sector_ret_1d" in df.columns:
            sr = df["sector_ret_1d"].values.astype(float)  # 当日板块等权收益(decimal)
        else:
            sr = np.zeros(n)
        weights = [(1, 0.5), (2, 0.3), (3, 0.2)]
        for i in range(n - horizon):
            stock_ret = 0.0
            bench_ret = 0.0
            for h, w in weights:
                stock_ret += (close[i + h] / close[i] - 1.0) * w
                # 板块未来 h 日累计收益(复利), 与个股 h 日收益同口径
                bench_ret += (np.prod(1.0 + sr[i + 1:i + h + 1]) - 1.0) * w
            target[i] = 1.0 if (stock_ret - bench_ret) > 0 else 0.0
        df["target"] = target
        return df

    @staticmethod
    def compute_time_weights(dates: pd.Series, half_life_days: int = 21) -> np.ndarray:
        """Dynamic time decay: recent data weight=1.0, 1-month=0.5, 3-month=0.2.

        Uses exponential decay: weight = exp(-ln(2) * days_ago / half_life_days).
        With half_life=21 trading days, weights decay naturally over time."""
        if len(dates) == 0:
            return np.ones(0)
        latest = pd.Timestamp(dates.max())
        days_ago = (latest - pd.to_datetime(dates)).dt.days.fillna(0).values
        # Clip negative values (shouldn't happen) and compute decay
        days_ago = np.maximum(days_ago, 0)
        decay_factor = np.log(2) / half_life_days
        weights = np.exp(-decay_factor * days_ago.astype(np.float64))
        # Floor at 0.2 so very old data still contributes minimally
        return np.maximum(weights, 0.2)

    @staticmethod
    def get_feature_columns(df: pd.DataFrame) -> list[str]:
        """Return list of feature column names (exclude raw OHLCV, target, dead features)."""
        exclude = {"open", "high", "low", "close", "volume", "target",
                   "date", "code", "name", "change_pct", "_weight"}
        # 基于 IC 评估的 dead 特征剪枝（IC ≈ 0，无预测信息，只会增加噪声）
        # 2026-08-14 IC 评估(top50/60天/horizon3): ret_1d IC=0.0002 → 完全无信息
        exclude.update(_DEAD_FEATURES)
        return [c for c in df.columns if c not in exclude]


# ================================================================
# PyTorch Model
# ================================================================

class DirectionPredictor(nn.Module):
    """MLP for static feature prediction."""

    def __init__(self, input_dim: int, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(hidden_dim, hidden_dim // 2), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(hidden_dim // 2, 1), nn.Sigmoid(),
        )

    def forward(self, x):
        return self.net(x)


class LSTMPredictor(nn.Module):
    """Deep LSTM with attention-like gating (Step 3).
    Input: (batch, seq_len, features)
    Output: probability of upward movement next day."""

    def __init__(self, input_dim: int, hidden_dim: int = 128, num_layers: int = 3):
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers,
                           batch_first=True, dropout=0.5)
        self.attention = nn.Sequential(
            nn.Linear(hidden_dim, 1), nn.Softmax(dim=1)
        )
        self.fc = nn.Sequential(
            nn.Linear(hidden_dim, 64), nn.ReLU(), nn.Dropout(0.5),
            nn.Linear(64, 32), nn.ReLU(), nn.Dropout(0.5),
            nn.Linear(32, 1), nn.Sigmoid(),
        )

    def forward(self, x):
        out, _ = self.lstm(x)  # (batch, seq_len, hidden)
        # Attention-weighted pooling
        weights = self.attention(out)  # (batch, seq_len, 1)
        weighted = (out * weights).sum(dim=1)  # (batch, hidden)
        return self.fc(weighted)


# ================================================================
# Trainer with Strict Anti-Cheat
# ================================================================

class ModelTrainer:
    """Train ML model with strict time-series validation.
    Supports both MLP (static features) and LSTM (sequence features)."""

    def __init__(self, input_dim: int = 20, use_lstm: bool = True):
        self.input_dim = input_dim
        self.use_lstm = use_lstm
        self.model = LSTMPredictor(input_dim) if use_lstm else DirectionPredictor(input_dim)
        self._trained = False
        self._feature_cols: list[str] = []
        self._feature_means: np.ndarray = None
        self._feature_stds: np.ndarray = None
        self._last_train_date: Optional[str] = None
        self._accuracy: float = 0.0
        self._feature_importance: dict[str, float] = {}

    @property
    def is_trained(self) -> bool:
        return self._trained

    @property
    def accuracy(self) -> float:
        return self._accuracy

    def prepare_data(self, df: pd.DataFrame) -> tuple:
        """Prepare features and target with normalization.
        Returns (X, y) as numpy arrays."""
        fe = FeatureEngineer()
        df = fe.compute_all(df)
        df = fe.compute_target(df)
        df = df.dropna()

        feature_cols = fe.get_feature_columns(df)
        self._feature_cols = feature_cols

        X = df[feature_cols].values.astype(np.float32)
        y = df["target"].values.astype(np.float32)

        # Clean data before normalization: handle NaN/Inf
        X = np.where(np.isinf(X), np.nan, X)
        col_means = np.nanmean(X, axis=0)
        nan_mask = np.isnan(X)
        for col in range(X.shape[1]):
            if nan_mask[:, col].any():
                X[nan_mask[:, col], col] = col_means[col]
        # Double-check: any remaining NaN → fill with 0
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

        # Normalize — constant features get std=1 (no amplification of noise)
        self._feature_means = X.mean(axis=0)
        self._feature_stds = X.std(axis=0)
        self._feature_stds[self._feature_stds < 1e-8] = 1.0
        X = (X - self._feature_means) / self._feature_stds

        return X, y

    def train(self, df: pd.DataFrame, epochs: int = 80, verbose: bool = True) -> dict:
        """Train LSTM with strict chronological split. More epochs for sequential model."""
        X, y = self.prepare_data(df)
        n = len(X)

        # For LSTM: reshape X to (samples, seq_len=10, features)
        seq_len = 10
        if self.use_lstm and n > seq_len + 50:
            # Create sequences
            X_seq = np.array([X[i:i+seq_len] for i in range(n - seq_len)])
            y_seq = y[seq_len:]
            X = X_seq.reshape(n - seq_len, seq_len, -1)
            y = y_seq
            n = len(X)

        if n < 50:
            return {"status": "insufficient_data", "samples": n}
        n = len(X)

        # Strict chronological split
        train_end = int(n * 0.6)
        val_end = int(n * 0.8)

        X_train, y_train = X[:train_end], y[:train_end]
        X_val, y_val = X[train_end:val_end], y[train_end:val_end]
        X_test, y_test = X[val_end:], y[val_end:]

        if len(X_train) < 50:
            return {"status": "insufficient_data", "samples": n}

        # Convert to tensors and move to GPU
        Xt = torch.tensor(X_train).to(DEVICE); yt = torch.tensor(y_train).unsqueeze(1).to(DEVICE)
        Xv = torch.tensor(X_val).to(DEVICE); yv = torch.tensor(y_val).unsqueeze(1).to(DEVICE)
        Xte = torch.tensor(X_test).to(DEVICE); yte = torch.tensor(y_test).unsqueeze(1).to(DEVICE)

        # Reinitialize model on GPU
        n_features = X.shape[2] if self.use_lstm and len(X.shape) == 3 else X.shape[1]
        self.model = (LSTMPredictor(n_features) if self.use_lstm else DirectionPredictor(n_features)).to(DEVICE)
        self.input_dim = n_features
        optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        criterion = nn.BCELoss()

        best_val_acc = 0
        best_state = None
        patience_counter = 0
        patience = 5  # Stricter: stop after 5 no-improvement epochs (was 10)
        B = 256

        criterion = nn.BCELoss()

        # ── LR scheduler ──
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode='max', factor=0.5, patience=3, verbose=False)

        for epoch in range(epochs):
            self.model.train()
            perm = torch.randperm(len(Xt))
            for i in range(0, len(Xt), B):
                idx = perm[i:i+B]
                optimizer.zero_grad()
                pred = self.model(Xt[idx])
                loss = criterion(pred, yt[idx])
                loss.backward()
                optimizer.step()

            # Validation
            self.model.eval()
            correct, total = 0, 0
            with torch.no_grad():
                for i in range(0, len(Xv), B * 2):
                    end = min(i + B * 2, len(Xv))
                    vp = self.model(Xv[i:end])
                    correct += ((vp > 0.5).float() == yv[i:end]).float().sum().item()
                    total += (end - i)
            val_acc = correct / total if total > 0 else 0
            scheduler.step(val_acc)  # Reduce LR when validation plateaus

            if val_acc > best_val_acc:
                best_val_acc = val_acc
                best_state = {k: v.clone() for k, v in self.model.state_dict().items()}
                patience_counter = 0
            else:
                patience_counter += 1

            if patience_counter >= patience:
                break

        if best_state:
            self.model.load_state_dict(best_state)

        # OOS test in batches
        self.model.eval()
        correct_test, total_test = 0, 0
        correct_train, total_train = 0, 0
        with torch.no_grad():
            for i in range(0, len(Xte), B * 2):
                end = min(i + B * 2, len(Xte))
                tp = self.model(Xte[i:end])
                correct_test += ((tp > 0.5).float() == yte[i:end]).float().sum().item()
                total_test += (end - i)
            for i in range(0, min(len(Xt), len(Xte)), B * 2):
                end = min(i + B * 2, min(len(Xt), len(Xte)))
                trp = self.model(Xt[i:end])
                correct_train += ((trp > 0.5).float() == yt[i:end]).float().sum().item()
                total_train += (end - i)
        test_acc = correct_test / total_test if total_test > 0 else 0
        train_acc = correct_train / total_train if total_train > 0 else 0

        # ── Feature importance via gradient magnitude ──
        self._feature_importance = {}
        self.model.eval()
        if self._feature_cols:
            try:
                Xt_small = Xt[:min(1000, len(Xt))]
                Xt_small.requires_grad_(True)
                out = self.model(Xt_small)
                grad = torch.autograd.grad(out.sum(), Xt_small, retain_graph=False)[0]
                importance = grad.abs().mean(dim=0)
                if len(importance.shape) > 1:
                    importance = importance.mean(dim=0)  # Average over sequence dim
                total_imp = importance.sum()
                for i, col in enumerate(self._feature_cols):
                    if i < len(importance):
                        self._feature_importance[col] = round(
                            (importance[i].item() / max(total_imp.item(), 1e-8)) * 100, 2)
            except Exception:
                pass  # Non-critical

        # Drop low-importance features (<1%) for next training
        keep_features = [c for c, imp in self._feature_importance.items() if imp >= 1.0] if self._feature_importance else self._feature_cols
        dropped = len(self._feature_cols) - len(keep_features)

        self._trained = True
        self._accuracy = test_acc
        self._last_train_date = str(date.today())

        result = {
            "status": "trained",
            "samples": n,
            "train_accuracy": round(train_acc, 3),
            "val_accuracy": round(best_val_acc, 3),
            "test_accuracy": round(test_acc, 3),
            "overfit_gap": round(train_acc - test_acc, 3),
            "features": len(self._feature_cols),
            "features_dropped": dropped,
            "feature_importance": self._feature_importance,
            "model_params": sum(p.numel() for p in self.model.parameters()),
        }

        # Save daily model to config-based path (aligned with predictor)
        from src.utils.config_loader import get_data_dir
        models_dir = os.path.join(str(get_data_dir()), "models")
        os.makedirs(models_dir, exist_ok=True)
        daily_path = os.path.join(models_dir, "ml_model_v4.pt")

        # Save normalization stats alongside model for predictor to use
        meta_path = os.path.join(models_dir, "ml_model_v4_meta.json")
        import json as _json
        _json.dump({
            "feature_means": self._feature_means.tolist() if hasattr(self, '_feature_means') else [],
            "feature_stds": self._feature_stds.tolist() if hasattr(self, '_feature_stds') else [],
            "feature_cols": self._feature_cols if hasattr(self, '_feature_cols') else [],
            "input_dim": self.input_dim,
            "model_type": "LSTMPredictor",
        }, open(meta_path, "w"))
        torch.save(self.model.state_dict(), daily_path)
        _save_model_meta(daily_path, {
            "type": "daily_LSTM", "samples": result.get("samples", 0),
            "stocks": 200, "features": result.get("features", 0),
            "train_acc": result.get("train_accuracy", 0),
            "test_acc": result.get("test_accuracy", 0),
            "feature_importance": self._feature_importance,
            "trained_at": str(date.today()),
        })

        if verbose:
            logger.info("Model trained: train_acc=%.3f test_acc=%.3f gap=%.3f",
                       train_acc, test_acc, train_acc - test_acc)

        return result

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict direction probability for new data."""
        if not self._trained:
            return np.full(len(df), 0.5)

        fe = FeatureEngineer()
        df = fe.compute_all(df)
        X = df[self._feature_cols].values.astype(np.float32) if self._feature_cols else np.zeros((len(df), 1))

        if self._feature_means is not None:
            X = (X - self._feature_means) / self._feature_stds
        X = np.nan_to_num(X, nan=0.0)

        # LSTM needs sequence input
        if self.use_lstm and len(X) >= 10:
            X_seq = np.array([X[-10:]])  # Last 10 bars as sequence
            Xt = torch.tensor(X_seq.reshape(1, 10, -1))
        else:
            Xt = torch.tensor(X[-1:])  # Just last bar for MLP

        self.model.eval()
        with torch.no_grad():
            probs = self.model(Xt).squeeze().numpy()
        return np.clip(np.atleast_1d(probs), 0, 1)


# ================================================================
# Data Pipeline
# ================================================================

class TrainingDataPipeline:
    """Fetch and prepare training data from Sina API."""

    def __init__(self, symbols: list[str] = None):
        self.symbols = symbols or [
            "000001","600519","000858","300750","601318","600036","000333","002415",
            "601012","600809","000651","603259","300059","688981",
            "600276","601888","002594","300015","000568","600887",
            "600030","000063","601398","600900","000725","000002",
            "002475","300124","600585","601166","000338","601857",
            "600050","600028","601088","600104","002304","600690",
            "000538","600332","000423","002007","600196","000661",
            "300122","002821","603259","300760","688012","688111",
            "600000","600016","600029","600031","600048","600079",
            "600085","600089","600176","600183","600196","600276",
            "600298","600309","600346","600352","600362","600383",
            "600406","600426","600436","600438","600460","600489",
            "000069","000100","000157","000166","000301","000338",
            "000408","000425","000513","000538","000568","000596",
            "000625","000630","000651","000661","000725","000768",
            "000776","000783","000786","000792","000800","000825",
            "000858","000876","000895","000898","000938","000963",
            "002001","002007","002008","002024","002027","002032",
            "002049","002050","002074","002129","002142","002230",
            "002236","002241","002271","002304","002311","002352",
            "002371","002410","002415","002460","002466","002475",
            "002493","002594","002601","002624","002714","002812",
        ]

    def fetch_training_data(self, days: int = 750, max_workers: int = 8) -> pd.DataFrame:
        """Fetch 3 years historical daily data for all symbols (parallel)."""
        from src.data.sources.sina_client import SinaClient
        from concurrent.futures import ThreadPoolExecutor, as_completed

        end = date.today().strftime("%Y%m%d")
        start = (date.today() - timedelta(days=days)).strftime("%Y%m%d")

        def _fetch_one(sym):
            try:
                sc = SinaClient(cache_enabled=True)
                daily = sc.get_stock_daily(sym, start, end)
                if daily is not None and len(daily) >= 60:
                    daily = daily.copy()
                    daily["code"] = sym
                    return daily
            except Exception:
                pass
            return None

        all_data = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(_fetch_one, sym): sym for sym in self.symbols}
            for future in as_completed(futures):
                result = future.result()
                if result is not None:
                    all_data.append(result)

        if not all_data:
            return pd.DataFrame()

        df = pd.concat(all_data, ignore_index=True)
        logger.info("Training data: %d stocks, %d rows", len(self.symbols), len(df))
        return df

    def run_training(self) -> dict:
        """Full training pipeline: fetch → train → evaluate."""
        print("Fetching daily training data...")
        df = self.fetch_training_data(days=365)
        if len(df) < 100:
            return {"status": "insufficient_data"}

        fe = FeatureEngineer()
        df = fe.compute_all(df)
        df = fe.compute_target(df)
        df = df.dropna()
        input_dim = len(fe.get_feature_columns(df))

        trainer = ModelTrainer(input_dim)
        result = trainer.train(df)

        # Store model reference for signal engine
        self.trainer = trainer
        return result

    def fetch_minute_data(self, symbols: list[str] = None, period: str = "5") -> pd.DataFrame:
        """Fetch 5-minute bar data for training using stock_zh_a_minute (Sina backend).
        Returns DataFrame with columns: code, day, open, high, low, close, volume."""
        import akshare as ak
        all_data = []
        codes = symbols or self.symbols[:50]
        print(f"Fetching minute data for {len(codes)} stocks...")
        for i, code in enumerate(codes):
            try:
                prefix = "sh" if code[0] == "6" else "sz"
                df = ak.stock_zh_a_minute(symbol=f"{prefix}{code}", period=period)
                if df is not None and len(df) > 100:
                    df["code"] = code
                    all_data.append(df)
                if (i+1) % 10 == 0:
                    print(f"  {i+1}/{len(codes)} done...")
                time.sleep(0.3)
            except Exception as e:
                pass
        if not all_data:
            return pd.DataFrame()
        result = pd.concat(all_data, ignore_index=True)
        logger.info("Minute data: %d stocks, %d rows", len(codes), len(result))
        return result

    def fetch_minute_data_from_db(self, recent_days: int = None) -> pd.DataFrame:
        """Read 5-min bars from minute_bars_hist (baostock, 前复权, per-bar volume/amount).

        Prefer this over fetch_minute_data(): akshare stock_zh_a_minute only holds
        ~1 month and is unadjusted, while minute_bars_hist holds ~1 year of 前复权
        5-min history across the training pool (~119 stocks). Returns columns:
        code, day, open, high, low, close, volume, amount (day='YYYY-MM-DD HH:MM:SS',
        sorts chronologically as a string). recent_days: keep only bars within N
        calendar days of the latest bar (None = all).
        """
        import sqlite3
        from datetime import datetime, timedelta
        mdb = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
        conn = sqlite3.connect(mdb)
        try:
            df = pd.read_sql_query(
                "SELECT code, day, open, high, low, close, volume, amount "
                "FROM minute_bars_hist WHERE close > 0 ORDER BY code, day", conn)
        finally:
            conn.close()
        if df is None or len(df) == 0:
            return pd.DataFrame()
        if recent_days:
            latest = str(df["day"].max())[:10]
            cutoff = (datetime.strptime(latest, "%Y-%m-%d")
                      - timedelta(days=recent_days)).strftime("%Y-%m-%d")
            df = df[df["day"] >= cutoff]
        return df

    @staticmethod
    def chrono_split(df, feats: list, seq_len: int = 10,
                     train_frac: float = 0.6, val_frac: float = 0.8) -> dict:
        """按**日期**做时序切分 + 单股滑窗 + 只用训练期算归一化。

        2026-08-28 重写。旧实现有三个叠加的泄漏, 而 docstring 一直写着
        "Strict time-series split — no look-ahead bias" —— 典型的「碰巧正确」:
        指标看着挺好, 因为模型在测试期见过同期的其他股票。

          ① **按行切 = 按股票切**。df 经 groupby(code)→concat 后行序是「先 code
             后 date」, ``X[:train_end]`` 取的是**前 60% 的股票的全部历史**。实测
             train 覆盖 000001~530000、test 覆盖 601916~689009, 两者日期区间
             **100% 重叠**(都是 2025-08-13~2026-08-27)。这不是时序切分, 是横截面切分。
          ② **归一化用了全量**。means/stds 由含测试期的 X 算出 → 测试期分布泄漏进训练。
          ③ **滑窗跨股票边界**。对整个 X 连续滑窗, 窗口会横跨 A 股末尾 + B 股开头,
             造出物理上不存在的序列。6855 只股票 → 约 6854 条这样的脏序列。

        归属规则: 序列按**标签所在日期**决定属于 train/val/test。窗口输入可以回溯到
        切点之前 —— 真实预测时本来就有历史, 这不是泄漏; 泄漏是「未来进入过去」。

        窗口数量与旧实现保持一致(每股 ``range(L-seq_len)``, 标签取 ``i+seq_len-1``),
        使 A/B 对比只差「切分方式」这一个变量。

        ⚠ 预期 test 准确率会**下降**, 那才是没有泄漏的真实数字, 不要当成回归。

        Returns: {"status":"ok", "train"/"val"/"test": (X,y), "means","stds",
                  "d_tr","d_va","n_codes"} 或 {"status": <失败原因>, ...}
        """
        from numpy.lib.stride_tricks import sliding_window_view

        df = df.sort_values(["code", "date"]).reset_index(drop=True)
        X_raw = np.nan_to_num(df[feats].values.astype(np.float32),
                              nan=0.0, posinf=1.0, neginf=-1.0)
        y = np.nan_to_num(df["target"].values.astype(np.float32), nan=0.5)
        dt_all = df["date"].values.astype(str)
        codes_all = df["code"].values

        _ud = np.unique(dt_all)
        if len(_ud) < 60:
            return {"status": "insufficient_dates", "dates": int(len(_ud))}
        d_tr = _ud[int(len(_ud) * train_frac)]
        d_va = _ud[int(len(_ud) * val_frac)]

        _tr_rows = dt_all < d_tr
        if int(_tr_rows.sum()) < 100:
            return {"status": "insufficient_train_rows", "rows": int(_tr_rows.sum())}
        # 只用训练期算归一化统计量; 这两个数会写进 meta 供推理复用
        means = X_raw[_tr_rows].mean(axis=0)
        stds = X_raw[_tr_rows].std(axis=0) + 1e-8
        X = np.nan_to_num((X_raw - means) / stds, nan=0.0)

        # 单股内部滑窗。stride trick 避免上百万次 Python 循环; 只对真正落进某个
        # split 的那段做 ascontiguousarray, 避免峰值内存翻倍。
        Xb: list = [[], [], []]
        yb: list = [[], [], []]
        _bounds = np.flatnonzero(np.r_[True, codes_all[1:] != codes_all[:-1], True])
        n_codes = 0
        for _a, _b in zip(_bounds[:-1], _bounds[1:]):
            L = int(_b - _a)
            if L <= seq_len:
                continue
            w = sliding_window_view(X[_a:_b], seq_len, axis=0)[:-1].transpose(0, 2, 1)
            ys = y[_a + seq_len - 1:_a + L - 1]
            ds = dt_all[_a + seq_len - 1:_a + L - 1]
            i1 = int(np.searchsorted(ds, d_tr))
            i2 = int(np.searchsorted(ds, d_va))
            for k, (lo, hi) in enumerate(((0, i1), (i1, i2), (i2, len(ds)))):
                if hi > lo:
                    Xb[k].append(np.ascontiguousarray(w[lo:hi], dtype=np.float32))
                    yb[k].append(ys[lo:hi])
            n_codes += 1

        if not Xb[0] or not Xb[2]:
            return {"status": "empty_split",
                    "train_segs": len(Xb[0]), "test_segs": len(Xb[2])}
        _empty_X = np.empty((0, seq_len, len(feats)), np.float32)
        _empty_y = np.empty((0,), np.float32)
        return {
            "status": "ok", "means": means, "stds": stds,
            "d_tr": str(d_tr), "d_va": str(d_va), "n_codes": n_codes,
            "train": (np.concatenate(Xb[0]), np.concatenate(yb[0])),
            "val": (np.concatenate(Xb[1]) if Xb[1] else _empty_X,
                    np.concatenate(yb[1]) if yb[1] else _empty_y),
            "test": (np.concatenate(Xb[2]), np.concatenate(yb[2])),
        }

    def _build_daily_feature_df(self) -> dict:
        """加载日线数据 + 算特征(与 train_on_real_data / train_gbdt_baseline 共用,
        保证 LSTM 与 GBDT 用**完全相同**的特征集和目标, 使 A/B 只差「模型」这一个变量)。

        Returns: {"status":"ok","df","feats","stock_count","src_table"} 或 {"status":<失败原因>}
        进程内缓存: 特征工程 ~12.5min 是重训大头, 同进程第二次调用直接复用 df。
        """
        global _DAILY_FEATURE_DF_CACHE
        if _DAILY_FEATURE_DF_CACHE is not None:
            return _DAILY_FEATURE_DF_CACHE
        import sqlite3, os, gc
        gc.collect(); torch.cuda.empty_cache()

        from src.utils.config_loader import get_data_dir as _gdd
        db_path = str(_gdd() / "database" / "market_data.db")
        if not os.path.exists(db_path):
            return {"status": "no_data", "note": "Market DB not found"}

        conn = sqlite3.connect(db_path)
        # 前复权表(stock_daily_qfq)仅回补了扫描池(~114只), 而 stock_daily 是全宇宙(~6845只)。
        # 仅当 qfq 覆盖≈全宇宙(代码数>=stock_daily 的 90%)才切, 否则用不复权全宇宙。
        try:
            qfq_codes = conn.execute(
                "SELECT COUNT(DISTINCT code) FROM stock_daily_qfq WHERE close>0").fetchone()[0]
        except Exception:
            qfq_codes = 0
        full_codes = conn.execute(
            "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()[0]
        use_qfq = qfq_codes >= int(full_codes * 0.9)
        src_table = "stock_daily_qfq" if use_qfq else "stock_daily"

        stock_count = conn.execute(
            f"SELECT COUNT(DISTINCT code) FROM {src_table} WHERE close>0").fetchone()[0]
        if stock_count < 10:
            conn.close()
            return {"status": "insufficient", "stocks": stock_count}

        # 盘缓存: 特征工程 ~12.5min 是重训/回测大头, 落盘避免每次重建。
        # 键 = (src_table, stock_count, max_date), 数据未变则复用, 变了自动失效。
        _max_date = conn.execute(
            f"SELECT MAX(date) FROM {src_table} WHERE close>0").fetchone()[0]
        # 估值价值因子(PE/PB/PS/PCF): 全宇宙回补表 valuation_baostock_hist 存在才 LEFT JOIN。
        _has_val = _ENABLE_VALUATION_FEATURES and (
            conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                         "AND name='valuation_baostock_hist'").fetchone() is not None)
        _val_cols = ["pe_ttm", "pb", "ps_ttm", "pcf_ncf"] if _has_val else []
        _cache_dir = str(_gdd() / "cache")
        os.makedirs(_cache_dir, exist_ok=True)
        _cache_path = os.path.join(_cache_dir, "daily_feature_df.pkl")
        _cache_key = (src_table, stock_count, _max_date, _has_val)
        if os.path.exists(_cache_path):
            try:
                import pickle as _pkl
                with open(_cache_path, "rb") as _f:
                    _c = _pkl.load(_f)
                if isinstance(_c, dict) and _c.get("_cache_key") == _cache_key:
                    _c.pop("_cache_key", None)
                    _DAILY_FEATURE_DF_CACHE = _c
                    print(f"命中盘缓存 {src_table} ({stock_count}只, max {_max_date}), 跳过特征工程")
                    return _c
            except Exception:
                pass

        print(f"Reading daily bars from {src_table}: {stock_count} stocks "
              f"({'前复权' if use_qfq else '不复权'})...")
        if _has_val:
            df = pd.read_sql_query(f"""
                SELECT s.code, s.date, s.open, s.high, s.low, s.close, s.volume, s.amount,
                       v.pe_ttm, v.pb, v.ps_ttm, v.pcf_ncf
                FROM {src_table} s
                LEFT JOIN valuation_baostock_hist v
                  ON v.symbol=s.code AND v.date=s.date
                WHERE s.close>0
                ORDER BY s.code, s.date
            """, conn)
        else:
            df = pd.read_sql_query(f"""
                SELECT code, date, open, high, low, close, volume, amount
                FROM {src_table}
                WHERE close>0
                ORDER BY code, date
            """, conn)
        conn.close()
        if len(df) < 5000:
            return {"status": "insufficient_rows", "rows": len(df)}

        df = df.sort_values(["code", "date"])
        for col in ["open","high","low","close","volume","amount"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        # 估值缺失(无覆盖/亏损 PE=0)填 0, 避免 dropna 把无估值股票整行丢 → 缩窄训练宇宙
        for col in _val_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        df = df.dropna(subset=["close"])

        # 每股分别 compute_all + compute_target, 避免 pct_change/rolling 跨股票边界。
        # 显式循环用分组键 code 赋值(而非 groupby.apply), 否则 g.columns 无 code →
        # _fetch_real_money_flow_values 恒返回 None → 资金流特征恒 0 失效。
        fe = FeatureEngineer()
        _target_fn = fe.compute_target_excess if _ENABLE_EXCESS_TARGET else fe.compute_target
        parts = []
        for code, g in df.groupby("code"):
            g = g.copy()
            g["code"] = code
            parts.append(_target_fn(fe.compute_all(g)))
        df = pd.concat(parts, ignore_index=True)
        df = df.dropna()

        if len(df) < 5000:
            return {"status": "insufficient", "rows": len(df)}
        feats = fe.get_feature_columns(df)
        result = {"status": "ok", "df": df, "feats": feats,
                  "stock_count": stock_count, "src_table": src_table}
        _DAILY_FEATURE_DF_CACHE = result
        # 落盘缓存(失败不影响, 下次重建)
        try:
            import pickle as _pkl
            _c = dict(result)
            _c["_cache_key"] = _cache_key
            with open(_cache_path, "wb") as _f:
                _pkl.dump(_c, _f, protocol=4)
        except Exception:
            pass
        return result

    def train_on_real_data(self) -> dict:
        """Train LSTM on daily data (1-year history).

        数据源: 优先 market_data.db 的 stock_daily_qfq(前复权)表, 行数不足时回退
        stock_daily(不复权)。前复权让 close 序列连续, 修正 ret_*/target 跨除权除息假涨跌
        (见 backfill_qfq_daily.py)。优先用日线历史, 而非 minute_bars 聚合(只有50天)。
        """
        import torch, os
        # 数据加载 + 特征工程抽到 _build_daily_feature_df(与 GBDT 基线共用, 保证特征一致)
        _prep = self._build_daily_feature_df()
        if _prep.get("status") != "ok":
            return _prep
        df = _prep["df"]
        feats = _prep["feats"]
        stock_count = _prep["stock_count"]

        # ══ 时序切分(2026-08-28 重写) ══════════════════════════════════
        # 旧实现有三个叠加的泄漏, 而 docstring 一直写着
        # "Strict time-series split — no look-ahead bias" —— 典型的「碰巧正确」:
        # 指标看着挺好, 因为模型在测试期见过同期其他股票。
        #
        #   ① 按行切 = 按股票切。df 经 groupby(code)→concat 后行序是「先 code 后 date」,
        #      X[:train_end] 取的是**前 60% 的股票的全部历史**。实测 train 覆盖
        #      000001~530000、test 覆盖 601916~689009, 两者日期区间**100% 重叠**
        #      (都是 2025-08-13~2026-08-27)。这不是时序切分, 是横截面切分。
        #   ② 归一化用全量。means/stds 由包含测试期的 X 算出 → 测试期的分布泄漏进训练。
        #   ③ 滑窗跨股票边界。make_seq 对整个 X 连续滑窗, 窗口会横跨 A 股末尾 + B 股开头,
        #      造出物理上不存在的序列。6855 只股票 → 约 6854 条这样的脏序列。
        #
        # 修法: 按**日期**定切点 → 归一化只用训练期 → 滑窗在单只股票内部做,
        #       序列按**标签所在日期**归属 split。
        # ⚠ 预期 test 准确率会**下降**, 那才是没有泄漏的真实数字, 不要当成回归。
        seq_len = 10
        _split = self.chrono_split(df, feats, seq_len)
        if _split.get("status") != "ok":
            return _split
        means, stds = _split["means"], _split["stds"]
        X_tr, y_tr = _split["train"]
        X_va, y_va = _split["val"]
        X_te, y_te = _split["test"]
        print(f"  时序切分: 训练<{_split['d_tr']} | 验证<{_split['d_va']} | "
              f"测试>={_split['d_va']}  ({_split['n_codes']} 只股票, "
              f"序列 {len(X_tr)}/{len(X_va)}/{len(X_te)})")

        # 张量保持在 CPU, mini-batch 时再转 GPU (避免大数据集 OOM)
        Xt = torch.tensor(X_tr); yt = torch.tensor(y_tr).unsqueeze(1)
        Xv = torch.tensor(X_va); yv = torch.tensor(y_va).unsqueeze(1)
        Xte = torch.tensor(X_te); yte = torch.tensor(y_te).unsqueeze(1)

        if len(Xt) < 100:
            return {"status": "insufficient_sequences"}

        model = LSTMPredictor(len(feats), hidden_dim=64, num_layers=2).to(DEVICE)
        opt = torch.optim.Adam(model.parameters(), lr=0.001)
        crit = torch.nn.BCELoss()
        # ── LR 调度 ──
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            opt, mode='max', factor=0.5, patience=3)
        best_val = 0; best_state = None
        patience = 5; patience_counter = 0
        BS = 512

        for epoch in range(50):
            model.train()
            for i in range(0, len(Xt), BS):
                end = min(i+BS, len(Xt))
                opt.zero_grad()
                xb = Xt[i:end].to(DEVICE); yb = yt[i:end].to(DEVICE)
                loss = crit(model(xb), yb)
                loss.backward(); opt.step()
            model.eval()
            with torch.no_grad():
                # mini-batch 验证(避免大张量OOM)
                correct, total = 0, 0
                for i in range(0, len(Xv), BS):
                    end = min(i+BS, len(Xv))
                    vp = model(Xv[i:end].to(DEVICE))
                    yb = yv[i:end].to(DEVICE)
                    correct += ((vp>0.5).float().squeeze()==yb.squeeze()).float().sum().item()
                    total += (end - i)
                acc = correct / total if total > 0 else 0
            scheduler.step(acc)  # 验证停滞时降LR
            if acc > best_val:
                best_val = acc; best_state = {k:v.clone() for k,v in model.state_dict().items()}
                patience_counter = 0
            else:
                patience_counter += 1
                if patience_counter >= patience:  # 早停
                    break

        if best_state: model.load_state_dict(best_state)

        def _eval_proba(X):
            model.eval()
            probs = []
            with torch.no_grad():
                for i in range(0, len(X), BS):
                    end = min(i+BS, len(X))
                    probs.append(model(X[i:end].to(DEVICE)).squeeze().detach().cpu().numpy())
            return np.concatenate(probs) if probs else np.array([])

        def _acc(y_true, proba):
            return float(((np.asarray(proba) > 0.5).astype(int) == np.asarray(y_true)).mean())

        p_te = _eval_proba(Xte)
        p_tr = _eval_proba(Xt)
        test_acc = _acc(y_te, p_te)
        train_acc = _acc(y_tr, p_tr)

        # 诚实指标(基线/edge/MCC/AUC): 裸准确率在「永远猜多数类」的退化模型上会误报。
        # 2026-08-28 实锤: 日线 0.510 vs 基线 0.509(edge≈0)=掷硬币, 不能再只看 acc。
        from src.ml.evaluation import balanced_metrics, fmt as _efmt
        eval_te = balanced_metrics(y_te, p_te)
        eval_tr = balanced_metrics(y_tr, p_tr)
        logger.info("  日线 test 诚实指标: %s", _efmt(eval_te))
        logger.info("  日线 train 诚实指标: %s", _efmt(eval_tr))

        from src.utils.config_loader import get_data_dir
        models_dir = str(get_data_dir() / "models")
        os.makedirs(models_dir, exist_ok=True)
        path = os.path.join(models_dir, "ml_model_real.pt")
        torch.save(model.state_dict(), path)
        _save_model_meta(path, {
            "type": "daily_LSTM", "stocks": stock_count,
            "train_acc": round(train_acc, 3), "test_acc": round(test_acc, 3),
            "test_edge": eval_te["edge"], "test_mcc": eval_te["mcc"],
            "test_auc": eval_te["auc"], "test_baseline": eval_te["baseline"],
            "test_balanced_acc": eval_te["balanced_acc"],
            "rows": len(df), "trained_at": str(date.today()),
            "feature_means": means.tolist(), "feature_stds": stds.tolist(),
            "feature_cols": feats, "seq_len": seq_len,
        })
        logger.info("Real data model: train=%.3f test=%.3f", train_acc, test_acc)
        return {"status":"trained","type":"daily_LSTM","rows":len(df),"stocks":stock_count,
                "train_acc":round(train_acc,3),"test_acc":round(test_acc,3),
                "test_edge":eval_te["edge"],"test_mcc":eval_te["mcc"],"test_auc":eval_te["auc"],
                "test_baseline":eval_te["baseline"],"test_balanced_acc":eval_te["balanced_acc"]}

    def train_minute_model(self, recent_days: int = None) -> dict:
        """Train LSTM on minute-level data (minute_bars_hist first, akshare fallback)."""
        import torch, os
        from src.utils.config_loader import get_data_dir
        print("Fetching minute data...")
        df = self.fetch_minute_data_from_db(recent_days=recent_days)
        if len(df) < 1000:
            print("  minute_bars_hist too small; falling back to akshare 50-stock fetch")
            df = self.fetch_minute_data(period="5")
        if len(df) < 1000:
            return {"status": "insufficient_minute_data"}

        # Convert numeric columns from strings
        for col in ["open", "high", "low", "close", "volume", "amount"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["close"])
        df = df.sort_values(["code", "day"])
        df["return_1"] = df.groupby("code")["close"].pct_change()
        df["return_5"] = df.groupby("code")["close"].pct_change(5)
        vol_ma = df.groupby("code")["volume"].transform(lambda x: x.rolling(20, min_periods=1).mean())
        df["vol_ratio"] = df["volume"] / (vol_ma + 1)

        # Target: next bar direction（实验证明 5bar 标签会过拟合，保留单bar）
        df["target"] = (df.groupby("code")["close"].shift(-1) > df["close"]).astype(float)
        df = df.dropna()

        if len(df) < 5000:
            return {"status": "insufficient_data", "rows": len(df)}

        # 日度上下文特征(修复旧 ret_1m/ret_3m 语义: 84/252 bar ≈ 1.75/5.25 天却被标「1月/3月」,
        # 且假设每天恰 48 bar, 停牌/缺 bar 会让窗口漂移)。add_minute_daily_context 基于已完成
        # 交易日算 ret_1d/ret_5d/ret_20d/vol_20d, 严格无未来函数。
        df = FeatureEngineer.add_minute_daily_context(df, time_col="day")
        df = df.dropna()

        # Prepare sequences (特征顺序与 MINUTE_FEATS 单一事实源一致)
        feats = list(MINUTE_FEATS)

        # ══ 真时序切分(2026-08-28 重写) ══════════════════════════════════
        # 旧实现与日线模型同源的三重泄漏(又一处「碰巧正确」, docstring 写着
        # "chronological" 实为横截面): ①df 按 code,day 排序 → X_all[:0.6] 是「前 60%
        # 股票的全部历史」, train/test 日期 100% 重叠; ②归一化用全量(含测试期);
        # ③make_sequences 对整个 X_all 连续滑窗, 跨股票边界硬拼(119 票 → 118 脏序列)。
        # 改法同 chrono_split: 按**日历日**切(day 前 10 位, 日内 bar 同属一天),
        # 单股滑窗, 只用训练期算归一化。⚠ 预期 test 会下降, 那才是真实数字。
        seq_len = 20
        df["date"] = df["day"].str[:10]  # 日历日做时序切分键(分钟 bar 的 day 是 'YYYY-MM-DD HH:MM:SS')
        _split = self.chrono_split(df, feats, seq_len)
        if _split.get("status") != "ok":
            return _split
        means, stds = _split["means"], _split["stds"]
        X_train, y_train = _split["train"]
        X_val, y_val = _split["val"]
        X_test, y_test = _split["test"]

        if len(X_train) < 100:
            return {"status": "insufficient_sequences"}

        # Train LSTM on GPU (memory-efficient mini-batch)
        import gc; gc.collect(); torch.cuda.empty_cache()
        model = LSTMPredictor(len(feats), hidden_dim=64, num_layers=2).to(DEVICE)
        opt = torch.optim.Adam(model.parameters(), lr=0.001)
        BS = 512
        def to_gpu(x): return torch.tensor(x).to(DEVICE)
        X_train_t = to_gpu(X_train); y_train_t = to_gpu(y_train).unsqueeze(1)
        X_val_t = to_gpu(X_val); y_val_t = to_gpu(y_val).unsqueeze(1)
        X_test_t = to_gpu(X_test); y_test_t = to_gpu(y_test).unsqueeze(1)
        crit = torch.nn.BCELoss()

        def predict_chunked(model, X_t, bs=1024):
            # Full-batch cuDNN LSTM forward OOMs once sequences exceed ~100k
            # (workspace scales with batch). Chunk to keep each call small.
            outs = []
            model.eval()
            with torch.no_grad():
                for i in range(0, len(X_t), bs):
                    outs.append(model(X_t[i:i+bs]).detach())
            return torch.cat(outs, dim=0)

        best_val = 0; best_state = None
        for epoch in range(60):
            model.train()
            for i in range(0, len(X_train_t), BS):
                end = min(i+BS, len(X_train_t))
                opt.zero_grad()
                loss = crit(model(X_train_t[i:end]), y_train_t[i:end])
                loss.backward(); opt.step()

            vp = predict_chunked(model, X_val_t)
            val_acc = ((vp > 0.5).float().squeeze() == y_val_t.squeeze()).float().mean().item()
            if val_acc > best_val:
                best_val = val_acc; best_state = {k:v.clone() for k,v in model.state_dict().items()}

        if best_state: model.load_state_dict(best_state)

        tp = predict_chunked(model, X_test_t)
        test_acc = ((tp > 0.5).float().squeeze() == y_test_t.squeeze()).float().mean().item()
        trp = predict_chunked(model, X_train_t)
        train_acc = ((trp > 0.5).float().squeeze() == y_train_t.squeeze()).float().mean().item()

        # 诚实指标(基线/edge/MCC/AUC): 分钟模型的 0.588 一度被误读成「有 edge」,
        # 实为测试期下跌市 + 「永远猜跌」退化分类器(基线就是 0.588, edge=0, MCC≈0)。
        from src.ml.evaluation import balanced_metrics, fmt as _efmt
        eval_te = balanced_metrics(y_test, tp.squeeze().detach().cpu().numpy())
        eval_tr = balanced_metrics(y_train, trp.squeeze().detach().cpu().numpy())
        logger.info("  分钟 test 诚实指标: %s", _efmt(eval_te))

        models_dir = str(get_data_dir() / "models")
        os.makedirs(models_dir, exist_ok=True)
        path = os.path.join(models_dir, "ml_model_minute.pt")
        torch.save(model.state_dict(), path)
        _save_model_meta(path, {
            "type": "minute_LSTM", "stocks": int(df["code"].nunique()),
            "train_acc": round(train_acc, 3), "test_acc": round(test_acc, 3),
            "test_edge": eval_te["edge"], "test_mcc": eval_te["mcc"],
            "test_auc": eval_te["auc"], "test_baseline": eval_te["baseline"],
            "test_balanced_acc": eval_te["balanced_acc"],
            "samples": len(X_train), "trained_at": str(date.today()),
            "feature_means": means.tolist(), "feature_stds": stds.tolist(),
            "feature_cols": feats, "seq_len": seq_len,
        })

        result = {"status": "trained", "type": "minute_LSTM",
                  "samples": len(X_train), "features": len(feats),
                  "train_accuracy": round(train_acc, 3),
                  "val_accuracy": round(best_val, 3),
                  "test_accuracy": round(test_acc, 3),
                  "overfit_gap": round(train_acc - test_acc, 3),
                  "test_edge": eval_te["edge"], "test_mcc": eval_te["mcc"],
                  "test_auc": eval_te["auc"], "test_baseline": eval_te["baseline"],
                  "test_balanced_acc": eval_te["balanced_acc"]}
        logger.info("Minute model: train=%.3f test=%.3f", train_acc, test_acc)
        return result

    def train_gbdt_baseline(self) -> dict:
        """GBDT 强基线 —— 诊断「是 LSTM 太弱, 还是特征本身没信号」。

        LSTM 在日线特征上 test 0.510≈掷硬币(edge≈0), 需要区分两种可能:
          (A) 模型太弱(LSTM 吃不下这些特征) → 换 GBDT 能救回来;
          (B) 特征没信号(任何模型都 ~0) → 得加横截面 rank/估值/更多因子。
        HistGradientBoosting 是表格型金融特征的强基线, 用**完全相同**的特征与超额收益
        目标(经 _build_daily_feature_df 共享, 保证只差「模型」一个变量)。每个 stock-day
        是一行静态特征向量, 纯表格问题(无序列), 按日期做干净的时序切分(无泄漏)。

        结论判读: GBDT test 也 ~0 edge → 走 (B) 补特征; GBDT 有 edge → 走 (A) 换生产模型。
        """
        from sklearn.ensemble import HistGradientBoostingClassifier
        _prep = self._build_daily_feature_df()
        if _prep.get("status") != "ok":
            return _prep
        df = _prep["df"]
        feats = _prep["feats"]

        # 按日期时序切分(与 chrono_split 同一套 60/80 分位, 保证与 LSTM 可比)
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
        X_tr, y_tr = X[tr], y[tr]
        X_va, y_va = X[va], y[va]
        X_te, y_te = X[te], y[te]
        print(f"GBDT 切分: 训练<{d_tr} | 验证<{d_va} | 测试>={d_va} "
              f"({int(tr.sum())}/{int(va.sum())}/{int(te.sum())} 行, {len(feats)} 特征)")

        model = HistGradientBoostingClassifier(
            max_iter=250, learning_rate=0.05, max_depth=None,
            min_samples_leaf=50, l2_regularization=1.0,
            early_stopping=True, validation_fraction=0.1, random_state=42)
        model.fit(X_tr, y_tr)

        from src.ml.evaluation import balanced_metrics, fmt as _efmt
        def _report(Xs, ys, label):
            m = balanced_metrics(ys, model.predict_proba(Xs)[:, 1])
            logger.info("  GBDT %s: %s", label, _efmt(m))
            return m

        m_tr = _report(X_tr, y_tr, "train")
        m_va = _report(X_va, y_va, "val")
        m_te = _report(X_te, y_te, "test")
        # 特征重要性(顶部 15 个), 用来判断「哪个因子有信息」。
        # sklearn>=1.6 移除了 HistGradientBoosting.feature_importances_, 旧写法静默报错返回 []。
        # 改用 permutation_importance(验证集子采样, 5 次重复)。AUC≈0.5 时各因子重要性≈均匀噪声。
        try:
            from sklearn.inspection import permutation_importance
            _sub = min(len(X_va), 20000)
            _r = permutation_importance(model, X_va[:_sub], y_va[:_sub],
                                        n_repeats=5, random_state=42, n_jobs=1)
            imp = sorted(zip(feats, _r.importances_mean),
                         key=lambda t: -t[1])[:15]
            top_imp = [{"feature": f, "importance": round(float(i), 4)} for f, i in imp]
        except Exception as _e:
            logger.warning("GBDT 特征重要性计算失败: %s", _e)
            top_imp = []
        return {"status": "trained", "model": "HistGradientBoosting",
                "stocks": _prep["stock_count"], "rows": len(df), "n_feats": len(feats),
                "train": m_tr, "val": m_va, "test": m_te, "top_importance": top_imp}

    def online_learning_update(self, new_data: pd.DataFrame,
                                model_path: str = None,
                                lr: float = 0.0001,
                                epochs: int = 3) -> dict:
        """Daily micro-batch fine-tuning on today's new minute data.

        Loads existing model, runs a few gradient steps on new data only,
        and saves back. Prevents catastrophic forgetting via low LR + few epochs.

        Returns training stats or error."""
        import torch, os
        from src.utils.config_loader import get_data_dir
        if new_data is None or len(new_data) < 100:
            return {"status": "insufficient_data", "rows": len(new_data) if new_data is not None else 0}

        if model_path is None:
            model_path = str(get_data_dir() / "models" / "ml_model_minute.pt")

        if not os.path.exists(model_path):
            return {"status": "no_model", "path": model_path}

        try:
            # 过滤停牌/无成交(close<=0)的行: 这些行的 pct_change 会除 0 产生 Inf,
            # 而 Inf 污染标准化(Inf - Inf = NaN) → 预测 NaN → 在线学习每轮静默中止。
            # 训练路径 fetch_minute_data_from_db 已带 WHERE close>0, 此处对齐。
            new_data = new_data[new_data["close"] > 0]

            # ── 特征语义与训练路径 train_minute_model 完全对齐 ──
            # (1) 按 (code, timestamp) 排序: 否则 pct_change/rolling 跨股串价。
            # (2) minute_bars.volume 是「当日累计」, 训练侧 minute_bars_hist 是「每根增量」,
            #     需 diff 对齐(见 ml-training「接入需 diff 对齐」)。amount 非特征, 只 diff volume。
            # (3) 所有 pct_change/rolling 都 groupby(code), 消除原全局 pct_change 串价 bug。
            new_data = new_data.sort_values(["code", "timestamp"])
            new_data["volume"] = (
                new_data.groupby("code")["volume"]
                .transform(lambda x: x.diff().fillna(x).clip(lower=0))
            )

            # Load existing model — 特征顺序与 MINUTE_FEATS 单一事实源一致(12 特征)
            feats = list(MINUTE_FEATS)
            new_data["return_1"] = new_data.groupby("code")["close"].pct_change().fillna(0)
            new_data["return_5"] = new_data.groupby("code")["close"].pct_change(5).fillna(0)
            vol_ma = new_data.groupby("code")["volume"].transform(
                lambda x: x.rolling(20, min_periods=1).mean())
            new_data["vol_ratio"] = new_data["volume"] / (vol_ma + 1)

            # 日度上下文(修复旧 ret_1m/ret_3m 语义)。单日新数据(<2 交易日)下 ret_1d/ret_5d/
            # ret_20d 因 shift(1) 必为 0(中性), 与训练侧 add_minute_daily_context 对齐。
            new_data = FeatureEngineer.add_minute_daily_context(new_data, time_col="timestamp")

            # Prepare features and target
            new_data["target"] = (
                new_data.groupby("code")["close"].shift(-1) > new_data["close"]
            ).astype(float)
            new_data = new_data.dropna(subset=["target"])

            X = new_data[feats].values.astype(np.float32)
            # 防御: 任何残留 Inf/NaN 归零(避免再因异常值中止在线学习)
            X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
            y = new_data["target"].values.astype(np.float32)

            if len(X) < 50:
                return {"status": "insufficient_after_prep", "rows": len(X)}

            # Normalize
            means = X.mean(axis=0)
            stds = X.std(axis=0)
            stds[stds < 1e-8] = 1.0
            X = (X - means) / stds

            # Load model
            model = LSTMPredictor(len(feats), hidden_dim=64, num_layers=2).to(DEVICE)
            state = torch.load(model_path, map_location=DEVICE, weights_only=True)
            model.load_state_dict(state)
            model.train()

            # Fine-tune with very low LR. Use last bar's prediction only (next-bar).
            optimizer = torch.optim.Adam(model.parameters(), lr=lr)
            criterion = torch.nn.BCELoss()
            seq_len = min(200, len(X))
            Xt = torch.tensor(X[-seq_len:]).unsqueeze(0).to(DEVICE)  # (1, seq, feat)
            yt = torch.tensor([y[-1]]).unsqueeze(0).to(DEVICE)  # (1, 1) — next-bar only

            losses = []
            model.train()
            for _ in range(epochs):
                optimizer.zero_grad()
                with torch.no_grad():  # Validate shape before training step
                    test_pred = model(Xt)
                    if test_pred.shape != yt.shape:
                        logger.error("Shape mismatch: pred=%s target=%s — aborting online learning",
                                   tuple(test_pred.shape), tuple(yt.shape))
                        return {"status": "shape_error",
                                "pred_shape": tuple(test_pred.shape),
                                "target_shape": tuple(yt.shape)}
                    if torch.isnan(test_pred).any():
                        logger.error("NaN detected in prediction — aborting online learning")
                        return {"status": "nan_error"}
                pred = model(Xt)
                loss = criterion(pred, yt)
                loss.backward()
                optimizer.step()
                losses.append(round(loss.item(), 6))

            # Save updated model
            torch.save(model.state_dict(), model_path)
            logger.info("Online learning: loss=%.6f→%.6f (%d rows, lr=%.6f)",
                       losses[0], losses[-1], len(X), lr)

            return {"status": "fine_tuned", "rows": len(X),
                    "epochs": epochs, "lr": lr,
                    "loss_start": losses[0], "loss_end": losses[-1]}
        except Exception as e:
            logger.warning("Online learning failed: %s", e)
            return {"status": "error", "error": str(e)[:200]}
