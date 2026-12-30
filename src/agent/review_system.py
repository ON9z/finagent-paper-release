"""Three-Layer Review System — market ecology, behavior audit, experience encoding.

Layer 1: Market Ecology — daily environmental metrics
Layer 2: Behavior Audit — 4-quadrant Q-Score with execution ratio
Layer 3: Experience Encoding — Scenario-Response library + dual-account sync
"""

import json
import math
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ── ⭐⭐ 波动率分档阈值（账本 `A101` / `#70` 的续项）────────────────────────────
# ⚠ 校准依据 = **实测分布**（⛔ 非推断）：中位 **0.0363** · p10 **0.0185** · p90 **0.0722**
#   （⚠ 该表已把「跨标的混合序列」的旧 bug 修掉，现在算的是**截面中位数**）
# ⭐ 取 p10 / p90 作两刀 ⇒ 三档各占 ≈ **10% / 80% / 10%**（⚠ 有意义的分布，⛔ 不是常数）。
# ⚠⚠ **版本断点**：`volatility_regime` 会进 scenario key ⇒ ⭐ **本版之前/之后算出的分桶【不可直接相比】**。
#   ⭐ 任何跨期比较/回看，必须带上 `REGIME_CALIB_VER`。
_VOL_LOW = 0.018
_VOL_HIGH = 0.072
REGIME_CALIB_VER = "2026-09-27-p10p90"


def _vol_regime(v) -> str:
    """⭐ 单点判据（⚠ 抽成模块函数**是为了可测** —— ⛔ 内联时不可单测，本仓有先例）。

    ⚠ 边界是**左闭**（`< low` ⇒ low）：⇒ `v == _VOL_LOW` 落在 **medium**。
    """
    if v is None:
        return "medium"          # ⚠ 取不到 ⇒ 保守给中间档（⛔ 不给一个端点档，那会假装有信息）
    if v < _VOL_LOW:
        return "low"
    if v < _VOL_HIGH:
        return "medium"
    return "high"


