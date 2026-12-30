@echo off
cd /d C:/Users/<USER>\finagent
set PYTHON=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe

echo ================================================
echo   FinAgent Auto-Run  %date% %time:~0,5%
echo ================================================

REM Check if today is a trading day
echo Checking trading day...
"%PYTHON%" -c "from src.data.sources.sina_client import SinaClient; from datetime import date; sc=SinaClient(cache_enabled=True); cal=sc.get_trade_calendar(); today=str(date.today()); is_trade=today in set(cal.iloc[:,0].astype(str)) if cal is not None else date.today().weekday()<5; exit(0 if is_trade else 1)" 2>nul

if %errorlevel% neq 0 (
    echo Today is NOT a trading day. Skipping.
    echo.
    exit /b 0
)

echo Today IS a trading day. Running pipeline...
echo.

REM Run the daily pipeline
"%PYTHON%" -m src.main schedule run-daily

echo.
echo Pipeline complete.
echo.
