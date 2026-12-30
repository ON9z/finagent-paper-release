"""ML Model Predictor — connects trained models to live trading signals.

Loads trained models and generates predictions for:
- Daily model: next-day direction probability
- Minute model: next-bar direction probability

Predictions are weighted and added as signal sources to the daemon.
"""

import os
import numpy as np
import pandas as pd
import torch
from typing import Optional

from src.ml.trainer import LSTMPredictor, FeatureEngineer, DEVICE, MINUTE_FEATS
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


DAILY_MODEL_PATH = r"<EXCLUDED_DATA_ROOT>\models\ml_model_real.pt"  # train_on_real_data 重训的日线模型
MINUTE_MODEL_PATH = r"<EXCLUDED_DATA_ROOT>\models\ml_model_minute.pt"

# ══ 分钟模型已判死下线(2026-08-29) ══
# 08-29 诚实指标核实: test_acc 0.587 == 基线 0.5874(下一 bar 下跌占比) → edge=-0.0,
# MCC=0.0035, balanced_acc=0.5001。模型是「永远猜跌」退化分类器(预测下跌 99.51%),
# 测试期 58.8% 的 bar 是下跌 → 光靠「永远猜跌」就拿 0.588, 无任何方向技能。
# 后果: intelligent_sell Rule1 把 conf<0.45 当「模型看空→逻辑止损」, 退化模型让它在
# 每个持仓每 cycle 都触发卖 = 卖飞根因。故下线(不加载), 留模型文件供特征补全后重训。
MINUTE_MODEL_ENABLED = False

# ══ 日线模型同样下线(2026-09-03) ══
# 08-28 结论「方向预测关闭」: 重训 GBDT AUC 0.496=掷硬币, 四种题面(绝对/超额/横截面/分钟)全死。
# 分钟 08-29 已下线; 日线 ml_daily 却仍 0.7 接线 + train_on_real_data 每天读 stock_daily_qfq
# 7450 只重训 → post_market 卡 4h(09-03 15:05→19:22 watchdog 判 HUNG 杀)。故同样下线:
# 不加载、不重训, 权重归零。compute_daily_factors 保留(RadarEngine 用其因子, 非训练)。
DAILY_MODEL_ENABLED = False


