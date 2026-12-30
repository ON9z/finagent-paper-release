"""Strategy recommendation engine.

Integrates multiple strategy signals with market regime awareness,
LLM reasoning, and performance tracking to generate trade recommendations.
"""

from datetime import date
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class Strategist:
    """Multi-strategy recommendation engine.

    Combines signals from multiple strategies (momentum, mean-reversion,
    value, event-driven) with market regime and LLM analysis.

    Usage:
        s = Strategist(llm_client)
        recommendations = s.recommend(market_context)
    """

    # 停用策略白名单: 已判死下线的策略, 权重永久钉在 0.0, 任何学习路径都不得复活。
    #   ml_minute — 分钟模型零 edge 永远猜跌(08-29 核实)
    #   ml_daily  — 日线模型方向预测关闭 AUC 0.496(09-03 核实)
    # 防线: _load_weights(夹 0)、update_strategy_weights(跳过)、decay_weights(跳过)。
    DISABLED_STRATEGIES = frozenset({"ml_minute", "ml_daily"})

    def __init__(self, llm_client=None, voting_method="weighted", min_confidence=0.45):
        self._llm = llm_client
        self.voting_method = voting_method
        self.min_confidence = min_confidence  # Lowered from 0.6 (#11)
        self._strategy_weights = {
            "momentum": 1.0,
            "mean_reversion": 1.0,
            "value_investing": 1.0,
            "event_driven": 1.0,
            "trend_following": 1.0,
            "risk_control": 1.0,
            "confidence_calibration": 1.0,
            "anomaly": 0.6,               # Statistical outliers — lower weight
            "chart_math": 0.8,            # Pattern-based — moderate
            "ai_forming": 0.7,            # Forming patterns — early signal
            "ml_minute": 0.0,             # 分钟模型已判死下线(零edge永远猜跌, 08-29核实)
            "ml_daily": 0.0,              # 日线模型同样下线(方向预测关闭 AUC 0.496, 09-03核实)
            "unknown": 0.8,               # Unclassified signals — conservative
        }
        self._load_weights()  # Restore persisted weights from previous runs

    def _load_weights(self):
        """Load strategy weights from learning_params.yaml if available."""
        try:
            import yaml, os
            path = os.path.join(os.path.dirname(__file__), "..", "..", "config", "learning_params.yaml")
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                saved = data.get("strategy_weights", {})
                for k, v in saved.items():
                    if k in self._strategy_weights:
                        self._strategy_weights[k] = float(v)
                for k in self.DISABLED_STRATEGIES:
                    self._strategy_weights[k] = 0.0  # 停用策略强制归零(防 yaml 残留旧值复活)
                if saved:
                    logger.info("Strategy weights loaded from config", weights=self._strategy_weights)
        except Exception:
            pass  # Non-critical: start with defaults

    def _save_weights(self):
        """Persist strategy weights to learning_params.yaml."""
        try:
            import yaml, os
            path = os.path.join(os.path.dirname(__file__), "..", "..", "config", "learning_params.yaml")
            data = {}
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
            data["strategy_weights"] = {k: round(v, 3) for k, v in self._strategy_weights.items()}
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        except Exception:
            pass  # Non-critical: weights persist in memory for this session

    def update_strategy_weights(self, performance: dict):
        """Update strategy weights based on recent performance.

        Args:
            performance: {strategy_name: {"win_rate": float, "sharpe": float, ...}}
        """
        for name, perf in performance.items():
            if name in self.DISABLED_STRATEGIES:
                continue  # 停用策略: 学习循环不得复活
            if name in self._strategy_weights:
                win_rate = perf.get("win_rate", 0.5)
                sharpe = perf.get("sharpe", 0.0)
                # Weight = 1.0 base + performance adjustment (stays at 1.0 for neutral)
                weight = 1.0 + 0.5 * (win_rate - 0.5) + 0.2 * sharpe
                weight = max(0.2, min(3.0, weight))
                self._strategy_weights[name] = weight
        logger.info("Strategy weights updated", weights=self._strategy_weights)
        # Persist weights so they survive orchestrator reinstantiation
        self._save_weights()

    def recommend(
        self,
        market_context: dict,
        regime: str = "RANGING",
        signals: Optional[list[dict]] = None,
        top_n: int = 5,
    ) -> dict:
        """Generate trade recommendations.

        Args:
            market_context: Dict with market data summary.
            regime: Current market regime.
            signals: Pre-generated strategy signals (optional).
            top_n: Number of recommendations to return.

        Returns:
            {
                "recommendations": [...],
                "reasoning": str,
                "risk_level": str,
                "confidence": float,
            }
        """
        # ── Dynamic min_confidence by regime (replaces flat 0.45) ──
        regime_min_conf = {
            "STRONG_BULL": 0.65,   # Bull market: require higher conviction
            "WEAK_BULL": 0.55,
            "RANGING": 0.50,       # Sideways: moderate threshold
            "WEAK_BEAR": 0.45,     # Bear market: lower bar (defensive signals matter)
            "STRONG_BEAR": 0.40,   # Deep bear: capture rare reversal opportunities
        }
        dynamic_min_conf = regime_min_conf.get(regime, self.min_confidence)

        # Adjust strategy weights for regime
        regime_weights = {
            "STRONG_BULL": {"momentum": 1.5, "mean_reversion": 0.5,
                           "value_investing": 1.0, "event_driven": 1.2,
                           "trend_following": 1.5, "risk_control": 0.8,
                           "confidence_calibration": 1.0},
            "WEAK_BULL": {"momentum": 1.3, "mean_reversion": 0.7,
                         "value_investing": 1.0, "event_driven": 1.0,
                         "trend_following": 1.3, "risk_control": 0.9,
                         "confidence_calibration": 1.0},
            "RANGING": {"momentum": 0.7, "mean_reversion": 1.4,
                       "value_investing": 1.0, "event_driven": 0.8,
                       "trend_following": 0.7, "risk_control": 1.0,
                       "confidence_calibration": 1.0},
            "WEAK_BEAR": {"momentum": 0.4, "mean_reversion": 1.2,
                         "value_investing": 1.3, "event_driven": 0.6,
                         "trend_following": 0.4, "risk_control": 1.3,
                         "confidence_calibration": 1.0},
            "STRONG_BEAR": {"momentum": 0.2, "mean_reversion": 0.8,
                           "value_investing": 1.5, "event_driven": 0.4,
                           "trend_following": 0.2, "risk_control": 1.5,
                           "confidence_calibration": 1.0},
        }

        regime_w = regime_weights.get(regime)
        if regime_w is None:
            logger.warning(f"Unknown regime '{regime}', falling back to RANGING weights")
            regime_w = regime_weights["RANGING"]

        # Score and rank signals
        scored_signals = []
        if signals:
            for sig in signals:
                strategy = sig.get("strategy_name", "unknown")
                base_weight = self._strategy_weights.get(strategy, 1.0)
                regime_adjust = regime_w.get(strategy, 1.0)
                confidence = sig.get("confidence", 0.5)

                if self.voting_method == "voting":
                    # Voting mode: each strategy gets equal vote, diversity bonus for unique symbols
                    combined_score = confidence * regime_adjust  # No weight multiplier
                    # Boost signals from strategies with fewer representatives (anti-crowding)
                    same_strat = sum(1 for s in signals if s.get("strategy_name") == strategy)
                    if same_strat > 0:
                        combined_score *= (1.0 + 1.0 / same_strat)  # Diversity bonus
                else:
                    # Weighted mode (default): strategy performance weights apply
                    combined_score = confidence * base_weight * regime_adjust

                if combined_score >= dynamic_min_conf:
                    scored_signals.append({
                        **sig,
                        "combined_score": round(combined_score, 3),
                    })

            scored_signals.sort(key=lambda x: x["combined_score"], reverse=True)

        # Filter to top N
        top_recommendations = scored_signals[:top_n]

        # Generate reasoning via LLM
        reasoning = ""
        if self._llm and top_recommendations:
            reasoning = self._generate_reasoning(top_recommendations, market_context, regime)

        # Risk level
        risk_level = self._assess_risk_level(regime, top_recommendations)

        return {
            "recommendations": top_recommendations,
            "reasoning": reasoning or self._default_reasoning(top_recommendations, regime),
            "risk_level": risk_level,
            "confidence": round(
                np.mean([s.get("combined_score", 0) for s in top_recommendations])
                if top_recommendations else 0, 3
            ),
        }

    def _generate_reasoning(
        self, recommendations: list[dict], context: dict, regime: str
    ) -> str:
        """Generate LLM reasoning for recommendations."""
        try:
            recs_text = "\n".join(
                f"- {r['symbol']} {r['direction']}: "
                f"strategy={r.get('strategy_name','')}, "
                f"confidence={r.get('confidence',0):.2f}, "
                f"reason={r.get('reason','')}"
                for r in recommendations[:5]
            )

            prompt = f"""当前市场状态: {regime}
推荐信号:
{recs_text}

请简要分析这些交易信号的合理性（100字以内），指出最值得关注的1-2个机会。"""

            return self._llm.chat(
                prompt=prompt,
                system="你是A股量化分析师。请简洁专业地分析交易信号。",
                temperature=0.3,
                max_tokens=300,
                task="strategist",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
            )
        except Exception as e:
            logger.warning("LLM reasoning failed", error=str(e))
            return ""

    def _default_reasoning(self, recommendations: list[dict], regime: str) -> str:
        """Generate default reasoning without LLM."""
        if not recommendations:
            return f"当前市场状态为{regime}，暂无符合置信度要求的交易信号。建议观望。"

        n_buy = sum(1 for r in recommendations if r.get("direction") == "BUY")
        n_sell = sum(1 for r in recommendations if r.get("direction") == "SELL")
        return (
            f"当前市场状态为{regime}，共筛选出{len(recommendations)}个信号"
            f"（买入{n_buy}个，卖出{n_sell}个）。"
            f"建议关注综合得分最高的信号。"
        )

    def _assess_risk_level(self, regime: str, recommendations: list[dict]) -> str:
        """Assess overall risk level."""
        if regime in ("STRONG_BULL", "WEAK_BULL"):
            return "low" if len(recommendations) > 0 else "medium-low"
        elif regime == "RANGING":
            return "medium"
        elif regime == "WEAK_BEAR":
            return "medium-high"
        else:
            return "high"

    def decay_weights(self, performance: dict[str, float],
                      benchmark_sharpe: float = 0.0) -> dict[str, float]:
        """Apply time-decay to strategy weights based on recent performance.

        Underperforming strategies (< benchmark) decay 2% daily.
        Outperforming strategies gain 0.5% daily.
        Weights are re-normalized to sum to len(weights).

        Args:
            performance: {strategy_name: recent_sharpe_ratio}
            benchmark_sharpe: Threshold — below this = underperforming.

        Returns:
            Updated + normalized strategy weights.
        """
        for name in self._strategy_weights:
            if name in self.DISABLED_STRATEGIES:
                continue  # 停用策略: 不做 decay, 不被 floor 0.1 拉回
            score = performance.get(name)
            if score is None:
                # Strategy has no recent trades — skip decay (no data = no evidence)
                continue
            if score < benchmark_sharpe:
                self._strategy_weights[name] *= 0.98   # -2% daily for underperformers
            else:
                self._strategy_weights[name] *= 1.005  # +0.5% daily for performers
            # Floor: never drop below 0.1 (keeps strategy alive for recovery)
            self._strategy_weights[name] = max(0.1, self._strategy_weights[name])
            # Ceiling: never exceed 3.0 (prevents single-strategy dominance)
            self._strategy_weights[name] = min(3.0, self._strategy_weights[name])

        # Renormalize so sum = len (average weight = 1.0)
        total = sum(self._strategy_weights.values())
        n = len(self._strategy_weights)
        if total > 0:
            scale = n / total
            self._strategy_weights = {k: round(v * scale, 3)
                                      for k, v in self._strategy_weights.items()}

        return dict(self._strategy_weights)