class MarketEcology:
    """Layer 1: Daily market environment snapshot."""

    @staticmethod
    def record(index_quotes, minute_db_path: str = None) -> dict:
        """Capture today's market ecology from index quotes and minute data.

        Returns dict with liquidity, trend, volatility, regime assessment."""
        eco = {"date": str(date.today()), "timestamp": datetime.now().isoformat()}

        # ── Liquidity: total volume vs 20-day MA ──
        if index_quotes is not None and len(index_quotes) > 0:
            try:
                volumes = []
                for _, r in index_quotes.iterrows():
                    vol = float(r.get("volume", 0))
                    if vol > 0:
                        volumes.append(vol)
                if volumes:
                    total_vol = sum(volumes)
                    eco["total_volume"] = int(total_vol)
            except Exception:
                pass

        # ── Trend: advance/decline ratio + MA slope ──
        try:
            advances = sum(1 for _, r in index_quotes.iterrows()
                          if float(r.get("change_pct", 0)) > 0)
            declines = sum(1 for _, r in index_quotes.iterrows()
                          if float(r.get("change_pct", 0)) < 0)
            total = len(index_quotes)
            eco["advance_count"] = advances
            eco["decline_count"] = declines
            eco["advance_ratio"] = round(advances / max(total, 1), 2)
            # ⭐ 2026-09-26（账本 `A106` / `C-3`，用户点头的**路线②**）：**暴露分母**。
            #   ⚠ 事实：`index_quotes` 实测来自 `sc.get_index_quotes(major_idx)`，调用方传
            #     `["000001"]` 或 `["000001","399001","399006"]` ⇒ ⭐ **分母最多 3**
            #     ⇒ 该比值实测只能取 `0 / 0.33 / 0.67 / 1.0` 四个值 ⇒
            #     ⛔ **它不是「市场广度」，而是「3 个指数里几个上涨」。**
            #   ⭐ 分子其实早就暴露了（上面 `advance_count` / `decline_count`）——
            #     ⚠ **缺的就是分母** ⇒ 消费者无法从 `0.67` 反推它是「3 个里 2 个」还是「100 个里 67 个」。
            #   ⭐ 形状与 `:90` 的 `realized_vol_n_codes` **完全同形**（同一文件、同一做法）。
            #   ⛔ **不动取值**（⚠ 它喂 scenario 分桶，改语义 = 改分桶行为 ⇒ 那是另一次裁决）。
            eco["advance_ratio_n"] = total
        except Exception:
            eco["advance_ratio"] = 0.5
            # ⚠ 取不到时**不写 0**（那会被读成「分母是 0 个指数」）—— ⭐ 用 `None` 表示**未知**，
            #   与本仓「未知与零必须可区分」同一条（⚠ 同一文件 `A101` 那条也是这个病）。
            eco["advance_ratio_n"] = None

        # ── Volatility: realized vol percentile (if minute data available) ──
        #
        # ⚠⚠ **2026-09-26 修（账本 `#70`）：原查询【缺 code 分组】⇒ 序列跨标的混合。**
        #   原逐字：`SELECT close FROM minute_bars WHERE timestamp LIKE ? LIMIT 5000`
        #   ⇒ 把**全市场（含 ETF）**的 close 按**插入顺序**连成**一条**序列，
        #     再 `np.diff(np.log(prices))` ⇒ ⭐ **算出的不是任何标的的波动率**。
        #   ⭐ 我 2026-09-26 用真实数据实测（⛔ 非推断）：**原逻辑 realized_vol = 17.3391**，
        #     而**按 code 分组**的 3803 个标的：**中位 0.0363** · p10 0.0185 · p90 0.0722
        #     ⇒ ⭐ **原值落在分组分布的第 100.0 百分位（高于全部真实值）** ⇒ `regime` **恒判 `high`**。
        #   ⚠ `LIMIT 5000` 且**无 ORDER BY** 是同一处问题的另一半（取到的≈少数标的）⇒ 一并改。
        #   ⇒ 修法（照 `#70` 的处方）：按 code 分组、每 code 要求 ≥30 点、
        #     取**截面中位数**当市场波动率。
        if minute_db_path:
            try:
                import sqlite3
                conn = sqlite3.connect(minute_db_path)
                cur = conn.execute(
                    "SELECT code, close FROM minute_bars WHERE timestamp LIKE ? "
                    "ORDER BY code, timestamp",
                    (str(date.today()) + "%",),
                )
                _by_code: dict[str, list] = {}
                for _code, _cl in cur.fetchall():
                    if _cl and _cl > 0:
                        _by_code.setdefault(_code, []).append(_cl)
                conn.close()
                _vols = []
                for _ps in _by_code.values():
                    if len(_ps) >= 30:
                        _vols.append(float(np.std(np.diff(np.log(_ps))) * np.sqrt(240)))
                if _vols:
                    realized_vol = float(np.median(_vols))     # ★ 截面中位数
                    eco["realized_vol"] = round(realized_vol, 4)
                    eco["realized_vol_n_codes"] = len(_vols)    # ⭐ 让它可观测
                    # ⭐⭐ 2026-09-27（账本 `A101` / `#70` 的续项）：**已按实测分布校准**。
                    #   ⚠ 原阈值 `0.15 / 0.25` 是按【跨标的混合】那条荒谬序列配的；换成截面中位数后
                    #     实测中位只有 **0.0363** ⇒ `< 0.15` 把**几乎所有日子**都判成 `low`
                    #     ⇒ ⭐ **仍然是一个常数**（只是从「恒 high」变成「恒 low」）。
                    #   ⭐ 校准依据（实测，⛔ 非推断）：**中位 0.0363 · p10 0.0185 · p90 0.0722**
                    #     ⇒ 取 **p10 / p90** 作两刀 ⇒ 三档各占 ≈ 10% / 80% / 10%（⚠ 有意义的分布）。
                    #   ⚠⚠ **版本断点（照咨询里那条「历史不可比 ⇒ 先标断点/版本化，⛔ 禁止混用」）**：
                    #     `volatility_regime` 进 `scenario key`（见本文件下方）⇒ ⭐ **本日之前算出的
                    #     scenario 分桶与本日之后【不可直接相比】** —— ⭐ 比较时必须带上 `REGIME_CALIB_VER`。
                    eco["volatility_regime"] = _vol_regime(realized_vol)
            except Exception:
                pass

        # ── Combined assessment ──
        eco["assessment"] = MarketEcology._assess(eco)
        return eco

    @staticmethod
    def _assess(eco: dict) -> str:
        """Generate ecological assessment for strategy adjustment."""
        vol = eco.get("volatility_regime", "medium")
        adv = eco.get("advance_ratio", 0.5)

        if vol == "high" and adv < 0.4:
            return "高波动+普跌 → 策略预期收益×0.8, 强制降级"
        elif vol == "low" and adv > 0.6:
            return "低波动+普涨 → 趋势行情, 放宽死资金规则"
        elif vol == "high" and adv > 0.5:
            return "高波动+偏强 → 放量博弈, 提高置信度门槛"
        elif vol == "low" and adv < 0.4:
            return "低波动+普跌 → 阴跌市, 缩短持仓周期"
        return "市场常态, 按标准策略执行"


