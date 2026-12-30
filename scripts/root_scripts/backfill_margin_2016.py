"""融资融券(两融)历史回补 2016 → 今 (akshare macro_china_market_margin) — 2026-09-02。

背景: margin_trading 表现仅 43 行(2026-07-02 起), 缺历史。两融余额 = 杠杆资金,
是市场情绪/regime 信号(非截面 alpha), 但用户指令「全部数据都要回补10年」。

数据源: akshare macro_china_market_margin_sh/sz —— 全历史(2010-03-31 → 今)单次调用,
单位一致(元), 免 per-date 循环, 无封禁风险。沪(SH)+深(SZ) 汇总入 margin_trading。

字段映射(沪+深求和):
  margin_balance ← 融资余额     margin_buy  ← 融资买入额
  short_balance  ← 融券余额     short_sell  ← 融券卖出量
  total_balance  ← 融资融券余额  margin_repay/short_repay ← 无源(NaN, 非公开日频)
与现有 43 行核对: 2026-08-31 margin_balance 2.635e12 ≈ SH+sz 宏 2.628e12(元), 单位一致。

用法: python backfill_margin_2016.py
"""
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2016-01-01"


def _f(v):
    try:
        v = float(v)
        return None if v != v else v   # NaN → NULL
    except (TypeError, ValueError):
        return None


def main():
    import akshare as ak

    sh = ak.macro_china_market_margin_sh()
    sz = ak.macro_china_market_margin_sz()
    print(f"SH {len(sh)} 行, SZ {len(sz)} 行", flush=True)

    # 归一化: date 字符串 + 数值, 以日期为键求和
    agg: dict[str, dict] = {}
    for df, tag in ((sh, "SH"), (sz, "SZ")):
        for _, r in df.iterrows():
            d = r["日期"]
            if isinstance(d, datetime):
                ds = d.strftime("%Y-%m-%d")
            else:
                ds = str(d)[:10]
            if ds < SINCE:
                continue
            a = agg.setdefault(ds, {
                "margin_balance": 0.0, "margin_buy": 0.0,
                "short_balance": 0.0, "short_sell": 0.0, "total_balance": 0.0,
            })
            a["margin_balance"] += _f(r.get("融资余额")) or 0.0
            a["margin_buy"] += _f(r.get("融资买入额")) or 0.0
            a["short_balance"] += _f(r.get("融券余额")) or 0.0
            a["short_sell"] += _f(r.get("融券卖出量")) or 0.0
            a["total_balance"] += _f(r.get("融资融券余额")) or 0.0

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=300000")  # 容忍 ps/pcf 写锁
    created = time.strftime("%Y-%m-%dT%H:%M:%S")
    n = 0
    for ds in sorted(agg):
        a = agg[ds]
        conn.execute(
            """INSERT OR REPLACE INTO margin_trading
               (date, margin_balance, margin_buy, short_balance, short_sell, total_balance, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (ds, a["margin_balance"], a["margin_buy"], a["short_balance"],
             a["short_sell"], a["total_balance"], created))
        n += 1
    conn.commit()
    conn.close()
    print(f"完成: {n} 行 (2016-01-01 ~ 今) 两融汇总", flush=True)


if __name__ == "__main__":
    main()