class MLPredictor:
    """Load trained models and generate trading signals."""

    def __init__(self):
        self.daily_model: Optional[LSTMPredictor] = None
        self.minute_model: Optional[LSTMPredictor] = None
        self.daily_ready = False
        self.minute_ready = False
        self._norm_means = None  # Daily model normalization stats
        self._norm_stds = None
        self._minute_norm_means = None  # Minute model normalization stats
        self._minute_norm_stds = None
        self._load_models()

    def _load_models(self):
        """Load trained models from disk — auto-detect architecture from saved state."""
        # Load daily model (LSTM, 3-layer, 128-hidden, features from state)
        if DAILY_MODEL_ENABLED and os.path.exists(DAILY_MODEL_PATH):
            try:
                state = torch.load(DAILY_MODEL_PATH, map_location=DEVICE, weights_only=True)
                self.daily_model = self._build_from_state(state, "daily")
                self.daily_model.load_state_dict(state)
                self.daily_model.eval()
                # Load normalization stats from training
                # 实际 meta 文件名是 ".meta.json"(如 ml_model_real.meta.json), 非 "_meta.json"
                meta_path = DAILY_MODEL_PATH.replace(".pt", ".meta.json")
                if os.path.exists(meta_path):
                    import json as _json
                    meta = _json.load(open(meta_path))
                    self._norm_means = meta.get("feature_means")
                    self._norm_stds = meta.get("feature_stds")
                self.daily_ready = True
                logger.info("Daily model loaded: %s", DAILY_MODEL_PATH)
            except Exception as e:
                logger.warning("Daily model load failed: %s", e)
        else:
            logger.info("Daily model not loaded (方向预测关闭 AUC 0.496, 2026-09-03)")

        # Load minute model (12-feature, trained by train_minute_model; MINUTE_FEATS)
        # 注意: ml_model_real.pt 是日线模型, 不能当分钟模型用
        if not MINUTE_MODEL_ENABLED:
            logger.info("Minute model disabled (zero-edge 永远猜跌, 2026-08-29 verified)")
        elif os.path.exists(MINUTE_MODEL_PATH):
            try:
                state = torch.load(MINUTE_MODEL_PATH, map_location=DEVICE, weights_only=True)
                self.minute_model = self._build_from_state(state, "minute")
                self.minute_model.load_state_dict(state)
                self.minute_model.eval()
                # Load minute normalization stats (落盘于 train_minute_model 的 feature_means/stds)
                m_meta_path = MINUTE_MODEL_PATH.replace(".pt", ".meta.json")
                if os.path.exists(m_meta_path):
                    import json as _json
                    _mmeta = _json.load(open(m_meta_path))
                    self._minute_norm_means = _mmeta.get("feature_means")
                    self._minute_norm_stds = _mmeta.get("feature_stds")
                self.minute_ready = True
                logger.info("Minute model loaded: %s", MINUTE_MODEL_PATH)
            except Exception as e:
                logger.warning("Minute model load failed: %s", e)

    @staticmethod
    def _build_from_state(state: dict, label: str) -> LSTMPredictor:
        """Infer model architecture from saved state_dict."""
        # Get input_dim from lstm.weight_ih_l0 shape: (hidden*4, input_dim)
        w0 = state.get("lstm.weight_ih_l0")
        if w0 is not None:
            input_dim = w0.shape[1]
        else:
            input_dim = 17 if label == "daily" else 8
        # Get hidden_dim from lstm.weight_ih_l0 shape: (hidden*4, input_dim)
        if w0 is not None:
            hidden_dim = w0.shape[0] // 4
        else:
            hidden_dim = 128 if label == "daily" else 64
        # Read num_layers from metadata (primary), fall back to counting state keys
        num_layers = None
        _mpath = DAILY_MODEL_PATH if label == "daily" else MINUTE_MODEL_PATH
        meta_path = _mpath.replace(".pt", ".meta.json")
        try:
            import json as _j
            if os.path.exists(meta_path):
                meta = _j.load(open(meta_path))
                num_layers = meta.get("num_layers")
        except Exception:
            pass
        if num_layers is None:
            num_layers = sum(1 for k in state if k.startswith("lstm.weight_ih_l")) or (3 if label == "daily" else 2)
        logger.info("Auto-detected %s model: in=%d hidden=%d layers=%d", label, input_dim, hidden_dim, num_layers)
        return LSTMPredictor(input_dim, hidden_dim=hidden_dim, num_layers=num_layers).to(DEVICE)

    def predict_daily(self, df: pd.DataFrame) -> Optional[float]:
        """Predict P(未来3日跑赢同板块) for a stock(超额收益方向, 2026-08-28 起)。

        注: 旧实现目标是「绝对涨跌方向」, 已改「超额收益方向」(见 compute_target_excess)。
        故返回值是「跑赢板块」概率, 不是「上涨」概率。下游需按此语义解读。
        Args: df = DataFrame with OHLCV columns for one stock (need 60+ rows)
        Returns: probability 0-1, or None if insufficient data."""
        if not self.daily_ready or df is None or len(df) < 20:
            return None
        try:
            fe = FeatureEngineer()
            df = fe.compute_all(df)
            feats = fe.get_feature_columns(df)
            if not feats:
                return None
            X = df[feats].values[-10:].astype(np.float32)  # Last 10 bars
            X = np.nan_to_num(X, 0)
            # Use training normalization stats (not per-sample stats)
            if self._norm_means is not None and self._norm_stds is not None:
                means = np.array(self._norm_means[:X.shape[1]], dtype=np.float32)
                stds = np.array(self._norm_stds[:X.shape[1]], dtype=np.float32)
                stds[stds < 1e-8] = 1.0
                X = (X - means) / stds
            else:
                # Fallback: per-sample normalization (less accurate)
                X = (X - X.mean()) / (X.std() + 1e-8)
            Xt = torch.tensor(X.reshape(1, 10, -1)).to(DEVICE)
            with torch.no_grad():
                prob = self.daily_model(Xt).item()
            return round(prob, 3)
        except Exception:
            return None

    def predict_minute(self, df: pd.DataFrame) -> Optional[float]:
        """Predict next-bar direction from minute data (12 features, 与 train_minute_model 一致)."""
        if not self.minute_ready or df is None or len(df) < 20:
            return None
        try:
            # 特征顺序与 train_minute_model 的 MINUTE_FEATS 单一事实源一致(12 特征)
            feats_cols = list(MINUTE_FEATS)
            for c in feats_cols:
                if c not in df.columns:
                    df[c] = 0
            # volume 语义对齐: minute_bars 存当日累计量, 训练侧是每根5min增量
            # 按日分组 diff 转增量(否则归一化统计错位, 预测失真)
            if "timestamp" in df.columns:
                _date = df["timestamp"].astype(str).str[:10]
                df["volume"] = df.groupby(_date)["volume"].diff().fillna(df["volume"]).clip(lower=0)
            df["return_1"] = df["close"].pct_change().fillna(0)
            df["return_5"] = df["close"].pct_change(5).fillna(0)
            df["vol_ratio"] = df["volume"] / (df["volume"].rolling(20, min_periods=1).mean() + 1)
            # 日度上下文(修复旧 ret_1m/ret_3m 语义: 84/252 bar 按 bar 数算 ≈1.75/5.25 天)
            df = FeatureEngineer.add_minute_daily_context(df, time_col="timestamp")
            X = df[feats_cols].values[-20:].astype(np.float32)
            X = np.nan_to_num(X, 0)
            # 优先用训练归一化统计; 无则回退 per-sample(与 train_minute_model 一致)
            if self._minute_norm_means is not None and self._minute_norm_stds is not None:
                _means = np.array(self._minute_norm_means[:X.shape[1]], dtype=np.float32)
                _stds = np.array(self._minute_norm_stds[:X.shape[1]], dtype=np.float32)
                _stds[_stds < 1e-8] = 1.0
                X = (X - _means) / _stds
            else:
                X = (X - X.mean()) / (X.std() + 1e-8)
            Xt = torch.tensor(X.reshape(1, 20, -1)).to(DEVICE)
            with torch.no_grad():
                prob = self.minute_model(Xt).item()
            return round(prob, 3)
        except Exception:
            return None

    def predict_with_asset_type(self, df: pd.DataFrame, symbol: str,
                                asset_type: str = "stock") -> Optional[float]:
        """复用分钟模型预测, ETF 时注入板块情绪温度修正。

        ETF 短期走势 ~70% 由跟踪板块/指数决定, 30% 自身流动性。
        模型已捕捉量价模式, 此处仅注入板块环境信息。

        Args:
            df: 分钟数据 DataFrame (OHLCV)
            symbol: 标的代码
            asset_type: 'stock' 或 'etf'
        Returns: 修正后的概率 0-1
        """
        base_prob = self.predict_minute(df)
        if base_prob is None:
            return None

        if asset_type == "etf":
            # 板块情绪温度 (-0.2 ~ +0.2), 基于 ETF 自身当日涨跌幅
            sector_bonus = self._get_etf_sector_momentum(symbol)
            adjusted = base_prob * (1 + sector_bonus)
            return round(np.clip(adjusted, 0.0, 1.0), 3)

        return base_prob

    def _get_etf_sector_momentum(self, symbol: str) -> float:
        """计算 ETF 板块情绪温度 (-0.2 ~ +0.2)。

        用 ETF 自身实时涨跌幅作为板块强度代理:
          涨 > 0.5%  → +0.10 ~ +0.15 (领涨)
          震荡 -0.2%~+0.5% → 0
          跌 < -0.5% → -0.10 ~ -0.15 (领跌)
        """
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True)
            quotes = sc.get_stock_quotes([symbol])
            if quotes is not None and len(quotes) > 0:
                chg = float(quotes.iloc[0]["change_pct"])
                if chg > 0.5:
                    # 强势领涨: 线性映射 0.5%→+0.10, 2%→+0.15
                    return min(0.15, 0.10 + (chg - 0.5) * 0.033)
                elif chg < -0.5:
                    # 弱势领跌: 线性映射 -0.5%→-0.10, -2%→-0.15
                    return max(-0.15, -0.10 + (chg + 0.5) * 0.033)
                else:
                    return 0.0
        except Exception:
            pass
        return 0.0

    def generate_signals(self, quotes_df, daily_data: dict = None) -> list[dict]:
        """Generate ML-based trading signals from current market data.
        Uses real minute data from collector — never feeds garbage input."""
        signals = []
        if quotes_df is None or len(quotes_df) == 0:
            return signals

        # Minute predictions — use real minute data from collector
        if self.minute_ready:
            try:
                from src.ml.minute_collector import MinuteBarCollector
                collector = MinuteBarCollector()
            except Exception:
                collector = None

            for _, r in quotes_df.head(50).iterrows():
                code = str(r["code"])
                chg = float(r.get("change_pct", 0))
                if abs(chg) < 1.0:
                    continue
                # Use real minute data if available, skip otherwise
                if collector is not None:
                    try:
                        # minute_bars 本就是 5 分钟粒度(每天48 bars), 与训练侧(akshare 5min)对齐;
                        # days=30 保证 ret_20d(过去20个已完成交易日)有足够历史(旧 days=2 仅96 bars → 恒 0)
                        min_df = collector.get_minute_data(code, days=30)
                        if min_df is not None and len(min_df) >= 20:
                            is_etf = code[0] in ("1", "5")
                            asset_type = "etf" if is_etf else "stock"
                            prob = self.predict_with_asset_type(min_df, code, asset_type)
                        else:
                            continue
                    except Exception:
                        continue
                else:
                    continue
                if prob is not None and abs(prob - 0.5) > 0.08:
                    direction = "BUY" if prob > 0.5 else "SELL"
                    signals.append({
                        "source": "ml_minute", "symbol": code,
                        "name": str(r.get("name", code)), "code": code,
                        "direction": direction, "price": float(r["price"]),
                        "confidence": abs(prob - 0.5) * 1.5, "priority": 0.5,
                        "reason": f"🤖分钟模型{'看多' if prob>0.5 else '看空'}({prob:.0%})",
                        "score": abs(prob - 0.5) * 1.2,
                    })
                if len(signals) >= 3:
                    break

        # Daily predictions for held positions
        # 注(2026-08-28): 日线模型目标已改「超额收益方向」, prob = P(未来3日跑赢同板块),
        # 而非「P(上涨)」。故这里 direction/reason 语义是「相对强弱」不是「涨跌」。
        # ⚠ 该模型 AUC≈0.50(≈掷硬币), 此信号近乎随机, 见 /ml-training 结论。
        if self.daily_ready and daily_data:
            for code, df in list(daily_data.items())[:10]:
                prob = self.predict_daily(df)
                if prob is not None and abs(prob - 0.5) > 0.1:
                    direction = "BUY" if prob > 0.5 else "SELL"
                    signals.append({
                        "source": "ml_daily", "symbol": code, "name": code, "code": code,
                        "direction": direction, "price": 0,
                        "confidence": abs(prob - 0.5) * 1.3, "priority": 0.6,
                        "reason": f"🤖日线模型{'跑赢板块' if prob>0.5 else '跑输板块'}({prob:.0%})",
                        "score": abs(prob - 0.5) * 1.0,
                    })

        return signals