class BehaviorAuditor:
    """Layer 2: 4-Quadrant trade behavior audit with Q-Score."""

    def __init__(self):
        self._week_scores: list[dict] = []
        self._scenario_library: dict = {}

    def audit_trade(self, trade: dict, market_ecology: dict = None) -> dict:
        """Classify a trade into 4 quadrants and assign Q-Score.

        Quadrants:
          +2: Disciplined win — followed rules, market confirmed
          +1: Disciplined loss/exit — followed rules, market went against (capital preserved)
          -3: Undisciplined win — broke rules, got lucky (worst: reinforces bad habits)
          -2: Undisciplined loss — broke rules, lost money (double penalty)
        """
        followed_rules = trade.get("followed_rules", True)
        profitable = trade.get("pnl", 0) > 0
        stop_loss_hit = trade.get("stop_loss_hit", False)
        take_profit_hit = trade.get("take_profit_hit", False)

        # Determine quadrant
        if followed_rules and (profitable or take_profit_hit):
            score = 2
            quadrant = "disciplined_win"
            action = "强化权重: 标记该信号为高优先级, 存入经验金库"
        elif followed_rules and (not profitable or stop_loss_hit):
            score = 1
            quadrant = "disciplined_exit"
            action = "奖励: +1分, 保护本金即胜利, 按规则办事"
        elif not followed_rules and profitable:
            score = -3
            quadrant = "undisciplined_win"
            action = "严厉惩罚: -3分, 强制冻结该账户1天, 禁止投机心理固化"
        else:
            score = -2
            quadrant = "undisciplined_loss"
            action = "溯源分析: 检查触发时市场噪声 vs 模型置信度"

        trade["q_score"] = score
        trade["q_quadrant"] = quadrant
        trade["q_action"] = action

        # Build scenario record for Layer 3
        if market_ecology:
            trade["scenario"] = {
                "volatility": market_ecology.get("volatility_regime", "?"),
                "advance_ratio": market_ecology.get("advance_ratio", 0.5),
                "assessment": market_ecology.get("assessment", ""),
            }

        self._week_scores.append(trade)
        return trade

    def weekly_report(self) -> dict:
        """Generate weekly behavior audit report with execution ratio."""
        if not self._week_scores:
            return {"total": 0, "execution_ratio": 0, "q_score_total": 0, "action": "无交易"}

        total = len(self._week_scores)
        disciplined = sum(1 for t in self._week_scores
                         if t.get("q_quadrant", "").startswith("disciplined"))
        q_total = sum(t.get("q_score", 0) for t in self._week_scores)
        execution_ratio = disciplined / max(total, 1)

        # Count by quadrant
        quad_counts = {}
        for t in self._week_scores:
            q = t.get("q_quadrant", "?")
            quad_counts[q] = quad_counts.get(q, 0) + 1

        # Determine action
        if execution_ratio < 0.6:
            action = ("⚠ 执行力比率{:.0%} < 60% → 开启纯机器执行模式, "
                      "禁止人工干涉, 下周仓位×0.8").format(execution_ratio)
        elif q_total < 0:
            action = ("Q-Score总分{} < 0 → 认知降级, 下周仓位×0.8, "
                      "需连续2周≥0才能恢复").format(q_total)
        elif execution_ratio >= 0.8 and q_total > 0:
            action = "优秀: 执行力≥80%且Q-Score>0, 维持当前策略"
        else:
            action = "正常: 继续观察, 优化个别象限"

        report = {
            "total": total,
            "execution_ratio": round(execution_ratio, 2),
            "q_score_total": q_total,
            "quadrants": quad_counts,
            "action": action,
            "freeze_accounts": [],
        }

        # Freeze accounts with undisciplined wins
        frozen = [t for t in self._week_scores if t.get("q_quadrant") == "undisciplined_win"]
        if frozen:
            report["freeze_accounts"] = list(set(
                t.get("account", "?") for t in frozen))
            report["action"] += (" | 冻结账户: " + ", ".join(report["freeze_accounts"]))

        return report


