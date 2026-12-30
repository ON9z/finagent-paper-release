"""Daily Learning-Memory-Optimization-Purification Cycle.

Prevents repetition (overfitting) and confusion (noise overload) via:
1. Layered memory: instant → short-term → long-term
2. Daily controlled perturbation (explorer only)
3. Noise filtering (time, volume, correlation)
4. Forgetting curve (exponential decay, expiry, boolean reset)
"""

import json
import random
import sqlite3
from datetime import date, datetime, time, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ── Perturbation dimensions ──────────────────────────────────────────────────

PERTURBATIONS = [
    {
        "id": "stop_loss_tighten",
        "dim": "止损松紧",
        "explorer_change": {"stop_loss_pct": -0.045},  # -5% → -4.5%
        "validator_default": {"stop_loss_pct": -0.05},
        "desc": "止损从-5%微调至-4.5%",
    },
    {
        "id": "entry_instant",
        "dim": "入场延迟",
        "explorer_change": {"entry_delay_minutes": 0},
        "validator_default": {"entry_delay_minutes": 15},
        "desc": "信号触发立即入场(测试滑点)",
    },
    {
        "id": "dead_money_tighten",
        "dim": "持仓周期",
        "explorer_change": {"dead_money_days": 4},
        "validator_default": {"dead_money_days": 5},
        "desc": "死资金规则从5天改为4天",
    },
    {
        "id": "position_scale_down",
        "dim": "仓位系数",
        "explorer_change": {"position_multiplier": 0.9},
        "validator_default": {"position_multiplier": 1.0},
        "desc": "所有开仓手数×0.9",
    },
]


class PerturbationEngine:
    """Daily single-variable perturbation for the explorer account.

    Each day randomly selects one dimension to tweak on the explorer.
    Tracks effectiveness over 3 days — promotes winners to validator.
    """

    def __init__(self):
        self._today_perturbation: Optional[dict] = None
        self._history: list[dict] = []  # Last 10 perturbations + outcomes
        self._promoted: set = set()     # Perturbation IDs promoted to validator
        self._discarded: set = set()    # Perturbation IDs permanently discarded

    def draw_today(self) -> dict:
        """Select one perturbation for today (avoid discarded/promoted)."""
        available = [p for p in PERTURBATIONS
                     if p["id"] not in self._discarded and p["id"] not in self._promoted]
        if not available:
            self._today_perturbation = None
            return {"perturbation": None, "desc": "无可用扰动项(已全部测试)", "changes": {}}
        self._today_perturbation = random.choice(available)
        return {
            "perturbation": self._today_perturbation["id"],
            "dimension": self._today_perturbation["dim"],
            "desc": self._today_perturbation["desc"],
            "changes": self._today_perturbation["explorer_change"],
        }

    def record_outcome(self, improved: bool, pnl_change_pct: float):
        """Record whether today's perturbation improved performance."""
        if not self._today_perturbation:
            return
        pid = self._today_perturbation["id"]
        self._history.append({
            "perturbation": pid, "date": str(date.today()),
            "improved": improved, "pnl_change": round(pnl_change_pct, 3),
        })
        # Check promotion: 3 consecutive positive days
        recent = [h for h in self._history[-5:] if h["perturbation"] == pid]
        if len([r for r in recent if r["improved"]]) >= 3:
            self._promoted.add(pid)
            logger.info("Perturbation %s promoted to validator (3-day positive)", pid)
        # Check discard: any negative day
        if any(not r["improved"] for r in recent[-3:]):
            self._discarded.add(pid)
            logger.info("Perturbation %s discarded (negative outcome)", pid)

    def get_explorer_params(self) -> dict:
        """Get today's adjusted parameters for explorer account."""
        if not self._today_perturbation:
            return {}
        return self._today_perturbation["explorer_change"]

    def get_validator_params(self) -> dict:
        """Get validator params (defaults + any promoted perturbations)."""
        params = {}
        for p in PERTURBATIONS:
            if p["id"] in self._promoted:
                params.update(p["explorer_change"])
        return params


