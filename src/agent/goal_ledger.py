"""Goal 账本 — 目标-研究分离（借鉴 Vibe-Trading 的 Goal ledger 设计）。

核心思想：信号（想买）≠ 决策（值得买）。每个 BUY 意图先经过「研究验证
闸门」，硬否决冲动追高与缺乏研究支撑的决策（区别于 _calc_confidence 的
软惩罚——那里是降置信度，这里是直接拒绝）。决策链路写入 goal_ledger 表，
可追溯每一个「信号 → 执行/否决」。

用法:
    from src.agent.goal_ledger import validate_buy_intent
    ok, reason = validate_buy_intent(signal, account)
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 硬闸门阈值（软惩罚管不到的极端场景）
CHASE_REJECT_PCT = 8.0     # 涨幅 > 8% 硬否决（对应 _calc_confidence 的 -0.15 档）
MIN_RESEARCH_CONF = 0.5    # 置信度 < 0.5 硬否决（研究不足）


def _init_table():
    try:
        conn = sqlite3.connect(DB)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS goal_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT, account TEXT, symbol TEXT,
                intent TEXT, verdict TEXT, reason TEXT,
                confidence REAL, created_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_gl_date ON goal_ledger(date)")
        conn.commit()
        conn.close()
    except Exception:
        pass


def record(symbol: str, account: str, intent: str, verdict: str,
           reason: str, confidence: float) -> None:
    """记录一次决策到 Goal 账本。"""
    try:
        _init_table()
        conn = sqlite3.connect(DB)
        conn.execute(
            "INSERT INTO goal_ledger(date,account,symbol,intent,verdict,reason,confidence,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (datetime.now().strftime("%Y-%m-%d"), account, symbol, intent,
             verdict, reason, confidence, datetime.now().isoformat()),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        logger.debug("goal_ledger 记录失败: %s", e)


def validate_buy_intent(signal: dict, account: str = "main_paper") -> tuple[bool, str]:
    """研究验证闸门：判断 BUY 意图是否值得执行（而非冲动追高）。

    Args:
        signal: BUY 信号 dict（含 symbol/reason/confidence）。
        account: 账户名。

    Returns:
        (approved, reason)：approved=True 表示通过研究验证可执行。
    """
    symbol = str(signal.get("symbol", ""))
    reason = str(signal.get("reason", ""))
    conf = float(signal.get("confidence", 0.5) or 0.5)

    # 从 reason 解析涨跌幅（如 "涨+6.2%放量"）
    m = re.search(r"([+-]?\d+\.?\d*)%", reason)
    chg = float(m.group(1)) if m else 0.0

    # 1. 极端追高硬否决
    if chg > CHASE_REJECT_PCT:
        record(symbol, account, reason, "rejected", f"追高(涨{chg:.1f}%)", conf)
        return False, f"追高否决(涨{chg:.1f}%，需回调再研究)"

    # 2. 研究不足硬否决
    if conf < MIN_RESEARCH_CONF:
        record(symbol, account, reason, "rejected", f"研究不足(置信度{conf:.2f})", conf)
        return False, f"研究不足(置信度{conf:.2f})"

    record(symbol, account, reason, "approved", "通过研究验证", conf)
    return True, "通过研究验证"