class ExperienceEncoder:
    """Layer 3: Scenario-Response library + dual-account experience sync."""

    def __init__(self):
        self._library: dict = {}  # scenario_hash -> {response, confidence, count}

    def encode_scenario(self, trade: dict, market_ecology: dict = None) -> Optional[dict]:
        """Extract (scenario, response, outcome) tuple from a trade."""
        if not market_ecology:
            return None

        # Build scenario key: volatility_regime + advance_ratio bucket + time_of_day
        vol = market_ecology.get("volatility_regime", "medium")
        adv = market_ecology.get("advance_ratio", 0.5)
        adv_bucket = "bull" if adv > 0.55 else "bear" if adv < 0.45 else "neutral"

        scenario_key = f"{vol}_{adv_bucket}"
        direction = trade.get("direction", "?")
        profitable = trade.get("pnl", 0) > 0
        followed_rules = trade.get("followed_rules", True)

        # Only encode high-quality outcomes
        if not followed_rules:
            return None

        entry = {
            "scenario": scenario_key,
            "volatility": vol,
            "bias": adv_bucket,
            "direction": direction,
            "profitable": profitable,
            "q_score": trade.get("q_score", 0),
            "rule_used": trade.get("reason", "")[:80],
            "symbol": trade.get("symbol", ""),
        }

        # Accumulate in library
        if scenario_key not in self._library:
            self._library[scenario_key] = {"total": 0, "wins": 0, "responses": []}
        lib = self._library[scenario_key]
        lib["total"] += 1
        if profitable:
            lib["wins"] += 1
        lib["responses"].append(entry)
        if len(lib["responses"]) > 50:
            lib["responses"] = lib["responses"][-50:]

        return entry

    def query_scenario(self, volatility: str, bias: str) -> dict:
        """Retrieve best response for a given market scenario."""
        key = f"{volatility}_{bias}"
        if key not in self._library:
            return {"found": False, "suggestion": "无历史经验, 按标准策略执行"}

        lib = self._library[key]
        win_rate = lib["wins"] / max(lib["total"], 1)

        # Find most profitable direction in this scenario
        buy_wins = sum(1 for r in lib["responses"]
                      if r["direction"] == "BUY" and r["profitable"])
        sell_wins = sum(1 for r in lib["responses"]
                       if r["direction"] == "SELL" and r["profitable"])
        buy_total = sum(1 for r in lib["responses"] if r["direction"] == "BUY")
        sell_total = sum(1 for r in lib["responses"] if r["direction"] == "SELL")

        suggestion = "标准策略"
        if buy_total > 3 and buy_wins / max(buy_total, 1) > 0.6:
            suggestion = f"该场景下买入胜率{buy_wins/buy_total:.0%}, 可适度加仓"
        elif sell_total > 3 and sell_wins / max(sell_total, 1) > 0.6:
            suggestion = f"该场景下卖出胜率{sell_wins/sell_total:.0%}, 优先减仓"

        return {
            "found": True,
            "scenario": key,
            "total_samples": lib["total"],
            "win_rate": round(win_rate, 2),
            "best_direction": "BUY" if (buy_wins/max(buy_total,1)) > (sell_wins/max(sell_total,1)) else "SELL",
            "suggestion": suggestion,
        }

    def sync_accounts(self, explorer_stats: dict, validator_stats: dict) -> dict:
        """Weekly dual-account experience sync.

        Explorer(5万)→Validator(50万): uploads validated high-volatility strategies.
        Validator→Explorer: downloads risk-control rules that preserved capital."""
        sync = {
            "explorer_to_validator": [],
            "validator_to_explorer": [],
            "date": str(date.today()),
        }

        # Explorer uploads: profitable trades in high-volatility scenarios
        for key, lib in self._library.items():
            if "high" in key and lib["total"] >= 2 and lib["wins"]/max(lib["total"],1) > 0.5:
                sync["explorer_to_validator"].append({
                    "scenario": key,
                    "win_rate": round(lib["wins"]/max(lib["total"],1), 2),
                    "suggestion": f"高波动场景{key}: 探索者已验证, 胜率{lib['wins']/lib['total']:.0%}",
                })

        # Validator downloads: risk-control rules (disciplined losses that saved capital)
        disciplined_exits = [r for key, lib in self._library.items()
                           for r in lib.get("responses", [])
                           if r.get("q_score", 0) == 1]
        if disciplined_exits:
            sync["validator_to_explorer"].append({
                "count": len(disciplined_exits),
                "suggestion": f"验证者{len(disciplined_exits)}次纪律性离场保护了本金, 探索者应借鉴",
            })

        return sync

    def to_memory(self, memory_system) -> int:
        """Persist scenario library to agent memory. Returns count stored."""
        stored = 0
        for key, lib in self._library.items():
            if lib["total"] >= 3:
                wr = lib["wins"] / max(lib["total"], 1)
                content = (
                    f"场景[{key}]: {lib['total']}次, 胜率{wr:.0%}. "
                    f"最佳方向: {max(set(r['direction'] for r in lib['responses']), key=lambda d: sum(1 for r in lib['responses'] if r['direction']==d and r['profitable']))}"
                )
                try:
                    memory_system.smart_remember(
                        category="pattern_recognition",
                        content=content[:300],
                        importance=min(0.9, 0.5 + wr),
                        date=str(date.today()),
                    )
                    stored += 1
                except Exception:
                    pass
        return stored