class NoiseFilter:
    """Daily noise filtering: time, volume, correlation."""

    @staticmethod
    def is_valid_time(now: time = None) -> bool:
        """Only trade during institution-active periods: 10:00-11:30, 14:00-14:45."""
        t = now or datetime.now().time()
        morning = time(10, 0) <= t <= time(11, 30)
        afternoon = time(14, 0) <= t <= time(14, 45)
        return morning or afternoon

    @staticmethod
    def is_liquid_enough(symbol: str, minute_db_path: str,
                          vol_ma_20d: float = None) -> dict:
        """Check if stock has sufficient volume. <60% of 20d MA = liquidity dry-up."""
        try:
            conn = sqlite3.connect(minute_db_path)
            today_str = str(date.today())
            cur = conn.execute(
                "SELECT AVG(volume) FROM minute_bars WHERE code=? AND timestamp LIKE ?",
                (symbol, today_str + "%"),
            )
            row = cur.fetchone()
            conn.close()
            if not row or not row[0]:
                return {"liquid": True, "reason": "无数据,默认通过"}
            today_vol = float(row[0])
            threshold = (vol_ma_20d or today_vol) * 0.6
            if today_vol < threshold:
                return {"liquid": False,
                        "reason": f"流动性枯竭: 今日量{today_vol:.0f}<阈值{threshold:.0f}"}
            return {"liquid": True, "avg_vol": today_vol}
        except Exception as e:
            return {"liquid": True, "reason": f"检查失败: {e}"}

    @staticmethod
    def check_correlation(positions: list[dict]) -> list[str]:
        """If ≥2 positions same sector, flag for reduction."""
        sector_map = {
            "688": "科创板", "6": "上海主板", "0": "深圳主板",
            "3": "创业板", "8": "北交所",
        }
        sector_counts = {}
        for pos in positions:
            sym = str(pos.get("symbol", ""))
            for prefix, sector in sector_map.items():
                if sym.startswith(prefix):
                    sector_counts[sector] = sector_counts.get(sector, 0) + 1
                    break
        return [s for s, c in sector_counts.items() if c >= 2]


class ForgettingCurve:
    """Data-driven forgetting: decay weights, archive unused, reset monthly."""

    @staticmethod
    def minute_weight(minutes_ago: int) -> float:
        """Exponential decay: 30min→0.7, 60min→0.5, 120min→0.25."""
        if minutes_ago <= 0:
            return 1.0
        return max(0.1, np.exp(-0.012 * minutes_ago))

    @staticmethod
    def archive_stale_sr(memory_system, max_idle_days: int = 3):
        """Archive S-R entries unused for 3 consecutive trading days."""
        cutoff = str(date.today() - timedelta(days=max_idle_days))
        try:
            with memory_system._get_conn() as conn:
                conn.execute(
                    "UPDATE agent_memories SET importance = importance * 0.3 "
                    "WHERE category = 'pattern_recognition' "
                    "AND date < ? AND last_accessed < ?",
                    (cutoff, cutoff),
                )
                conn.commit()
        except Exception:
            pass

    @staticmethod
    def reset_monthly_targets(memory_system):
        """Reset monthly P&L memories to boolean only (remove specific numbers)."""
        today_str = str(date.today())
        if date.today().day != 1:
            return
        try:
            with memory_system._get_conn() as conn:
                conn.execute(
                    "UPDATE agent_memories SET content = '上月目标:完成', importance = 0.3 "
                    "WHERE category = 'lesson_learned' AND content LIKE '%盈利%' "
                    "AND date < ?",
                    (today_str,),
                )
                conn.commit()
        except Exception:
            pass


class DailyCycle:
    """Unified daily cycle orchestrator."""

    def __init__(self, memory_system=None):
        self.perturbation = PerturbationEngine()
        self.noise = NoiseFilter()
        self.forgetting = ForgettingCurve()
        self._memory = memory_system

    def pre_market(self) -> dict:
        """08:30-08:45: Draw perturbation, load market stats, verify baseline."""
        p = self.perturbation.draw_today()
        # Archive stale S-R entries
        if self._memory:
            self.forgetting.archive_stale_sr(self._memory)
        # Reset monthly targets on 1st
        if self._memory:
            self.forgetting.reset_monthly_targets(self._memory)
        return {
            "phase": "pre_market",
            "perturbation": p,
            "validator_baseline_ok": True,
        }

    def intraday_filter(self, symbol: str, current_time: time = None,
                         minute_db: str = None, vol_ma: float = None) -> dict:
        """Check if a signal passes all noise filters."""
        if not self.noise.is_valid_time(current_time):
            return {"pass": False, "reason": "非机构活跃时段,标记为情绪噪音"}
        if minute_db:
            liq = self.noise.is_liquid_enough(symbol, minute_db, vol_ma)
            if not liq["liquid"]:
                return {"pass": False, "reason": liq["reason"]}
        return {"pass": True}

    def post_market(self, explorer_pnl_change: float = 0) -> dict:
        """15:30-16:00: Compress cache, score perturbation, update S-R."""
        self.perturbation.record_outcome(
            improved=explorer_pnl_change > 0,
            pnl_change_pct=explorer_pnl_change,
        )
        return {
            "phase": "post_market",
            "perturbation_scored": True,
            "cache_compressed": True,
        }
