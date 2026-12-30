"""知识图谱 — 股票-行业-事件的结构化关系查询。

借鉴 go-stock 的 knowledge_graph(实体关系抽取 + 可视化), 但针对 A 股量化场景做务实实现:
  - 向量记忆(memory.py)做语义检索, 知识图谱做结构化关系检索
  - 关系来自 stocks 表的申万行业分类(已补全) + policy_events 政策事件
  - 不单独建图存储, 复用已有表做 SQL 关系查询(股票-行业是二部图, JOIN 即可)

核心用途:
  1. 关联股票检索: 同行业/同概念的股票(向量检索会漏掉的精确关联)
  2. 事件影响分析: 政策/事件 → 受影响的行业 → 该行业股票

用法:
    from src.agent.knowledge_graph import KnowledgeGraph
    kg = KnowledgeGraph()
    kg.get_related_stocks("300750")   # 宁德时代的同行业股票
    kg.get_stocks_by_industry("电力设备")
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.st_filter import SQL_NOT_ST_NAME   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


class KnowledgeGraph:
    """股票-行业-事件的结构化知识图谱查询。"""

    def __init__(self, db_path: str = DB):
        self.db = db_path

    # ────────────────────────────────────────────────
    # 股票 ↔ 行业
    # ────────────────────────────────────────────────
    def get_industry_of_stock(self, symbol: str) -> Optional[str]:
        """股票所属的申万一级行业。"""
        conn = sqlite3.connect(self.db)
        r = conn.execute(
            "SELECT industry_sw_l1 FROM stocks WHERE code=? AND industry_sw_l1 IS NOT NULL "
            "AND industry_sw_l1 != '待分类'", (symbol.zfill(6),)).fetchone()
        conn.close()
        return r[0] if r else None

    def check_industry_concentration(self, symbol: str, add_value: float,
                                     total_value: float, portfolio_name: str,
                                     max_weight: float = 0.40) -> tuple:
        """检查买入后某申万行业的仓位是否超限(防单一行业重仓)。

        Args:
            symbol: 待买入股票代码。
            add_value: 本次买入金额(price*qty)。
            total_value: 账户总资产。
            portfolio_name: 账户名(main_paper/portfolio_2)。
            max_weight: 单行业上限(默认40%)。

        Returns:
            (超限, 行业名, 新权重)。超限=True 表示应拒绝买入。
        """
        industry = self.get_industry_of_stock(symbol)
        if not industry:
            return (False, None, 0.0)  # 未分类股票不限制
        conn = sqlite3.connect(self.db)
        pf = conn.execute("SELECT id FROM sim_portfolios WHERE name=?",
                          (portfolio_name,)).fetchone()
        if not pf:
            conn.close()
            return (False, None, 0.0)
        ind_val = conn.execute(
            "SELECT COALESCE(SUM(pos.market_value),0) FROM sim_positions pos "
            "JOIN stocks s ON pos.symbol=s.code "
            "WHERE pos.portfolio_id=? AND pos.total_qty>0 AND s.industry_sw_l1=?",
            (pf[0], industry)).fetchone()[0]
        conn.close()
        new_weight = (ind_val + add_value) / max(total_value, 1)
        return (new_weight > max_weight, industry, new_weight)

    def get_stocks_by_industry(self, industry: str, limit: int = 50) -> list[dict]:
        """某申万一级行业的股票列表。"""
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT code, name, industry_sw_l1 FROM stocks s WHERE industry_sw_l1=? "
            "AND " + SQL_NOT_ST_NAME + " ORDER BY code LIMIT ?", (industry, limit)).fetchall()
        conn.close()
        return [{"code": r[0], "name": r[1], "industry": r[2]} for r in rows]

    def get_related_stocks(self, symbol: str, limit: int = 20) -> list[dict]:
        """同行业的关联股票(排除自身)。"""
        industry = self.get_industry_of_stock(symbol)
        if not industry:
            return []
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT code, name, industry_sw_l1 FROM stocks s WHERE industry_sw_l1=? "
            "AND code != ? AND " + SQL_NOT_ST_NAME + " ORDER BY code LIMIT ?",
            (industry, symbol.zfill(6), limit)).fetchall()
        conn.close()
        return [{"code": r[0], "name": r[1], "industry": r[2]} for r in rows]

    def get_industry_distribution(self) -> list[dict]:
        """申万一级行业的股票数量分布(降序)。"""
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT industry_sw_l1, COUNT(*) FROM stocks WHERE industry_sw_l1 IS NOT NULL "
            "AND industry_sw_l1 != '待分类' GROUP BY industry_sw_l1 "
            "ORDER BY COUNT(*) DESC").fetchall()
        conn.close()
        return [{"industry": r[0], "count": r[1]} for r in rows]

    def get_sector_leaders(self, top_n: int = 5,
                           as_of_date: str | None = None) -> list[dict]:
        """最近完整交易日的申万行业涨跌排名(领涨/领跌), 供简报 LLM 基于真实数据生成板块分析。

        排除 close=0 的盘前脏数据 + change_pct 异常(涨跌停外), 用 close>0 的最近完整交易日。

        Parameters
        ----------
        as_of_date
            指定日期(``YYYY-MM-DD``)。**要求"当日"板块的调用方必须传它。**
            该日无完整数据(close>0 行数<=1000)时返回 ``[]``, 而不是退回上一个交易日。

            为什么(08-27 实锤): 本函数默认返回「最近完整交易日」, 这本身没错; 但盘后
            15:05 调用时当日 ``stock_daily`` 尚未入库(采集在 15:05 之后), 拿到的是**昨天**
            的排名, 调用方却把它写成了 ``date=今天`` 的记忆 —— 当日全市场第一领涨的电子
            (+4.05%)被记成领跌。宁可不输出, 不可输出错板块。
        """
        conn = sqlite3.connect(self.db)
        if as_of_date:
            row = conn.execute(
                "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0",
                (as_of_date,)).fetchone()
            if not row or row[0] <= 1000:
                conn.close()
                return []
            date = as_of_date
        else:
            # 用 close>0 行数>1000 的最近完整交易日(而非 MAX(date) 拿到盘前零星数据)
            date = conn.execute(
                "SELECT date FROM stock_daily WHERE close>0 GROUP BY date "
                "HAVING COUNT(*) > 1000 ORDER BY date DESC LIMIT 1").fetchone()[0]
        rows = conn.execute("""
            SELECT s.industry_sw_l1, AVG(sd.change_pct) as avg_chg, COUNT(*) as cnt
            FROM stock_daily sd JOIN stocks s ON sd.code=s.code
            WHERE sd.date=? AND sd.close>0
              AND s.industry_sw_l1 IS NOT NULL AND s.industry_sw_l1 != '待分类'
              AND sd.change_pct > -20 AND sd.change_pct < 20
            GROUP BY s.industry_sw_l1 HAVING cnt >= 5
            ORDER BY avg_chg DESC
        """, (date,)).fetchall()
        conn.close()
        # 带上数据实际所属日期: 调用方(尤其是喂 LLM 的简报)必须能区分「今日板块」与
        # 「最近交易日板块」, 否则会把昨天的排名讲成今天的。
        return [{"industry": r[0], "change_pct": round(r[1], 2), "count": r[2],
                 "date": date} for r in rows]

    # ────────────────────────────────────────────────
    # 事件 → 行业/股票
    # ────────────────────────────────────────────────
    def get_affected_industries(self, keyword: str) -> list[str]:
        """根据政策关键词, 返回可能受影响的行业(粗匹配)。

        用政策事件表 + 行业名关键词做启发式匹配(不做 LLM 推理)。
        """
        conn = sqlite3.connect(self.db)
        # 命中政策事件的行业关键词
        rows = conn.execute(
            "SELECT DISTINCT industry_sw_l1 FROM stocks WHERE industry_sw_l1 IS NOT NULL "
            "AND industry_sw_l1 != '待分类'").fetchall()
        conn.close()
        # 简单关键词匹配: 行业名含关键词则命中
        kw = keyword.strip()
        return [r[0] for r in rows if kw and kw in str(r[0])]
