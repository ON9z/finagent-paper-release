"""Dual-portfolio experiment manager with strict risk-based rules.

铁律1: 统一风险百分比 → 单笔亏损=总资金×1.5%
铁律2: 双轨记账 → 小账户看回撤%，大账户看绝对亏损额
铁律3: 流动性冲击 → 大账户模拟滑点，小账户忽略
铁律4: 独立决策 → 禁止跨账户对冲，相同策略不同频率
铁律5: 每周对比报告 → R/R比率、入场价差、止损触发
"""

from datetime import date, datetime, timedelta
from typing import Optional
import json

from src.utils.logging_config import get_logger
from src.utils.bounded_call import bounded_call

logger = get_logger(__name__)

# === 账本 A115：取实时价的【调用方侧截止】 ================================
# ⚠ 为什么不是「给它加一个 timeout 参数」：本仓实测 —— **Windows SSL read 卡死时
#   `urlopen(timeout=)` 不生效**（`src/data/prefetch.py` 模块头；曾卡 **21 分钟**）
#   ⇒ ⭐ 判据是「**卡死时能不能止血**」，⛔ 不是「timeout 参数存不存在」（两个不同的量）。
#   复用件：`src/utils/bounded_call.py`。
# ⚠ 在册表归**本模块**（进程级单例）—— OS 线程是进程级资源。
# ⚠ 而 `TradingDaemon` 那份是**每实例**的（两条既有测试把 `d._quote_threads` 钉住了，
#   改归属会让它们**空满足**）⇒ 全进程上限实为 2×6。⚠ 这一处**如实记**，⛔ 不假装已统一。
_QUOTE_DEADLINE_S = 15          # 与 `TradingDaemon._QUOTE_DEADLINE_S` 同值：低于看门狗 300s 线
_QUOTE_THREADS_MAX = 6          # 与 `TradingDaemon._QUOTE_THREADS_MAX` 同值（准入侧上限）
_quote_threads: list = []       # 在册表（⚠ 原地裁剪，见 `bounded_call`）


def _fetch_realtime_prices(symbols: list) -> dict:
    """取 `symbols` 的实时价 ⇒ `{code: price}`。**有调用方侧截止**（账本 `A115`）。

    ⚠ 拿不到（超时 / 触顶 / 源全失败 / 解析失败）⇒ 返回 **`{}`**（⛔ 不抛）——
    调用点 `get_metrics` 会回退到 `pos.current_price`。

    ⚠ 抽成模块级函数（⛔ 不再内联在 `get_metrics` 里）是为了**可测**：测试能直接拿一个
    「永不返回」的取价喂它，验证它**真的在截止附近返回**（⛔ 不是验「参数存不存在」）。
    """
    if not symbols:
        return {}
    try:
        from src.data.sources.sina_client import SinaClient
        sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
    except Exception as e:
        logger.warning("实时价客户端构造失败 ⇒ 回退库内价: %s", e)
        return {}
    quotes = bounded_call(lambda: sc.get_stock_quotes(symbols),
                          "dual-portfolio-quotes",
                          _QUOTE_DEADLINE_S, _quote_threads, _QUOTE_THREADS_MAX)
    if quotes is None or len(quotes) == 0:
        return {}
    try:
        return {str(r["code"]): float(r["price"]) for _, r in quotes.iterrows()}
    except Exception as e:
        logger.warning("实时价解析失败 ⇒ 回退库内价: %s", e)
        return {}

# === 铁律1: 统一风险参数 ===
RISK_PER_TRADE_PCT = 0.015   # 单笔风险=总资金1.5%
STOP_LOSS_ATR_MULT = 2.0     # 止损=2倍ATR
MAX_POSITION_PCT = 0.25      # 单票≤25%
MAX_TOTAL_INVESTED = 0.70    # 总仓位≤70%

# === 铁律3: 流动性冲击参数 ===
LARGE_ACCOUNT_MIN = 100_000  # 大账户阈值
SLIPPAGE_BASE = 0.001        # 基础滑点0.1%
SLIPPAGE_PER_MILLION = 0.002 # 每百万加0.2%
MAX_SLIPPAGE = 0.01          # 最大滑点1%

