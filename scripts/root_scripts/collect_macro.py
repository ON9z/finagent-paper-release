"""宏观数据采集 — Baostock 货币供应/利率/准备金 落库, 补 regime 流动性-货币政策维度。

背景: regime.py 目前只有趋势/宽度/量/波动/北向(北向已停止披露), 缺「流动性-货币政策」维度。
Baostock 宏观接口免费稳定, 月频增量仅 ~4 请求(预算 0.01%), 完全在 50k/天限制内。

接口 (baostock_client.py 已封装):
  get_money_supply()           M0/M1/M2 同比/环比 (月频, 2007至今, 实测 235 行到 2026-07)
  get_deposit_rate()           央行基准存款利率 (变动才新增, 2015-10 后冻结, 13 行)
  get_loan_rate()              央行基准贷款利率 (同上, 13 行)
  get_required_reserve_ratio() 存款准备金率 (baostock 数据止步 2018-07, 22 行)

⚠️ 数据质量: 基准利率自 2015-10 后未变(现用 LPR 机制, baostock 无 LPR);
  准备金率 baostock 较旧。**最有价值的是货币供应 M1/M2 同比**(月频, 最新)。
  后续接入 ML 时优先用 m2_yoy / m1_yoy / m1_m2_scissor(剪刀差) 三个指标。

落库: market_data.db 的 macro_data 表 (indicator, period, value), PK(indicator, period)

用法:
    python collect_macro.py           # 采集全部(幂等 INSERT OR REPLACE)
    python collect_macro.py --init    # 初始化表
"""

import sys
import sqlite3
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def init_table():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS macro_data (
            indicator TEXT,
            period TEXT,
            value REAL,
            PRIMARY KEY (indicator, period)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_macro_ind ON macro_data(indicator)")
    conn.commit()
    conn.close()
    print("表 macro_data 已就绪")


def _f(v):
    """baostock 字符串数值 → float, 空串/None → 0.0。"""
    try:
        return float(v) if v not in ("", None) else 0.0
    except (TypeError, ValueError):
        return 0.0


def _collect_money_supply(conn) -> int:
    from src.data.sources.baostock_client import get_money_supply
    df = get_money_supply()
    if df.empty:
        print("  [WARN] 货币供应数据为空")
        return 0
    n = 0
    for _, r in df.iterrows():
        period = f"{r['statYear']}-{str(r['statMonth']).zfill(2)}"
        for src, dst in [("m0Month", "m0"), ("m0YOY", "m0_yoy"),
                         ("m1Month", "m1"), ("m1YOY", "m1_yoy"),
                         ("m2Month", "m2"), ("m2YOY", "m2_yoy")]:
            conn.execute("INSERT OR REPLACE INTO macro_data VALUES (?,?,?)",
                         (dst, period, _f(r.get(src))))
            n += 1
    # 派生: M1-M2 剪刀差(资金活化度) = m1_yoy - m2_yoy
    rows = conn.execute(
        "SELECT period, value FROM macro_data WHERE indicator='m1_yoy'").fetchall()
    m2 = dict(conn.execute(
        "SELECT period, value FROM macro_data WHERE indicator='m2_yoy'").fetchall())
    for period, m1y in rows:
        if period in m2:
            conn.execute("INSERT OR REPLACE INTO macro_data VALUES (?,?,?)",
                         ("m1_m2_scissor", period, round(m1y - m2[period], 4)))
            n += 1
    return n


def _collect_deposit_rate(conn) -> int:
    from src.data.sources.baostock_client import get_deposit_rate
    df = get_deposit_rate()
    n = 0
    for _, r in df.iterrows():
        period = str(r["pubDate"])
        for src, dst in [("demandDepositRate", "deposit_rate_demand"),
                         ("fixedDepositRate1Year", "deposit_rate_1y"),
                         ("fixedDepositRate3Year", "deposit_rate_3y")]:
            v = _f(r.get(src))
            if v <= 0:
                continue
            conn.execute("INSERT OR REPLACE INTO macro_data VALUES (?,?,?)",
                         (dst, period, v))
            n += 1
    return n


def _collect_loan_rate(conn) -> int:
    from src.data.sources.baostock_client import get_loan_rate
    df = get_loan_rate()
    n = 0
    for _, r in df.iterrows():
        period = str(r["pubDate"])
        for src, dst in [("loanRate6MonthTo1Year", "loan_rate_1y"),
                         ("loanRateAbove5Year", "loan_rate_5y"),
                         ("mortgateRateAbove5Year", "loan_rate_mortgage_5y")]:
            v = _f(r.get(src))
            if v <= 0:
                continue
            conn.execute("INSERT OR REPLACE INTO macro_data VALUES (?,?,?)",
                         (dst, period, v))
            n += 1
    return n


def _collect_reserve_ratio(conn) -> int:
    from src.data.sources.baostock_client import get_required_reserve_ratio
    df = get_required_reserve_ratio()
    n = 0
    for _, r in df.iterrows():
        period = str(r.get("effectiveDate") or r.get("pubDate"))
        for src, dst in [("bigInstitutionsRatioAfter", "reserve_ratio_big"),
                         ("mediumInstitutionsRatioAfter", "reserve_ratio_medium")]:
            v = _f(r.get(src))
            if v <= 0:
                continue
            conn.execute("INSERT OR REPLACE INTO macro_data VALUES (?,?,?)",
                         (dst, period, v))
            n += 1
    return n


def collect() -> dict:
    conn = sqlite3.connect(DB)
    n = 0
    for name, fn in [("货币供应", _collect_money_supply),
                     ("存款利率", _collect_deposit_rate),
                     ("贷款利率", _collect_loan_rate),
                     ("准备金率", _collect_reserve_ratio)]:
        try:
            c = fn(conn)
            n += c
            print(f"  {name}: +{c} 条")
        except Exception as e:
            print(f"  {name}: 失败 {e}")
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM macro_data").fetchone()[0]
    inds = conn.execute(
        "SELECT indicator, COUNT(*) FROM macro_data GROUP BY indicator").fetchall()
    conn.close()
    print(f"\n宏观采集完成: 本次 +{n} 条, 累计 {total} 条")
    for ind, cnt in sorted(inds):
        print(f"    {ind}: {cnt} 条")
    return {"stored": n, "total": total}


if __name__ == "__main__":
    print(f"=== 宏观数据采集 {datetime.now().strftime('%H:%M:%S')} ===")
    if "--init" in sys.argv:
        init_table()
    else:
        init_table()
        collect()
