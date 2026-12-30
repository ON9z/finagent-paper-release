"""ETF 溢价率每日采集 — 盘后拉取全市场 ETF 的 IOPV/折价率落库。

数据来源: akshare fund_etf_spot_em (东财 ETF 实时列表, 已验证返回 IOPV实时估值 + 基金折价率)
  - 全市场约 700+ 只 ETF, 内部分页约 15 页 × ~1.5s ≈ 22s (约 0.7 req/s, 远低于东财封禁红线)
  - 溢价率 = -基金折价率 (akshare 折价率负值 = 溢价, 如 513310 折价 -11.02% = 溢价 11.02%)
  - 时序: 15:30/18:30 采集, 次日 15:05 盘后决策用 T-1 溢价率(跨境热炒 ETF 溢价持续高位, T-1 足够拦截)

落库: etf_premium_daily 表 (symbol, date, price, iopv, premium_rate)
  - premium_rate = 溢价率% (正=溢价买贵, 负=折价)

用法:
    python collect_etf_premium.py           # 采集当天
    python collect_etf_premium.py --init    # 初始化表结构
"""

import sys, sqlite3
sys.path.insert(0, ".")
from datetime import date, datetime

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def init_table():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS etf_premium_daily (
            symbol TEXT,
            date TEXT,
            price REAL,          -- 最新价(二级市场)
            iopv REAL,           -- IOPV 实时估值(净值)
            premium_rate REAL,   -- 溢价率% (正=溢价, 负=折价)
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_epd_date ON etf_premium_daily(date)")
    conn.commit()
    conn.close()
    print("表 etf_premium_daily 已就绪")


def collect():
    """采集最新 ETF 溢价率快照(akshare fund_etf_spot_em)。"""
    from src.utils.calendar import get_calendar
    if not get_calendar().is_trading_day(date.today()):
        print(f"非交易日({date.today()}), 跳过 ETF 溢价率采集")
        return -1          # ⭐ 2026-09-28：非交易日也是「没采到」⇒ 非零（⚠ 见 __main__ 的退码说明）
    try:
        import akshare as ak
        df = ak.fund_etf_spot_em()
    except Exception as e:
        print(f"  [FAIL] fund_etf_spot_em 失败: {e}")
        return -1          # ⭐ 2026-09-28：原为 `return 0` ⇒ 上游分不出成败（实伤见 __main__）
    if df is None or df.empty:
        print("  [FAIL] ETF 列表为空")
        return -1          # ⭐ 2026-09-28：同上

    snap_date = str(date.today())
    # akshare 返回有「数据日期」列时用它(更准确), 否则用今天
    if "数据日期" in df.columns:
        d = df["数据日期"].dropna()
        if len(d) > 0:
            snap_date = str(d.iloc[0])[:10]

    conn = sqlite3.connect(DB)
    stored = 0
    for _, row in df.iterrows():
        symbol = str(row.get("代码", "") or "")
        if not symbol or not symbol.isdigit() or len(symbol) != 6:
            continue
        price = row.get("最新价")
        iopv = row.get("IOPV实时估值")
        discount = row.get("基金折价率")
        # 跳过无净值/无折价率(货币ETF/新ETF 常缺 IOPV)
        if price is None or iopv is None or discount is None:
            continue
        try:
            price = float(price)
            iopv = float(iopv)
            discount = float(discount)
        except (TypeError, ValueError):
            continue
        if iopv <= 0:
            continue
        premium = round(-discount, 2)  # 折价率负值转溢价率
        try:
            conn.execute(
                "INSERT INTO etf_premium_daily(symbol,date,price,iopv,premium_rate) "
                "VALUES(?,?,?,?,?) "
                "ON CONFLICT(symbol,date) DO UPDATE SET "
                "price=excluded.price, iopv=excluded.iopv, premium_rate=excluded.premium_rate",
                (symbol, snap_date, price, iopv, premium))
            stored += 1
        except Exception:
            continue
    conn.commit()
    conn.close()
    print(f"ETF 溢价率采集完成: {stored} 只, 日期 {snap_date}")
    return stored


if __name__ == "__main__":
    print(f"=== ETF 溢价率每日采集 {datetime.now().strftime('%H:%M:%S')} ===")
    if "--init" in sys.argv:
        init_table()
    else:
        init_table()
        n = collect()
        if n > 0:
            conn = sqlite3.connect(DB)
            total = conn.execute("SELECT COUNT(*), COUNT(DISTINCT date) FROM etf_premium_daily").fetchone()
            conn.close()
            print(f"\n累计: {total[0]} 行, {total[1]} 个日期")
        # ⭐⭐ 2026-09-28 —— 问 DeepSeek 后的处方「**响亮失败**」（⚠ 两半里的【脚本】那半）：
        #   **退出码必须反映成败。** 实伤：本脚本三条失败路径原来全是 `return 0`，
        #   而这里的 `if n > 0` **只是不打印累计** ⇒ ⭐ **进程退出码恒为 0** ⇒
        #   上游 `evening_collect.bat` **分不出成功与失败** ⇒ 本表断更 5 天（09-18→09-28）**而无人知** ✓
        #   ⚠ **为什么现在改是【安全】的**：`evening_collect.bat` 里**没有 `&&`、没有 `if errorlevel`**
        #     （逐字是四条**独立**命令行）⇒ 非零退出**不会中断**后续步骤 ✓
        #   ⚠ **另一半（⛔ 未做）**：那个 bat **也不看退码** ⇒ 光改这里**仍没人看**
        #     ⇒ ⭐ 另一半 = 接进会被消费的通道（已在 `restart_and_verify.py`（08:00）里接哨兵）✓
        #   ⚠ **判据（可复跑）**：`python -X utf8 collect_etf_premium.py` ⇒
        #     ⭐ **失败时退出码必须非 0，且 stderr 有 `⛔` 那行**（⛔ 不是「跑了就算过」）✓
        if n <= 0:
            print(f"⛔ ETF 溢价率采集【没落到任何行】(n={n}；⚠ 0 与失败都算「没落」)",
                  file=sys.stderr)
            sys.exit(2)
        sys.exit(0)
