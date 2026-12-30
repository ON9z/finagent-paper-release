@echo off
setlocal
cd /d C:/Users/<USER>\finagent
set "PY=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
set "LOG=C:/Users/<USER>\finagent\backfill_10yr.log"

echo [START] 10yr backfill chain >> "%LOG%" 2>&1

echo [STEP 1/5] ps/pcf valuation >> "%LOG%" 2>&1
"%PY%" backfill_valuation_universe.py --resume >> "%LOG%" 2>&1

echo [STEP 2/5] block_trades >> "%LOG%" 2>&1
"%PY%" backfill_block_trade_2016.py --resume --no-wait >> "%LOG%" 2>&1

echo [STEP 3/5] stock_daily >> "%LOG%" 2>&1
"%PY%" backfill_stock_daily_2016.py --resume --no-wait >> "%LOG%" 2>&1

echo [STEP 4/5] money_flow >> "%LOG%" 2>&1
"%PY%" backfill_money_flow_sina.py --num 3000 >> "%LOG%" 2>&1

echo [STEP 5/5] fund_holdings >> "%LOG%" 2>&1
"%PY%" backfill_fund_holdings_2016.py --resume --no-wait >> "%LOG%" 2>&1

echo [DONE] 10yr backfill chain >> "%LOG%" 2>&1
