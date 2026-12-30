"""估值数据每日采集 — 收盘后采集腾讯财经 PE/PB/市值/换手率落库。

为 ML 估值/流动性因子积累历史（和资金流特征一样的「积累→启用」模式，
积累满 30 天后可接入 FeatureEngineer）。

数据源: 腾讯财经 qt.gtimg.cn（HTTP GBK，不封 IP）
落库: valuation_daily 表

用法:
    python collect_valuation.py           # 采集当天（收盘后）
    python collect_valuation.py --init    # 初始化表结构
"""

import sys
import sqlite3
from datetime import date, datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def init_table():
    """创建 valuation_daily 表。"""
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS valuation_daily (
            symbol TEXT,
            date TEXT,
            price REAL,
            pe_ttm REAL,
            pb REAL,
            mcap_yi REAL,
            float_mcap_yi REAL,
            turnover_pct REAL,
            limit_up REAL,
            limit_down REAL,
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_val_date ON valuation_daily(date)")
    conn.commit()
    conn.close()
    print("表 valuation_daily 已就绪")


def get_target_symbols():
    """采集目标: 持仓 + 活跃池股票（成交额 Top50）。"""
    conn = sqlite3.connect(DB)
    symbols = set()
    for r in conn.execute("SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0"):
        symbols.add(r[0])
    for r in conn.execute(
        "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND amount>10000000 AND code NOT LIKE '5%' AND code NOT LIKE '1%' "
        "ORDER BY amount DESC LIMIT 50"):
        symbols.add(r[0])
    conn.close()
    return sorted(symbols)


def collect():
    """采集当天估值数据。"""
    # 交易日检查: 用交易日历(识别法定节假日), 非交易日跳过
    from src.utils.calendar import get_calendar
    if not get_calendar().is_trading_day(date.today()):
        print(f"非交易日({date.today()}), 跳过估值采集")
        return 0
    from src.data.sources.tencent_client import get_quotes

    today = str(date.today())
    symbols = get_target_symbols()
    print(f"目标 {len(symbols)} 只股票，批量拉取腾讯财经估值...")

    # 分批（腾讯财经 URL 长度限制，每批 50）
    quotes = {}
    for i in range(0, len(symbols), 50):
        batch = symbols[i:i + 50]
        quotes.update(get_quotes(batch))

    if not quotes:
        print("  [FAIL] 估值拉取失败")
        return 0
    print(f"  返回 {len(quotes)} 只股票的估值")

    conn = sqlite3.connect(DB)
    stored = 0
    failed = 0
    for sym in symbols:
        q = quotes.get(sym)
        if q is None:
            failed += 1
            continue
        try:
            conn.execute(
                """INSERT OR REPLACE INTO valuation_daily
                   (symbol, date, price, pe_ttm, pb, mcap_yi, float_mcap_yi,
                    turnover_pct, limit_up, limit_down)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (sym, today, q.get("price", 0), q.get("pe_ttm", 0), q.get("pb", 0),
                 q.get("mcap_yi", 0), q.get("float_mcap_yi", 0), q.get("turnover_pct", 0),
                 q.get("limit_up", 0), q.get("limit_down", 0)),
            )
            stored += 1
        except Exception:
            failed += 1

    conn.commit()
    conn.close()
    print(f"\n估值采集完成: {stored} 成功, {failed} 失败")

    # 失败告警: 成功数不足目标 80% 时推飞书(避免像 08-20 那样静默漏采)
    if len(symbols) >= 20 and stored < int(len(symbols) * 0.8):
        try:
            from src.utils.notify import get_notifier
            get_notifier().send(
                "估值采集告警",
                f"{today} 估值仅采 {stored}/{len(symbols)} 只(失败 {failed})，覆盖率 {stored/len(symbols):.0%} — 检查腾讯财经接口")
        except Exception:
            pass
    return stored


if __name__ == "__main__":
    print(f"=== 估值数据采集 {datetime.now().strftime('%H:%M:%S')} ===")
    if "--init" in sys.argv:
        init_table()
    else:
        init_table()
        try:
            n = collect()
        except Exception as e:
            # 采集崩溃(如 08-20 ImportError)会静默烧掉当日数据 → 推飞书告警
            print(f"[FAIL] 估值采集异常: {e}")
            try:
                from src.utils.notify import get_notifier
                get_notifier().send("估值采集异常", f"{date.today()} collect_valuation 崩溃: {e}")
            except Exception:
                pass
            n = 0
        conn = sqlite3.connect(DB)
        total = conn.execute("SELECT COUNT(*), COUNT(DISTINCT date) FROM valuation_daily").fetchone()
        conn.close()
        print(f"累计: {total[0]} 行, {total[1]} 个日期")
