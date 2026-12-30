@echo off
REM FinAgent Web Dashboard + Trading Daemon Auto-Start
cd /d C:/Users/<USER>\finagent
set PYTHON=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe

echo ================================================
echo   FinAgent Web Server Auto-Start %date% %time:~0,5%
echo ================================================

REM Start web server (launches TradingDaemon in background) - -B disables .pyc cache
"%PYTHON%" -B -m src.web_server
