"""基金季报重仓股采集 — 大资金真实调仓信号。

头部基金经理的季度重仓股变化，是「真金白银」的大资金调仓痕迹
（区别于蚂蚁财富/雪球达人的不可验证晒单）。数据源 AKShare 东财接口，
季度披露（Q1/Q2/Q3/Q4），滞后约 1 个月但真实可验证。

数据源: ak.fund_portfolio_hold_em
落库: fund_holdings 独立表（不碰现有任何表）
"""

import re
import sqlite3
from datetime import datetime

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 头部基金经理代表基金（代码, 名称, 经理）
HEAD_FUNDS = [
    ("005827", "易方达蓝筹精选", "张坤"),
    ("110011", "易方达优质企业", "张坤"),
    ("003095", "中欧医疗健康", "葛兰"),
    ("260108", "景顺长城新兴成长", "刘彦春"),
    ("161005", "富国天惠成长", "朱少醒"),
    ("163406", "兴全合润", "谢治宇"),
    ("110022", "易方达消费行业", "萧楠"),
    ("005491", "汇添富消费行业", "胡昕炜"),
    ("007119", "睿远成长价值", "傅鹏博"),
    ("001714", "工银文体产业", "袁芳"),
    ("519068", "汇添富成长焦点", "雷鸣"),
    ("001875", "前海开源沪港深优势", "曲扬"),
    ("001102", "前海开源国家比较优势", "曲扬"),
    ("161726", "招商中证白酒", "侯昊"),
    ("001632", "天弘中证食品饮料", "沙川"),
    ("003096", "中欧医疗创新", "葛兰"),
    ("005598", "广发中证全指医药卫生", "陆志明"),
    ("002692", "富国中证新能源车", "牛志冬"),
    ("161028", "富国中证新能源汽车", "牛志冬"),
    ("001618", "天弘中证电子", "张子法"),
]


def _parse_quarter(raw: str) -> str:
    """解析季度字段 '2026年1季度股票投资明细' → '2026Q1'。"""
    m = re.search(r"(\d{4})年(\d)季度", str(raw))
    if m:
        return f"{m.group(1)}Q{m.group(2)}"
    return str(raw)


def init_table():
    """创建 fund_holdings 表（独立表，幂等）。"""
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fund_holdings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fund_code TEXT,
            fund_name TEXT,
            manager TEXT,
            stock_code TEXT,
            stock_name TEXT,
            ratio REAL,
            shares REAL,
            market_value REAL,
            quarter TEXT,
            created_at TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_fh_stock ON fund_holdings(stock_code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_fh_quarter ON fund_holdings(quarter)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_fh_unique "
                 "ON fund_holdings(fund_code, stock_code, quarter)")
    conn.commit()
    conn.close()


def fetch_fund_holdings(fund_code: str, fund_name: str, manager: str, year: str) -> int:
    """采集单只基金某年的季报重仓股，落库（幂等：先删该基金该年再插）。

    Returns:
        落库记录数。
    """
    try:
        import akshare as ak
        df = ak.fund_portfolio_hold_em(symbol=fund_code, date=year)
    except Exception as e:
        logger.warning("基金 %s 持仓采集失败: %s", fund_code, e)
        return 0

    if df is None or df.empty:
        return 0

    init_table()
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM fund_holdings WHERE fund_code=? AND quarter LIKE ?",
                 (fund_code, f"{year}Q%"))
    count = 0
    for _, r in df.iterrows():
        try:
            stock_code = str(r.get("股票代码", "")).strip()
            if not stock_code:
                continue
            quarter = _parse_quarter(r.get("季度", ""))
            conn.execute(
                """INSERT INTO fund_holdings
                   (fund_code, fund_name, manager, stock_code, stock_name,
                    ratio, shares, market_value, quarter, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    fund_code, fund_name, manager, stock_code,
                    str(r.get("股票名称", "")).strip() or None,
                    float(r.get("占净值比例", 0) or 0),
                    float(r.get("持股数", 0) or 0),
                    float(r.get("持仓市值", 0) or 0),
                    quarter,
                    datetime.now().isoformat(),
                ),
            )
            count += 1
        except Exception:
            continue
    conn.commit()
    conn.close()
    return count


def collect_all(year: str) -> int:
    """采集所有头部基金的季报重仓股。"""
    total = 0
    for fund_code, fund_name, manager in HEAD_FUNDS:
        n = fetch_fund_holdings(fund_code, fund_name, manager, year)
        total += n
        print(f"  {fund_code} {fund_name}({manager}): {n} 条")
    return total