# === 铁律4: 策略频率 ===
# 小账户: 日线波段 (daily)
# 大账户: 小时线短线 (hourly) — executed by checking more frequently


class DualPortfolioManager:
    """Manages two independent portfolios with strict risk rules.

    Portfolios:
    - main_paper (5万): 日线波段, 关注回撤百分比
    - portfolio_2 (50万): 小时线短线, 关注绝对亏损额

    Rules enforced:
    1. Same risk % → dynamic position sizing
    2. Separate tracking metrics
    3. Liquidity impact for large account
    4. Independent decisions, no hedging
    5. Weekly comparison reports
    """

    def __init__(self):
        self.small_name = "main_paper"      # 5万
        self.large_name = "portfolio_2"     # 50万
        self._last_report_date: Optional[date] = None
        self._mem = None  # Lazy-cached AgentMemory (avoid creating per call)

    def _get_memory(self):
        """Get or create a cached AgentMemory instance."""
        if self._mem is None:
            from src.agent.memory import AgentMemory
            self._mem = AgentMemory()
        return self._mem

    # === 铁律1: 风险百分比头寸计算 ===

    def calculate_position_size(
        self, account_value: float, entry_price: float,
        stop_loss_price: Optional[float] = None, is_large: bool = False,
    ) -> int:
        """Calculate shares based on RISK, not fixed lot.

        Formula: shares = (account × risk%) / |entry - stop|
        Board-lot adjusted (multiples of 100).

        Args:
            account_value: Total portfolio value
            entry_price: Planned entry price
            stop_loss_price: Stop-loss price (default: entry × 0.95)
            is_large: Apply liquidity constraints for large accounts

        Returns:
            Number of shares (rounded to board lot)
        """
        if stop_loss_price is None or stop_loss_price <= 0:
            stop_loss_price = entry_price * (1 - STOP_LOSS_ATR_MULT * 0.025)

        risk_amount = account_value * RISK_PER_TRADE_PCT
        price_risk = abs(entry_price - stop_loss_price)
        if price_risk <= 0:
            price_risk = entry_price * 0.01  # Fallback 1%

        raw_shares = int(risk_amount / price_risk)

        # Board lot (100 shares)
        shares = (raw_shares // 100) * 100
        shares = max(100, shares)  # Minimum 1 lot

        # Position cap: max 25% of account
        max_value = account_value * MAX_POSITION_PCT
        max_shares = int(max_value / entry_price / 100) * 100
        shares = min(shares, max_shares)

        # Liquidity cap for large accounts (铁律3)
        if is_large:
            shares = min(shares, 50000)  # Max 50K shares for liquidity

        return max(100, shares)

    # === 铁律2: 双轨记账 ===

    def get_metrics(self, portfolio_name: str) -> dict:
        """Get portfolio metrics with REAL-TIME prices.
        Small account: focus on drawdown %. Large: focus on absolute ¥."""
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimPosition
            s = get_session()
            p = s.query(SimPortfolio).filter(
                SimPortfolio.name == portfolio_name
            ).first()
            if not p:
                s.close()
                return {"name": portfolio_name, "error": "not found"}

            positions = s.query(SimPosition).filter(
                SimPosition.portfolio_id == p.id,
                SimPosition.total_qty > 0
            ).all()

            # Fetch real-time prices
            # ⚠ 账本 A115：⛔ 不再内联调用 —— 走有**调用方侧截止**的模块级函数
            #   （原写法 `sc.get_stock_quotes(symbols)` + `except Exception: pass`
            #    在 Windows SSL read 卡死时会把**调用线程永久占住**）。
            symbols = [pos.symbol for pos in positions]
            price_map = _fetch_realtime_prices(symbols)

            # Calculate with real-time prices
            pos_value = 0.0
            for pos in positions:
                rt_price = price_map.get(pos.symbol, pos.current_price or 0)
                qty = pos.total_qty or 0
                pos_value += qty * rt_price

            total = p.cash + pos_value
            initial = p.initial_capital
            return_pct = (total / initial - 1) * 100 if initial > 0 else 0

            is_small = portfolio_name == self.small_name
            result = {
                "name": portfolio_name,
                "type": "小账户(5万)" if is_small else "大账户(50万)",
                "total_value": round(total, 2),
                "cash": round(p.cash, 2),
                "initial_capital": initial,
                "return_pct": round(return_pct, 2),
                "focus_metric": f"回撤{return_pct:+.1f}%" if is_small
                           else f"盈亏¥{total - initial:+,.0f}",
                "risk_per_trade": round(total * RISK_PER_TRADE_PCT, 0),
                "positions": len(positions),
            }
            s.close()
            return result
        except Exception as e:
            return {"name": portfolio_name, "error": str(e)}

    def get_comparison(self) -> dict:
        """Side-by-side comparison of both portfolios (铁律5)."""
        small = self.get_metrics(self.small_name)
        large = self.get_metrics(self.large_name)
        return {
            "small": small,
            "large": large,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "rules": {
                "risk_per_trade": f"{RISK_PER_TRADE_PCT:.1%}",
                "small_focus": "回撤百分比",
                "large_focus": "绝对亏损额",
                "independent": True,
                "no_hedging": True,
            }
        }

    # === 铁律3: 流动性冲击 / 滑点 ===

    def apply_slippage(self, price: float, trade_value: float,
                       is_large: bool, direction: str = "BUY") -> float:
        """Apply realistic slippage for large accounts.

        BUY: price increases (pay more)
        SELL: price decreases (receive less)

        Small accounts: negligible slippage (±0.05%)
        Large accounts: scaled by trade size
        """
        if not is_large or trade_value < LARGE_ACCOUNT_MIN:
            # Small account: minimal slippage
            import random
            slip = random.uniform(-0.0005, 0.0005)
            return round(price * (1 + slip), 2)

        # Large account: scaled slippage
        millions = trade_value / 1_000_000
        slip_pct = SLIPPAGE_BASE + SLIPPAGE_PER_MILLION * millions
        slip_pct = min(slip_pct, MAX_SLIPPAGE)

        if direction == "BUY":
            return round(price * (1 + slip_pct), 2)  # Pay more
        else:
            return round(price * (1 - slip_pct), 2)  # Receive less

    # === 铁律4: 独立决策 ===

    def check_anti_hedging(self, signal1: Optional[dict],
                          signal2: Optional[dict]) -> bool:
        """Prevent cross-account hedging.

        Returns True if signals are safe (not hedging).
        Returns False if one is BUY and other is SELL on same symbol.
        """
        if not signal1 or not signal2:
            return True  # Can't hedge with only one signal

        sym1 = signal1.get("symbol", "")
        sym2 = signal2.get("symbol", "")
        dir1 = signal1.get("direction", "")
        dir2 = signal2.get("direction", "")

        # Same symbol, opposite directions = hedging → BLOCKED
        if sym1 == sym2 and dir1 != dir2:
            logger.warning(
                "ANTI-HEDGING: Blocked %s %s vs %s %s",
                sym1, dir1, sym2, dir2
            )
            return False

        return True

    # === 铁律5: 每周报告 ===

    def check_concentration_risk(self) -> dict:
        """P0: Monitor industry concentration across both portfolios.
        If combined exposure to single sector >40%, trigger forced diversification."""
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimPosition
            s = get_session()
            sectors = {}
            for pf_name in [self.small_name, self.large_name]:
                p = s.query(SimPortfolio).filter(SimPortfolio.name == pf_name).first()
                if not p: continue
                positions = s.query(SimPosition).filter(
                    SimPosition.portfolio_id == p.id, SimPosition.total_qty > 0
                ).all()
                for pos in positions:
                    code = pos.symbol
                    # Simple sector classification by code prefix
                    if code[0] in ('6','5'): sec = '上海主板'
                    elif code[0] == '0': sec = '深圳主板'
                    elif code[0] == '3': sec = '创业板'
                    elif code[0] in ('1'): sec = 'ETF'
                    elif code[0] in ('8','4'): sec = '北交所'
                    else: sec = '其他'
                    val = pos.market_value or 0
                    sectors[sec] = sectors.get(sec, 0) + val

            total = sum(sectors.values()) or 1
            max_sec = max(sectors, key=sectors.get) if sectors else None
            max_pct = sectors.get(max_sec, 0) / total if max_sec else 0

            # Check correlation between accounts
            p1_ret = self.get_metrics(self.small_name).get("return_pct", 0)
            p2_ret = self.get_metrics(self.large_name).get("return_pct", 0)
            correlated = abs(p1_ret - p2_ret) < 0.5  # Returns within 0.5% of each other

            s.close()
            return {
                "max_sector": max_sec, "max_sector_pct": round(max_pct, 2),
                "warning": max_pct > 0.40, "correlated": correlated,
                "action": "强制分散: 大账户减仓集中板块" if max_pct > 0.40 else "正常",
            }
        except Exception as e:
            return {"error": str(e)}

    def generate_weekly_report(self) -> str:
        """Generate weekly comparison report (every Friday)."""
        today = date.today()
        if today.weekday() != 4:  # Not Friday
            return ""

        if self._last_report_date == today:
            return ""  # Already generated today

        self._last_report_date = today

        comp = self.get_comparison()
        small = comp["small"]
        large = comp["large"]

        report = f"""# 📊 双账户周度对比报告 — {today}

## 铁律执行情况

| 规则 | 状态 |
|------|------|
| 统一风险% | {RISK_PER_TRADE_PCT:.1%}/笔 |
| 小账户焦点 | 回撤百分比 |
| 大账户焦点 | 绝对亏损额 |
| 独立决策 | ✅ 禁止对冲 |
| 流动性冲击 | 大账户模拟滑点 |

## 账户对比

| 指标 | 小账户(5万) | 大账户(50万) |
|------|-----------|------------|
| 总资产 | ¥{small.get('total_value',0):,.0f} | ¥{large.get('total_value',0):,.0f} |
| 收益率 | {small.get('return_pct',0):+.2f}% | {large.get('return_pct',0):+.2f}% |
| 每笔风险 | ¥{small.get('risk_per_trade',0):,.0f} | ¥{large.get('risk_per_trade',0):,.0f} |
| 持仓 | {small.get('positions',0)}只 | {large.get('positions',0)}只 |

## 学习要点

1. 大账户亏损¥{(large.get('total_value',0)-500000)*0.02:,.0f}(2%)的绝对金额 > 小账户亏损¥{50000*0.10:,.0f}(10%)
2. 资金规模影响策略容量：大账户需关注流动性
3. 心理锚定：人对亏损金额的感知 > 对百分比的感知
"""
        # Store as memory
        try:
            mem = self._get_memory()
            mem.smart_remember(
                category="lesson_learned",
                content=f"周度对比报告({today}): 小账户{small.get('return_pct',0):+.1f}% vs 大账户{large.get('return_pct',0):+.1f}%",
                importance=0.85,
                date=str(today),
            )
        except Exception:
            pass

        return report

    # ================================================================
    # 抗退化机制 Anti-Degradation Mechanisms
    # ================================================================

    # === 机制1: 策略去相关化 (防近亲繁殖) ===

    def calculate_strategy_similarity(self) -> dict:
        """Calculate sector overlap between two portfolios.
        If similarity > 60%, trigger rebellion mechanism."""
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimPosition
            s = get_session()
            p1 = s.query(SimPortfolio).filter(SimPortfolio.name == self.small_name).first()
            p2 = s.query(SimPortfolio).filter(SimPortfolio.name == self.large_name).first()
            if not p1 or not p2:
                s.close(); return {"similarity": 0, "warning": False}

            # Get sector exposure by stock code prefix (rough sector classification)
            def get_sectors(pid):
                positions = s.query(SimPosition).filter(
                    SimPosition.portfolio_id == pid, SimPosition.total_qty > 0
                ).all()
                sectors = {}
                for pos in positions:
                    code = pos.symbol
                    if code[0] in ('6','5'): sec = '上海'
                    elif code[0] in ('0','3'): sec = '深圳'
                    elif code[0] in ('1'): sec = 'ETF'
                    else: sec = '其他'
                    sectors[sec] = sectors.get(sec, 0) + (pos.market_value or 0)
                return sectors

            s1 = get_sectors(p1.id)
            s2 = get_sectors(p2.id)
            s.close()

            # Jaccard-like similarity on sector weights
            all_sectors = set(list(s1.keys()) + list(s2.keys()))
            if not all_sectors:
                return {"similarity": 0, "warning": False}

            overlap = sum(min(s1.get(k, 0), s2.get(k, 0)) for k in all_sectors)
            total = sum(max(s1.get(k, 0), s2.get(k, 0)) for k in all_sectors)
            similarity = overlap / total if total > 0 else 0

            return {
                "similarity": round(similarity, 2),
                "warning": similarity > 0.6,
                "action": "大账户减仓重合标的，转向低相关资产" if similarity > 0.6 else "",
            }
        except Exception as e:
            return {"similarity": 0, "warning": False, "error": str(e)}

    # === 机制2: 时间衰减权重 (防过拟合) ===

    @staticmethod
    def time_decay_weight(memory_date: str) -> float:
        """Calculate decay weight for a memory based on age.
        近1月: 1.0, 3月前: 0.5, 半年前: 0.2"""
        try:
            d = date.fromisoformat(memory_date)
            days_ago = (date.today() - d).days
            if days_ago <= 30:
                return 1.0
            elif days_ago <= 90:
                return 0.5 + 0.5 * (90 - days_ago) / 60  # Linear decay 1.0→0.5
            elif days_ago <= 180:
                return 0.2 + 0.3 * (180 - days_ago) / 90  # Linear decay 0.5→0.2
            else:
                return 0.1  # >6 months: almost forgotten
        except Exception:
            return 0.5

    def recalibrate_monthly(self) -> dict:
        """Monthly recalibration: forget old patterns, re-learn from recent 20 days."""
        today = date.today()
        if today.day != 1:
            return {"status": "skipped", "note": "Not the 1st of month"}

        try:
            mem = self._get_memory()
            # Apply time decay to all memories
            with mem._transaction() as conn:
                cur = conn.execute("SELECT id, date, importance FROM agent_memories")
                updated = 0
                for row in cur.fetchall():
                    mem_id, mem_date, old_imp = row
                    decay = self.time_decay_weight(mem_date)
                    new_imp = round(old_imp * decay, 3)
                    if abs(new_imp - old_imp) > 0.01:
                        conn.execute(
                            "UPDATE agent_memories SET importance = ? WHERE id = ?",
                            (new_imp, mem_id)
                        )
                        updated += 1

            # Clean very old low-importance memories
            cleaned = mem.cleanup_noise(min_importance=0.15, max_age_days=60)

            return {
                "status": "recalibrated",
                "decayed": updated,
                "cleaned": cleaned,
                "note": "Monthly reset: old patterns decayed, ready for fresh learning",
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}

    # === 机制3: 置信度惩罚 (防过度自信) ===

    def apply_confidence_penalty(self, confidence: float,
                                 consecutive_wins: int) -> tuple[float, str]:
        """If 3+ consecutive wins with >90% confidence, halve position.
        Returns (adjusted_confidence, warning_message)."""
        if consecutive_wins >= 3 and confidence > 0.90:
            penalty = 0.5
            msg = (
                f"⚠ 过度自信警告: 连续{consecutive_wins}胜+置信度{confidence:.0%} → "
                f"仓位减半。请列举3条可能失败的理由。"
            )
            return confidence * penalty, msg
        return confidence, ""

    # === 机制4: 奥卡姆剃刀 (防复杂化) ===

    def simplify_strategy(self) -> str:
        """Weekly: summarize winning strategy in ≤3 simple rules.
        If can't summarize → strategy too complex → deprecate."""
        try:
            mem = self._get_memory()
            memories = mem.get_recent(limit=50, category="trade_decision")
            wins = [m for m in memories if "correct" in m.get("content", "").lower()]

            if len(wins) < 3:
                return "数据不足，继续观察"

            # Extract common patterns from winning trades
            patterns = []
            for w in wins[:10]:
                content = w.get("content", "")
                if "BUY" in content:
                    patterns.append("买入信号")
                if "momentum" in content.lower():
                    patterns.append("趋势跟踪")
                if "breakout" in content.lower():
                    patterns.append("突破策略")

            if not patterns:
                return "⚠ 无法总结 → 策略可能过度复杂，下周降频"

            # Simplify to ≤3 rules
            unique = list(set(patterns))[:3]
            return f"本周策略: {', '.join(unique)}"
        except Exception as e:
            return f"简化失败: {e}"

    # === 机制5: 随机探索仓位 (防局部最优) ===

    def random_exploration_signal(self, symbols: list[str],
                                   holdings: Optional[list[str]] = None) -> Optional[dict]:
        """Generate a random contrarian trade (5-10% of small account).
        This is the 'vaccine' against over-fitting.

        SELL signals only pick from currently held positions (holdings).
        BUY signals pick from the full symbol list.
        """
        import random
        if random.random() > 0.05:  # 5% chance per call
            return None

        if not symbols:
            return None

        # SELL only from held positions; BUY from the full pool
        if holdings and random.random() < 0.5:
            # 50% chance to do a SELL (if we have holdings)
            direction = "SELL"
            symbol = random.choice(holdings)
        else:
            direction = "BUY"
            symbol = random.choice(symbols)

        confidence = 0.3  # Low confidence = small position

        return {
            "symbol": symbol,
            "direction": direction,
            "price": 0,  # Will be filled at market
            "confidence": confidence,
            "reason": f"🔬 随机探索({direction}) — 打破舒适区，寻找全局最优",
            "score": 0.1,
        }

    # === 机制6: 每月记忆清零 (新人视角) ===

    def monthly_reset(self) -> dict:
        """On 1st of each month: reset confidence weights on old memories.
        Forces AI to re-evaluate market with fresh perspective."""
        today = date.today()
        if today.day != 1:
            return {"note": "Not monthly reset day"}

        try:
            mem = self._get_memory()
            with mem._transaction() as conn:
                # Reduce importance of memories >30 days old by 50%
                cutoff = (today - timedelta(days=30)).isoformat()
                cur = conn.execute(
                    "UPDATE agent_memories SET importance = importance * 0.5 "
                    "WHERE date < ? AND importance < 0.8",
                    (cutoff,)
                )
                reset_count = cur.rowcount

            # Store reset marker
            mem.smart_remember(
                category="lesson_learned",
                content=f"月度重置({today}): 旧经验权重减半，新人视角重启",
                importance=0.9,
                date=str(today),
            )

            return {
                "reset": True,
                "affected": reset_count,
                "note": "旧经验权重减半 → 新人视角",
            }
        except Exception as e:
            return {"error": str(e)}

    def sandbox_test_rule(self, rule_name: str, rule_config: dict) -> dict:
        """New-rule sandbox: test on small account for 20 trading days.

        After sandbox period, verify improvement (Sharpe or win_rate), then
        migrate to large account. Blocks premature migration via quarantine."""
        from datetime import date, timedelta

        today = date.today()
        sandbox_start = rule_config.get("start_date")
        days_tested = (today - sandbox_start).days if sandbox_start else 0

        result = {"rule": rule_name, "days_tested": days_tested,
                  "ready_to_migrate": False, "action": "continue_testing"}

        if days_tested < 20:
            result["reason"] = f"隔离测试中 ({days_tested}/20天)"
            return result

        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimDailySnapshot
            s = get_session()
            p = s.query(SimPortfolio).filter(SimPortfolio.name == "main_paper").first()
            if p:
                snaps = s.query(SimDailySnapshot).filter(
                    SimDailySnapshot.portfolio_id == p.id,
                    SimDailySnapshot.date >= sandbox_start,
                ).order_by(SimDailySnapshot.date).all()
                s.close()
                if len(snaps) >= 15:
                    returns = [(s.total_value / snaps[0].total_value - 1) for s in snaps]
                    avg_ret = sum(returns) / len(returns)
                    win_rate = sum(1 for r in returns if r > 0) / len(returns)
                    improvement = rule_config.get("baseline_return", 0)
                    if avg_ret > improvement and win_rate > 0.5:
                        result["ready_to_migrate"] = True
                        result["action"] = "migrate_to_large"
                        result["reason"] = (
                            f"沙盒通过: {days_tested}天, "
                            f"收益{avg_ret:+.2%}, 胜率{win_rate:.0%}"
                        )
                    else:
                        result["action"] = "discard"
                        result["reason"] = (
                            f"沙盒未通过: 收益{avg_ret:+.2%} ≤ "
                            f"基线{improvement:+.2%}"
                        )
        except Exception as e:
            result["error"] = str(e)
        return result
