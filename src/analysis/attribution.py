"""收益归因分析 — 判断收益是真 alpha 还是市场 beta。

借鉴 Barra 式归因的 A 股务实简化:
  - 市场因子: 沪深300 涨跌(同期)
  - 行业因子: 申万一级行业暴露(已补全)
  - 结论: 账户收益中多少来自 beta(市场/行业), 多少是残差 alpha(选股能力)

核心回答: "这套系统是选股能力, 还是碰巧押对了市场/行业"。

用法:
    from src.analysis.attribution import AttributionAnalyzer
    r = AttributionAnalyzer().analyze("main_paper")
    r = AttributionAnalyzer().analyze("portfolio_2")
"""
from __future__ import annotations

import sqlite3
from datetime import date

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


class AttributionAnalyzer:
    """账户收益归因分析器。"""

    def __init__(self, db_path: str = DB):
        self.db = db_path

    def analyze(self, portfolio_name: str) -> dict:
        """对某账户做收益归因, 返回结构化报告。"""
        conn = sqlite3.connect(self.db)

        # 1. 账户总资产 = 现金 + 持仓市值
        pf = conn.execute("SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?",
                          (portfolio_name,)).fetchone()
        if not pf:
            conn.close()
            return {"error": f"账户 {portfolio_name} 不存在"}
        pf_id, cash, init_capital = pf
        pos_value = conn.execute(
            "SELECT COALESCE(SUM(market_value), 0) FROM sim_positions "
            "WHERE portfolio_id=? AND total_qty>0", (pf_id,)).fetchone()[0]
        total_value = cash + pos_value
        if not init_capital or init_capital <= 0:
            init_capital = total_value  # fallback: 无初始资金记录时用当前值
        account_return = (total_value - init_capital) / init_capital

        # 2. 测量期间(首笔成交日 ~ 最新市场数据日)
        #    账户收益 = 当前市值/初始资金, 是市值口径(标记到最新收盘); 基准必须覆盖同一窗口。
        #    原用 MAX(executed_at) 作 end —— 持仓不动时(如 portfolio_2 自 08-27 买入 513310 后
        #    未再交易)基准窗口停在建仓日, 与账户收益窗口错位, 超额收益被算错(09-07 实锤:
        #    简报显示区间 08-27, 而账户收益按最新市值 +2.06% 算)。
        trade_range = conn.execute(
            "SELECT MIN(substr(executed_at,1,10)) FROM sim_trades WHERE portfolio_id=?",
            (pf_id,)).fetchone()
        bench_return = 0.0
        start_date = end_date = None
        if trade_range and trade_range[0]:
            start_date = trade_range[0]
            end_date = conn.execute(
                "SELECT MAX(date) FROM index_daily WHERE code='000300' AND close>0"
            ).fetchone()[0]
            # 用子查询取起止收盘价
            r0 = conn.execute(
                "SELECT close FROM index_daily WHERE code='000300' AND date>=? "
                "ORDER BY date LIMIT 1", (start_date,)).fetchone()
            r1 = conn.execute(
                "SELECT close FROM index_daily WHERE code='000300' AND date<=? "
                "ORDER BY date DESC LIMIT 1", (end_date,)).fetchone()
            if r0 and r1 and r0[0] > 0:
                bench_return = (r1[0] - r0[0]) / r0[0]

        # 3. 超额收益
        excess = account_return - bench_return

        # 4. 行业暴露(当前持仓按申万一级行业分组)
        industry_weights = self._industry_weights(conn, pf_id, pos_value)

        # 5. 结论
        verdict = self._verdict(excess, account_return, bench_return)

        conn.close()
        return {
            "portfolio": portfolio_name,
            "init_capital": init_capital,
            "total_value": round(total_value, 2),
            "account_return": round(account_return, 4),
            "benchmark": "沪深300",
            "benchmark_return": round(bench_return, 4),
            "excess_return": round(excess, 4),
            "period": f"{start_date} ~ {end_date}",
            "industry_weights": industry_weights,
            "verdict": verdict,
        }

    @staticmethod
    def _industry_weights(conn, pf_id, pos_value) -> list[dict]:
        """当前持仓的行业权重(降序)。"""
        if pos_value <= 0:
            return []
        rows = conn.execute(
            "SELECT COALESCE(s.industry_sw_l1, '待分类') AS industry, "
            "SUM(pos.market_value) AS mv "
            "FROM sim_positions pos LEFT JOIN stocks s ON pos.symbol=s.code "
            "WHERE pos.portfolio_id=? AND pos.total_qty>0 "
            "GROUP BY industry ORDER BY mv DESC", (pf_id,)).fetchall()
        return [
            {"industry": r[0], "weight": round(r[1] / pos_value, 4)}
            for r in rows
        ]

    @staticmethod
    def _verdict(excess: float, account_return: float, bench_return: float) -> str:
        """归因结论。"""
        if excess > 0.05:
            return f"显著超额收益({excess:+.1%}), 存在选股/行业 alpha 迹象"
        if excess > 0.01:
            return f"小幅超额({excess:+.1%}), 主要靠市场 beta, alpha 有限"
        if excess > -0.01:
            return f"与基准持平({excess:+.1%}), 收益≈市场 beta, 无明显 alpha"
        return f"跑输基准({excess:+.1%}), 策略在亏 beta 或负 alpha"
