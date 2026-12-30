"""Deep Thinking Engine — from "data-driven" to "reasoning-driven".

Four pillars of judgment enhancement:
1. Counterfactual Monte Carlo — "what's the worst that could happen?"
2. Dual-Brain Adversarial — "convince the skeptic before acting"
3. Bayesian Uncertainty — "knowing what you don't know"
4. Cognitive Audit (Q-Score) — "reward correct logic, not lucky outcomes"

Usage:
    thinker = DeepThinker(llm_client)
    validated_signal = thinker.evaluate(signal, market_context)
"""

import math
import random
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class DeepThinker:
    """Decision-quality enhancement engine for trading signals."""

    def __init__(self, llm_client=None):
        self._llm = llm_client
        self._q_score = 0.0              # Weekly cognitive audit score
        self._q_score_history: list[float] = []  # Last 4 weeks
        self._consecutive_quality_drops = 0
        self._position_multiplier = 1.0   # Cognitive position scaling

    # ================================================================
    # 1. Counterfactual Monte Carlo Simulation
    # ================================================================

    def monte_carlo_risk_check(self, price: float, stop_loss: float,
                                volatility: float = 0.02,
                                n_paths: int = 1000,
                                n_steps: int = 5,
                                risk_threshold: float = 0.20) -> dict:
        """Simulate N random price paths and check worst-case outcomes.

        If >20% of paths hit stop-loss within n_steps, signal is pre-rejected.

        Args:
            price: Current entry price
            stop_loss: Hard stop-loss level
            volatility: Historical vol (daily std of returns)
            n_paths: Number of simulated paths
            n_steps: Minutes ahead to simulate
            risk_threshold: Max fraction of paths allowed to hit stop

        Returns:
            {approved, stop_hit_ratio, worst_path, avg_path, ...}
        """
        # Scale vol to per-minute: daily_vol / sqrt(240 min/day)
        minute_vol = volatility / math.sqrt(240)

        stop_hits = 0
        all_endings = []
        worst_ending = price

        for _ in range(n_paths):
            path = [price]
            for _ in range(n_steps):
                # Geometric Brownian motion step
                drift = 0  # No drift assumption for worst-case
                shock = random.gauss(drift, minute_vol)
                next_price = max(0.01, path[-1] * (1 + shock))  # Clamp to avoid negative prices
                path.append(next_price)
                if next_price <= stop_loss:
                    stop_hits += 1
                    break
            all_endings.append(path[-1])
            worst_ending = min(worst_ending, min(path))

        stop_hit_ratio = stop_hits / n_paths
        approved = stop_hit_ratio <= risk_threshold
        avg_ending = sum(all_endings) / len(all_endings)

        return {
            "approved": approved,
            "stop_hit_ratio": round(stop_hit_ratio, 3),
            "worst_path_ending": round(worst_ending, 2),
            "avg_path_ending": round(avg_ending, 2),
            "paths_simulated": n_paths,
            "reason": (f"蒙特卡洛通过: {stop_hit_ratio:.0%}路径触发止损(阈值{risk_threshold:.0%})"
                       if approved else
                       f"蒙特卡洛拒绝: {stop_hit_ratio:.0%}路径触发止损 > {risk_threshold:.0%}阈值"),
        }

    # ================================================================
    # 2. Dual-Brain Adversarial Validation (Skeptic)
    # ================================================================

    def skeptic_challenge(self, signal: dict,
                           market_context: dict = None) -> dict:
        """The Skeptic must generate 3 counter-arguments before a BUY passes.

        If the Skeptic produces logically coherent counter-arguments,
        the trade is cancelled — recorded as "quality rejection."

        Returns:
            {approved, skeptic_args, quality_rejection, ...}
        """
        symbol = signal.get("symbol", "?")
        direction = signal.get("direction", "")
        reason = signal.get("reason", "")
        confidence = signal.get("confidence", 0.5)
        price = signal.get("price", 0)

        # Only challenge BUY signals (sells are protective)
        if direction != "BUY":
            return {"approved": True, "skeptic_args": [],
                    "reason": "卖出信号无需质疑者审查"}

        # Generate skeptic arguments from market context
        skeptic_args = self._generate_skeptic_arguments(
            symbol, price, confidence, market_context)

        # Evaluate skeptic argument quality
        valid_counter = [a for a in skeptic_args
                        if a.get("strength", "weak") != "weak"]

        if len(valid_counter) >= 2:
            # Two or more valid counter-arguments → BLOCK
            return {
                "approved": False,
                "quality_rejection": True,
                "skeptic_args": skeptic_args,
                "reason": (f"质疑者拦截: {len(valid_counter)}条有效反证 → "
                          f"高质量放弃 ({valid_counter[0]['reason'][:60]})"),
            }
        elif len(valid_counter) == 1:
            # One valid counter → REDUCE confidence
            return {
                "approved": True,
                "quality_rejection": False,
                "confidence_penalty": 0.2,
                "skeptic_args": skeptic_args,
                "reason": f"质疑者部分通过: 1条反证→置信度-20%",
            }
        else:
            # No valid counters → FULL APPROVAL
            return {
                "approved": True,
                "quality_rejection": False,
                "skeptic_args": skeptic_args,
                "reason": "质疑者审查通过 — 无可信反证",
            }

    def _generate_skeptic_arguments(self, symbol: str, price: float,
                                     confidence: float,
                                     context: dict = None) -> list[dict]:
        """Generate 3 specific counter-arguments against a BUY signal."""
        args = []

        # Arg 1: Momentum check — is this a chasing-tops signal?
        if context:
            chg = context.get("change_pct", 0)
            if chg > 3 and confidence > 0.6:
                args.append({
                    "reason": f"{symbol}已涨{chg:+.1f}%，高置信追涨风险大",
                    "strength": "strong" if chg > 5 else "medium",
                    "type": "momentum_chase",
                })

        # Arg 2: Volume quality — is this real buying or noise?
        if context:
            vol_ratio = context.get("vol_ratio", 1.0)
            if vol_ratio < 1.2:
                args.append({
                    "reason": f"{symbol}量比{vol_ratio:.1f}，无量上涨可能是虚假突破",
                    "strength": "strong" if vol_ratio < 0.8 else "medium",
                    "type": "volume_quality",
                })

        # Arg 3: Time-of-day risk
        now = datetime.now().time()
        from datetime import time
        if time(9, 30) <= now <= time(10, 0):
            args.append({
                "reason": "开盘30分钟内波动剧烈，信号可靠性下降",
                "strength": "medium",
                "type": "time_of_day",
            })
        elif time(14, 30) <= now <= time(15, 0):
            args.append({
                "reason": "尾盘急拉可能是诱多出货，需警惕次日低开",
                "strength": "strong",
                "type": "time_of_day",
            })

        # Arg: A股博弈机制 — 涨停接力风险（T+1 下追涨停次日低开套人）
        if context:
            chg = context.get("change_pct", 0)
            if chg > 8.0:
                args.append({
                    "reason": f"{symbol}已涨{chg:+.1f}%逼近涨停，T+1接力风险大（次日可能低开套人）",
                    "strength": "strong",
                    "type": "limit_up_chase",
                })

        # Arg: A股博弈机制 — 解禁减持风险（供给冲击，通常砸盘）
        try:
            from src.data.unlock_fetcher import get_unlock_fetcher
            uf = get_unlock_fetcher()
            risks = uf.check_portfolio_risk([symbol], days=30)
            if risks:
                r = risks[0]
                args.append({
                    "reason": f"{symbol}未来30天解禁{r['market_cap']/1e8:.1f}亿，供给冲击",
                    "strength": "strong",
                    "type": "unlock_risk",
                })
        except Exception:
            pass

        # Arg 4: LLM-based deep analysis (if available)
        if self._llm and len(args) < 3:
            try:
                prompt = (
                    f"你是一位严格的交易审查员。对于以下买入信号，请列出1条"
                    f"具体的、基于逻辑的反对理由（20字以内）:\n"
                    f"标的: {symbol}, 价格: {price}, 置信度: {confidence:.0%}\n"
                    f"不要笼统说'注意风险'，要指出具体的结构性缺陷。"
                )
                response = self._llm.chat(
                    prompt=prompt,
                    system="你是一个严格的交易质疑者。只基于逻辑，不主观臆断。简洁。",
                    temperature=0.2, max_tokens=100,
                    task="deep_thinker",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                )
                if response and len(response) > 5:
                    args.append({
                        "reason": response.strip()[:80],
                        "strength": "medium",
                        "type": "llm_skeptic",
                    })
            except Exception:
                pass

        # Ensure at least 1 default argument
        if not args:
            args.append({
                "reason": f"{symbol}无显著风险信号，但保持警惕",
                "strength": "weak",
                "type": "default_caution",
            })

        return args[:3]

    # ================================================================
    # 3. Bayesian Uncertainty Gating
    # ================================================================

    def uncertainty_gate(self, probability: float, predictions: list[float] = None,
                          min_confidence: float = 0.1) -> dict:
        """Gate trades based on model uncertainty.

        Low std → high conviction → normal execution.
        High std → low conviction → block new positions.

        Args:
            probability: Model's point-estimate probability
            predictions: Optional list of ensemble predictions for std calc
            min_confidence: Minimum abs(prob-0.5) to act

        Returns:
            {approved, uncertainty_level, adjusted_probability, ...}
        """
        if predictions and len(predictions) > 1:
            std = np.std(predictions)
            if np.isnan(std):
                uncertainty = 1.0  # NaN = maximum uncertainty → block trade
            else:
                uncertainty = min(1.0, std / 0.15)
        else:
            # Without ensemble, estimate from prob distance from 0.5
            # Prob close to 0.5 = high uncertainty
            uncertainty = 1.0 - abs(probability - 0.5) * 2

        # Uncertainty classification
        if uncertainty < 0.3:
            level = "low"
            approved = True
            adjustment = 1.0
        elif uncertainty < 0.6:
            level = "medium"
            approved = True
            adjustment = 0.8  # Reduce confidence by 20%
        else:
            level = "high"
            approved = False  # Block new positions in high uncertainty
            adjustment = 0.0

        return {
            "approved": approved,
            "uncertainty_level": level,
            "uncertainty": round(uncertainty, 3),
            "adjusted_probability": round(probability * adjustment, 3)
            if adjustment > 0 else None,
            "reason": (
                f"不确定性{level}: σ={uncertainty:.2f}"
                + (" → 正常执行" if approved else " → 禁止开仓，等待明确方向")
            ),
        }

    # ================================================================
    # 4. Cognitive Audit (Q-Score Weekly Review)
    # ================================================================

    def audit_trade(self, trade: dict) -> dict:
        """Score a single trade decision by logic quality, not just outcome.

        Scoring:
          +1: Disciplined loss (followed rules, market went against)
          +2: Disciplined win (followed rules, market confirmed)
          -1: Undisciplined win (broke rules, got lucky)
          -2: Undisciplined loss (broke rules, lost money — worst)
           0: Neutral / unclear

        Returns scored trade dict.
        """
        followed_rules = trade.get("followed_rules", True)
        profitable = trade.get("pnl", 0) > 0

        if followed_rules and profitable:
            score = 2
            label = "disciplined_win"
        elif followed_rules and not profitable:
            score = 1
            label = "disciplined_loss"
        elif not followed_rules and profitable:
            score = -1
            label = "undisciplined_win"
        else:
            score = -2
            label = "undisciplined_loss"

        trade["q_score"] = score
        trade["q_label"] = label
        return trade

    def weekly_cognitive_audit(self, week_trades: list[dict]) -> dict:
        """Compute weekly Q-score and trigger cognitive downgrade if needed.

        Two consecutive weeks of Q-score decline → position ×0.8.
        """
        if not week_trades:
            return {"q_score": 0, "trend": "flat", "position_multiplier": 1.0,
                    "action": "无交易，维持当前认知水平"}

        # Score each trade
        scored = [self.audit_trade(t) for t in week_trades]
        avg_score = sum(t.get("q_score", 0) for t in scored) / len(scored)

        # Track history
        self._q_score_history.append(avg_score)
        if len(self._q_score_history) > 4:
            self._q_score_history = self._q_score_history[-4:]

        # Detect quality decline (2 consecutive drops)
        self._consecutive_quality_drops = 0
        for i in range(1, len(self._q_score_history)):
            if self._q_score_history[i] < self._q_score_history[i-1]:
                self._consecutive_quality_drops += 1
            else:
                self._consecutive_quality_drops = 0

        # Trigger cognitive downgrade
        if self._consecutive_quality_drops >= 2:
            self._position_multiplier = max(0.5,
                self._position_multiplier * 0.8)
            action = (f"⚠ 认知降级: Q-score连续{self._consecutive_quality_drops}周下降"
                      f" → 仓位×{self._position_multiplier:.1f}")
        elif self._consecutive_quality_drops == 0 and self._position_multiplier < 1.0:
            self._position_multiplier = min(1.0,
                self._position_multiplier * 1.1)
            action = f"✅ 认知恢复: 仓位×{self._position_multiplier:.1f}"
        else:
            action = "维持当前认知水平"

        return {
            "q_score": round(avg_score, 2),
            "trades_audited": len(scored),
            "disciplined_wins": sum(1 for t in scored if t.get("q_label") == "disciplined_win"),
            "disciplined_losses": sum(1 for t in scored if t.get("q_label") == "disciplined_loss"),
            "undisciplined_wins": sum(1 for t in scored if t.get("q_label") == "undisciplined_win"),
            "undisciplined_losses": sum(1 for t in scored if t.get("q_label") == "undisciplined_loss"),
            "trend": ("declining" if self._consecutive_quality_drops >= 2
                     else "improving" if avg_score > 0 else "stable"),
            "position_multiplier": round(self._position_multiplier, 2),
            "action": action,
        }

    # ================================================================
    # 5. Complete Decision Pipeline
    # ================================================================

    def evaluate(self, signal: dict, market_context: dict = None,
                  recent_prices: list[float] = None) -> dict:
        """Full deep thinking evaluation pipeline.

        Signal → Monte Carlo → Skeptic → Uncertainty → Final Decision.
        """
        result = {"original_signal": signal, "approved": True,
                  "quality_rejection": False, "stages": {}}

        direction = signal.get("direction", "")
        if direction != "BUY":
            # Non-BUY signals skip deep evaluation (sells are protective)
            result["reason"] = "非买入信号，跳过深度评估"
            return result

        price = signal.get("price", 0)
        confidence = signal.get("confidence", 0.5)
        stop_loss = signal.get("stop_loss", price * 0.95)

        # Stage 1: Monte Carlo worst-case check
        if recent_prices and len(recent_prices) >= 20:
            returns = np.diff(recent_prices) / recent_prices[:-1]
            vol = float(np.std(returns)) if len(returns) > 0 else 0.02
        else:
            vol = 0.02

        mc = self.monte_carlo_risk_check(price, stop_loss, vol,
                                          n_paths=500, n_steps=5)
        result["stages"]["monte_carlo"] = mc
        if not mc["approved"]:
            result["approved"] = False
            result["reason"] = mc["reason"]
            return result

        # Stage 2: Skeptic adversarial challenge
        skeptic = self.skeptic_challenge(signal, market_context)
        result["stages"]["skeptic"] = skeptic
        if not skeptic["approved"]:
            result["approved"] = False
            result["quality_rejection"] = skeptic.get("quality_rejection", False)
            result["reason"] = skeptic["reason"]
            return result
        if skeptic.get("confidence_penalty"):
            confidence *= (1 - skeptic["confidence_penalty"])

        # Stage 3: Bayesian uncertainty gate
        uncertainty = self.uncertainty_gate(confidence)
        result["stages"]["uncertainty"] = uncertainty
        if not uncertainty["approved"]:
            result["approved"] = False
            result["reason"] = uncertainty["reason"]
            return result

        # All stages passed
        result["adjusted_confidence"] = round(confidence, 3)
        result["reason"] = "深度评估通过: MC+质疑者+不确定性 → 高质量信号"
        return result
