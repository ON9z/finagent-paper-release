"""分批补采 08-17 日线 — 跳过 ETF(1/5开头, 采不到), 只采股票段, 每批 500 只(断点续采)。

用法: python backfill_batch.py [批次大小]
"""
import sys
import sqlite3
import time

sys.path.insert(0, '.')
from datetime import date

DB = r'<EXCLUDED_DATA_ROOT>\database\market_data.db'


def main():
    batch_size = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    from src.data.pipeline import DailyPipeline

    c = sqlite3.connect(DB)
    # 剩余未采的股票(08-14 有, 08-17 没有; 排除 ETF 1/5 开头 + 北交所)
    missing = [r[0] for r in c.execute(
        "SELECT code FROM stock_daily WHERE date='2026-08-14' AND close>0 "
        "AND code NOT LIKE '1%' AND code NOT LIKE '5%' "
        "AND code NOT LIKE '8%' AND code NOT LIKE '4%' "
        "AND code NOT LIKE '92%' "
        "AND code NOT IN (SELECT code FROM stock_daily WHERE date='2026-08-17') "
        "ORDER BY code").fetchall()]
    c.close()
    print(f"剩余待采 {len(missing)} 只股票, 本批采 {batch_size} 只", flush=True)
    batch = missing[:batch_size]

    with DailyPipeline() as pl:
        stored = 0
        for i, code in enumerate(batch):
            try:
                df = pl.sina_client.get_stock_daily(code, '20260817', '20260817')
                if df is not None and len(df) > 0:
                    r = df.iloc[0]
                    close = float(r.get('close', 0) or 0)
                    if close > 0:
                        from src.data.storage.models import StockDaily
                        pl.stock_repo.session.add(StockDaily(
                            code=code, date=date(2026, 8, 17),
                            open=float(r.get('open', 0) or 0), high=float(r.get('high', 0) or 0),
                            low=float(r.get('low', 0) or 0), close=close,
                            pre_close=float(r.get('pre_close', 0) or 0),
                            volume=float(r.get('volume', 0) or 0),
                            amount=float(r.get('amount', 0) or 0),
                            change_pct=float(r.get('change_pct', 0) or 0),
                            turnover=float(r.get('turnover', 0) or 0)))
                        stored += 1
            except Exception:
                pass
            if (i + 1) % 50 == 0:
                pl.stock_repo.session.commit()
                print(f"进度 {i + 1}/{len(batch)} (成功{stored})", flush=True)
        pl.stock_repo.session.commit()
        print(f"\n本批完成: 成功 {stored}/{len(batch)}", flush=True)


if __name__ == '__main__':
    main()