class ReviewSystem:
    """Unified review orchestrator — runs daily and weekly reviews."""

    def __init__(self, memory_system=None, llm_client=None):
        self.ecology = MarketEcology()
        self.auditor = BehaviorAuditor()
        self.encoder = ExperienceEncoder()
        self._memory = memory_system
        self._llm = llm_client

    def daily_review(self, index_quotes, trades_today: list = None,
                     minute_db: str = None) -> dict:
        """Daily 10-min review: ecology snapshot + trade audit."""
        eco = self.ecology.record(index_quotes, minute_db)

        audited = []
        if trades_today:
            for t in trades_today:
                audited.append(self.auditor.audit_trade(t, eco))
                self.encoder.encode_scenario(t, eco)

        # Store ecology
        if self._memory:
            try:
                self._memory.smart_remember(
                    category="market_observation",
                    content=f"市场生态: {eco.get('assessment', '')} "
                           f"(波动率{eco.get('volatility_regime','?')}, "
                           # ⭐ 2026-09-26（`A106`/`C-3` 路线②）：**加限定** ——
                           #   ⚠ 「涨跌比」读起来像全市场广度，而实测分母**最多 3 个指数**。
                           #   ✅ 把分母**写在标签里**（⚠ 同 `realized_vol_n_codes` 的做法：让它可观测）。
                           f"涨跌比{eco.get('advance_ratio',0.5):.0%}"
                           f"(分母{eco.get('advance_ratio_n') or '?'}个指数, ⚠ 非全市场广度)",
                    importance=0.5,
                    date=str(date.today()),
                )
            except Exception:
                pass

        return {"ecology": eco, "trades_audited": len(audited), "audited": audited}

    def weekly_review(self) -> dict:
        """Weekly 60-min deep review: behavior report + experience sync + S-R encoding."""
        behavior = self.auditor.weekly_report()

        # Sync to memory
        scenario_count = 0
        if self._memory:
            scenario_count = self.encoder.to_memory(self._memory)

        # Generate weekly summary
        summary = ""
        if self._llm and behavior["total"] > 0:
            try:
                prompt = (
                    f"复盘本周交易: {behavior['total']}笔, 执行力{behavior['execution_ratio']:.0%}, "
                    f"Q-Score={behavior['q_score_total']}. "
                    f"象限分布: {behavior.get('quadrants',{})}. "
                    f"请用3句话总结: 1)本周最值得保留的好习惯 2)最需要纠正的坏动作 3)下周一个具体目标"
                )
                summary = self._llm.chat(prompt, max_tokens=200, temperature=0.3,
                                        task="review_system",   # 账本 A131：落 llm_calls.task
                                        system="你是交易复盘教练。简洁、具体、可执行。")
            except Exception:
                pass

        return {
            "behavior": behavior,
            "scenarios_stored": scenario_count,
            "llm_summary": summary,
            "action": behavior.get("action", ""),
        }
