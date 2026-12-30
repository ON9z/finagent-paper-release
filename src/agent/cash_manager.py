"""现金管理(逆回购/货基) — 09-03 组合思维第一层。

背景: 鳄鱼 99.8% 现金裸躺(0 收益), 50 万账户每年白丢 ~1 万。国债逆回购(GC001)年化 1.5-2.5%
(月末季末冲高), 场内货基(511990 等)~1.5-2%。这是纯确定性收敛、零风险、零预测——最极致的
非量化「现金红利」。本模块只做两件事:
  1. 报告当前闲置现金 + 白丢的逆回购收益(今日/年化)。
  2. (可选) 把现金收益按日记录到 sim_daily_snapshots 的 cash_yield 列, 让复盘归因区分
     「策略 alpha」与「现金红利」, 不污染策略 PnL。

用法:
  python -m src.agent.cash_manager            # 报告双账户闲置现金 + 白丢收益
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 逆回购保守年化(GC001 长期中枢 ~1.8%, 月末季末可冲 3-5%)
REPO_ANNUAL = 0.018


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def get_idle_cash() -> dict:
    """读双账户当前闲置现金(sim_portfolios 实时 + 最新快照)。"""
    c = _conn()
    pf = {}
    for pid, name, cash in c.execute(
            "SELECT id, name, cash FROM sim_portfolios WHERE is_active=1 ORDER BY id"):
        pf[name] = {"portfolio_id": pid, "cash": cash}
    # 最新快照日期 + 现金(仅作对照, 见下方 cash 字段)
    latest = {}
    for pid, d, cash in c.execute(
            "SELECT portfolio_id, date, cash FROM sim_daily_snapshots "
            "WHERE (portfolio_id, date) IN (SELECT portfolio_id, MAX(date) FROM sim_daily_snapshots GROUP BY portfolio_id)"):
        latest[pid] = {"date": d, "cash": cash}
    c.close()
    out = {}
    for name, v in pf.items():
        snap = latest.get(v["portfolio_id"], {})
        live = v["cash"]
        snap_cash = snap.get("cash")
        # 09-05 修: 旧逻辑「快照更权威」无条件优先快照, 但快照是 EOD 冻结的过去值,
        # 结算之后再有成交(sim_portfolios.cash 实时更新)快照就落后了 —— 实测 09-05 猎豹
        # 快照(09-03)¥33,374 vs 实时 ¥46,652, 差了 13k。实时 cash 恒 ≥ 快照新鲜度, 取实时。
        cash = live if live is not None else snap_cash
        out[name] = {
            "portfolio_id": v["portfolio_id"],
            "cash_live": live,
            "cash_snapshot": snap_cash,
            "snapshot_date": snap.get("date"),
            "cash": cash,
        }
    return out


def foregone_yield(cash: float, annual_rate: float = REPO_ANNUAL) -> dict:
    daily = cash * annual_rate / 365.0
    return {"daily": round(daily, 2), "annual": round(cash * annual_rate, 2),
            "rate": annual_rate}


def report() -> str:
    idle = get_idle_cash()
    lines = [f"== 现金管理报告 (逆回购年化 {REPO_ANNUAL:.1%}) =="]
    total_cash = 0.0
    for name, v in idle.items():
        cash = v["cash"]
        total_cash += cash
        fy = foregone_yield(cash)
        snap = v["snapshot_date"] or "?"
        lines.append(f"  {name:12s} 闲置现金 ¥{cash:,.0f} (当前, 快照{snap}) → "
                     f"白丢 ¥{fy['daily']}/日, ¥{fy['annual']:,}/年")
    fy = foregone_yield(total_cash)
    lines.append(f"  {'合计':12s} 闲置现金 ¥{total_cash:,.0f} → 白丢 ¥{fy['daily']}/日, "
                 f"¥{fy['annual']:,}/年")
    lines.append("  注: 现金收益未计入策略 PnL(策略不因躺现金而得分); 但实际部署时应做逆回购/货基收回这部分。")
    return "\n".join(lines)


def main():
    print(report())


if __name__ == "__main__":
    main()
