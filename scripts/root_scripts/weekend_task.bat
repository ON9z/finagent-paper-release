@echo off
REM Weekend offline pipeline: full model retrain + factor IC + weekly memory review.
REM Local compute + LLM only. No baostock, no live market data. Safe on weekends.
REM Structured log -> weekend_pipeline.log (written by the .py); stderr -> crash log.
cd /d C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" weekend_pipeline.py 2>> "weekend_pipeline_crash.log"
