"""End-of-day reflection and learning system.

Compares trading decisions to actual market outcomes,
extracts lessons learned, and updates the agent's memory.
"""

import json
from datetime import date, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class Reflector:
    """End-of-day reflection engine.

    Reviews today's decisions, compares to outcomes,
    and extracts actionable lessons.

    Usage:
        r = Reflector(llm_client, memory_system)
        lessons = r.reflect(today_decisions, market_outcomes)
    """

    def __init__(self, llm_client=None, memory_system=None):
        self._llm = llm_client
        self._memory = memory_system

    def reflect_daily(
        self,
        target_date: date,
        decisions: list[dict],
        market_data: dict,
        portfolio_performance: dict,
        filled_orders: Optional[set] = None,
        tn_horizon_days: int = 3,
    ) -> list[dict]:
        """Daily reflection on trading decisions.

        Args:
            target_date: Trading date.
            decisions: List of agent decisions made today.
            market_data: Market outcomes for today.
            portfolio_performance: Portfolio performance metrics.
            filled_orders: Set of (symbol, direction) tuples actually executed
                today — 补② 用于剔除未成交样本, 让 trade_decision 学习只吃成交级反馈.
            tn_horizon_days: T+N 前瞻回填的持有天数(默认 T+3). 决定 check_date.

        Returns:
            List of lesson dicts to store in memory.
        """
        lessons = []

        # T+N: 记录信号日 + 到期日, 供 backfill_tn_outcomes 前瞻回填真实盈亏
        signal_date = target_date.isoformat()
        check_date = (target_date + timedelta(days=tn_horizon_days)).isoformat()

        # 1. Analyze each decision
        for decision in decisions:
            analysis = self._analyze_decision(
                decision, market_data,
                filled_orders=filled_orders,
                signal_date=signal_date,
                check_date=check_date,
            )
            if analysis:
                lessons.append(analysis)

        # 2. Overall performance reflection
        performance_lesson = self._reflect_performance(
            target_date, portfolio_performance
        )
        if performance_lesson:
            lessons.append(performance_lesson)

        # 3. Market pattern observation
        pattern = self._observe_patterns(target_date, market_data)
        if pattern:
            lessons.append(pattern)

        # 4. LLM deep reflection (weekly)
        if target_date.weekday() == 4:  # Friday
            weekly = self._weekly_deep_reflection(target_date, lessons)
            if weekly:
                lessons.append(weekly)

        # Store lessons in memory (deduplicated)
        if self._memory:
            for lesson in lessons:
                try:
                    self._memory.smart_remember(
                        category=lesson.get("category", "lesson_learned"),
                        content=lesson.get("content", ""),
                        context=lesson.get("context", "{}"),
                        outcome=lesson.get("outcome", "neutral"),
                        importance=lesson.get("importance", 0.5),
                        date=target_date.isoformat(),
                    )
                except Exception as e:
                    logger.warning("Failed to store lesson", error=str(e))

        logger.info("Reflection complete", lessons=len(lessons))
        return lessons

    def _analyze_decision(
        self,
        decision: dict,
        market_data: dict,
        filled_orders: Optional[set] = None,
        signal_date: Optional[str] = None,
        check_date: Optional[str] = None,
    ) -> Optional[dict]:
        """Analyze a single trading decision against outcomes with quality metrics.

        T+N 前瞻(2026-08-21): 对错不再用当日涨跌判定(A股 T+1 当日不能卖, 当日涨跌
        不能代表真实盈亏), 而是先记 outcome="pending" + check_date, 由
        ``AgentMemory.backfill_tn_outcomes`` 在 T+N 到期后回填真实盈亏。
        """
        symbol = decision.get("symbol", "")
        direction = decision.get("direction", "")
        confidence = decision.get("confidence", 0.5)
        reason = decision.get("reason", "")

        # 补②: 是否实际成交(信号级 vs 成交级分轨)
        executed = bool(filled_orders and (symbol, direction) in filled_orders)
        entry_price = decision.get("price") or decision.get("entry_price") or 0

        # Find actual outcome for this symbol (same-day, informational only)
        actual_change = market_data.get("changes", {}).get(symbol, 0)

        # Same-day quality (仅用于 initial importance 加权, 不写入 outcome)
        if direction == "BUY":
            correct = actual_change > 0
            quality = "strong" if actual_change > 2 else ("weak" if actual_change > 0 else "wrong")
        elif direction == "SELL":
            correct = actual_change < 0
            quality = "strong" if actual_change < -2 else ("weak" if actual_change < 0 else "wrong")
        else:
            return None

        # Importance weighting: consider both confidence gap and magnitude
        importance = 0.3
        if confidence > 0.7 and not correct:
            importance = 0.8  # Overconfident error
        elif confidence > 0.7 and correct and quality == "strong":
            importance = 0.7  # Correct high-conviction call — reinforce
        elif confidence < 0.3 and correct:
            importance = 0.6  # Low confidence right → explore why
        elif confidence > 0.5 and quality == "wrong":
            importance = 0.7  # Any wrong call with medium+ confidence

        # 未成交样本降权: 没有真实资金下注, 学习价值低(补②)
        if not executed:
            importance = min(importance, 0.35)

        # outcome 先挂 pending, 等 T+N 回填再定 profitable/loss
        outcome = "pending"

        exec_tag = "已成交" if executed else "未成交"
        content = (
            f"{direction} {symbol}: "
            f"置信度{confidence:.0%}, 信号日{actual_change:+.2f}%, "
            f"{exec_tag}, 结果: 待T+N确认."
        )
        if reason:
            content += f" 理由: {reason[:80]}"

        return {
            "category": "trade_decision",
            "content": content,
            "context": json.dumps({
                "symbol": symbol, "direction": direction,
                "confidence": confidence, "actual_change": actual_change,
                "quality": quality, "reason": reason[:100] if reason else "",
                "executed": executed,
                "signal_date": signal_date, "check_date": check_date,
                "entry_price": entry_price,
            }, ensure_ascii=False),
            "outcome": outcome,
            "importance": importance,
        }

    def _reflect_performance(
        self, target_date: date, performance: dict
    ) -> Optional[dict]:
        """Reflect on overall portfolio performance.
        daily_return_pct is in percentage points (e.g. 5.2 = +5.2%)."""
        daily_return = performance.get("daily_return_pct", 0)
        total_return = performance.get("return_pct", 0)

        # Skip if no real performance data
        if not performance or (abs(daily_return) < 0.01 and abs(total_return) < 0.01):
            return None

        # Importance: 5% daily move = 1.0 importance (percentage points convention)
        importance = min(0.9, abs(daily_return) / 5.0) if abs(daily_return) > 0.01 else 0.15

        if daily_return > 0.001:
            content = (
                f"盈利日: +{daily_return:.2f}%. "
                f"累计: {total_return:+.2f}%. "
                f"盈利来源需复盘确认可持续性。"
            )
            outcome = "profitable"
        elif daily_return < -0.001:
            content = (
                f"亏损日: {daily_return:.2f}%. "
                f"累计: {total_return:+.2f}%. "
                f"检查是否触及止损线，评估是否需要降低仓位。"
            )
            outcome = "loss"
        else:
            return None  # Truly flat day → don't store noise

        return {
            "category": "lesson_learned",
            "content": content,
            "context": json.dumps({"performance": performance}, ensure_ascii=False),
            "outcome": outcome,
            "importance": importance,
        }

    def _observe_patterns(
        self, target_date: date, market_data: dict
    ) -> Optional[dict]:
        """Observe market patterns for memory."""
        regime = market_data.get("regime", "")
        sentiment = market_data.get("sentiment", "")
        northbound = market_data.get("northbound_net")

        if northbound is not None and northbound != 0:
            content = (
                f"Market observation: regime={regime}, sentiment={sentiment}, "
                f"northbound net flow={northbound:.1f}亿"
            )
        else:
            content = (
                f"Market observation: regime={regime}, sentiment={sentiment}"
            )

        return {
            "category": "market_observation",
            "content": content,
            "context": json.dumps({
                "regime": regime, "sentiment": sentiment,
                "northbound": northbound,
            }, ensure_ascii=False),
            "outcome": "neutral",
            "importance": 0.4,  # Daily observation — survives cleanup (threshold=0.35)
        }

    def _weekly_deep_reflection(
        self, target_date: date, week_lessons: list[dict]
    ) -> Optional[dict]:
        """Generate deep weekly reflection using LLM."""
        if not self._llm or not week_lessons:
            return None

        try:
            lessons_text = "\n".join(
                f"- {l.get('content', '')}" for l in week_lessons[:20]
            )

            prompt = f"""以下是本周的交易教训和市场观察：

{lessons_text}

请总结本周最重要的3条经验教训，以及下周应该注意的风险点。用中文，简洁。"""

            reflection = self._llm.chat(
                prompt=prompt,
                system="你是一位经验丰富的A股交易员。请总结交易经验教训。",
                temperature=0.3,
                max_tokens=500,
                task="reflector",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
            )

            # ★ #206（2026-10-14，静默失败片）: 空响应 ⇒ ⛔ 不落库。
            #   `chat()` 可能合法返回空串(见 `llm_client.py:238`「内容为空串 ⇒ 调用方必炸」);
            #   原实现会 `smart_remember` 一条**只有标题的**教训(content 退化成
            #   "Weekly reflection (date):\n" 一行) ⇒ 污染 lesson_learned 记忆。
            #   与下面 `except` 同路: 返回 None(调用方 `if weekly:` 会跳过 ⇒ ⛔ 不写)。
            if not (reflection or "").strip():
                logger.warning("Weekly reflection LLM 返回空/空白 ⇒ 跳过落库 (#206)")
                return None

            return {
                "category": "lesson_learned",
                "content": f"Weekly reflection ({target_date}):\n{reflection}",
                "context": json.dumps({"week": str(target_date)}, ensure_ascii=False),
                "outcome": "neutral",
                "importance": 0.9,
            }
        except Exception as e:
            logger.warning("Weekly reflection failed", error=str(e))
            return None

    def compute_signal_accuracy(
        self,
        signals: list[dict],
        outcomes: dict[str, float],
        window_days: int = 30,
    ) -> dict:
        """⚠️ 已废弃(08-27), 勿再接线 — 用 ``AgentMemory.compute_tn_signal_accuracy``。

        废弃原因: 调用方传的 ``outcomes`` 是生成这批 ``signals`` 的**同一个当日快照**的
        change_pct。动量信号的产生条件就是"当日涨", 判 ``BUY and actual>0`` 恒真 →
        输出恒为 100%, 是同义反复不是测量; 且曾被喂进 ``update_strategy_weights``,
        每天给动量策略一个假满分。实测真口径(T+3 回填)仅 37.5%。
        保留仅为兼容, 新代码一律走 T+N 版本。

        Args:
            signals: Historical signals with symbol, direction, date.
            outcomes: {symbol: actual_return} for comparison.
            window_days: Rolling window for accuracy.

        Returns:
            {
                "overall_accuracy": float,
                "buy_accuracy": float,
                "sell_accuracy": float,
                "by_confidence": {high: float, medium: float, low: float},
            }
        """
        if not signals:
            return {"overall_accuracy": 0, "buy_accuracy": 0, "sell_accuracy": 0,
                    "by_confidence": {}}

        correct = 0
        buy_correct = 0
        buy_total = 0
        sell_correct = 0
        sell_total = 0
        conf_bins = {"high": [0, 0], "medium": [0, 0], "low": [0, 0]}

        for sig in signals:
            symbol = sig.get("symbol", "")
            direction = sig.get("direction", "")
            confidence = sig.get("confidence", 0.5)
            actual = outcomes.get(symbol, 0)

            is_correct = (
                (direction == "BUY" and actual > 0) or
                (direction == "SELL" and actual < 0)
            )

            if is_correct:
                correct += 1

            if direction == "BUY":
                buy_total += 1
                if is_correct:
                    buy_correct += 1
            elif direction == "SELL":
                sell_total += 1
                if is_correct:
                    sell_correct += 1

            # By confidence
            if confidence > 0.7:
                bin_key = "high"
            elif confidence > 0.4:
                bin_key = "medium"
            else:
                bin_key = "low"
            conf_bins[bin_key][1] += 1
            if is_correct:
                conf_bins[bin_key][0] += 1

        return {
            "overall_accuracy": round(correct / len(signals), 3) if signals else 0,
            "buy_accuracy": round(buy_correct / buy_total, 3) if buy_total else 0,
            "sell_accuracy": round(sell_correct / sell_total, 3) if sell_total else 0,
            "by_confidence": {
                k: round(v[0] / v[1], 3) if v[1] > 0 else 0
                for k, v in conf_bins.items()
            },
        }
