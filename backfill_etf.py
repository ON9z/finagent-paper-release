"""补采 ETF 日线 — 沪深两市 ETF(1/5 开头)用 akshare fund_etf_hist_sina(新浪, 不封IP)。

sina 股票 K线接口(CN_MarketData.getKLineData)不支持 ETF, 需用 fund_etf_hist_sina。
用法: python backfill_etf.py [目标日期, 默认 2026-08-17]
"""
import sys
import sqlite3
from datetime import datetime

sys.path.insert(0, '.')
from src.data.pipeline import DailyPipeline

DB = r'<EXCLUDED_DATA_ROOT>\database\market_data.db'


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else '2026-08-17'

    c = sqlite3.connect(DB)
    etf_codes = [r[0] for r in c.execute(
        "SELECT code FROM stock_daily WHERE date='2026-08-14' AND close>0 "
        "AND (code LIKE '1%' OR code LIKE '5%') "
        "AND code NOT IN (SELECT code FROM stock_daily WHERE date=?) "
        "ORDER BY code", (target,)).fetchall()]
    c.close()
    print(f"待补采 ETF {len(etf_codes)} 只", flush=True)

    import akshare as ak
    stored = 0
    for i, code in enumerate(etf_codes):
        try:
            prefix = "sh" if code[0] == "5" else "sz"
            df = ak.fund_etf_hist_sina(symbol=f"{prefix}{code}")
            if df is None or len(df) == 0:
                continue
            df['date_str'] = df['date'].astype(str).str[:10]
            row = df[df['date_str'] == target]
            if len(row) == 0:
                continue
            r = row.iloc[-1]
            close = float(r['close'] or 0)
            if close <= 0:
                continue
            # 算 change_pct 和 pre_close(前一交易日 close)
            prev = df[df['date_str'] < target]
            pre_close = float(prev.iloc[-1]['close']) if len(prev) > 0 else 0.0
            chg = round((close - pre_close) / pre_close * 100, 2) if pre_close > 0 else 0.0
            c2 = sqlite3.connect(DB)
            c2.execute(
                "INSERT OR REPLACE INTO stock_daily(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (code, target, float(r['open'] or 0), float(r['high'] or 0),
                 float(r['low'] or 0), close, pre_close, float(r['volume'] or 0),
                 float(r['amount'] or 0), chg, 0.0))
            c2.commit()
            c2.close()
            stored += 1
        except Exception:
            pass
        if (i + 1) % 50 == 0:
            print(f"进度 {i + 1}/{len(etf_codes)} (成功{stored})", flush=True)

    print(f"\nETF 补采完成: 成功 {stored}/{len(etf_codes)}", flush=True)


if __name__ == '__main__':
    main()
