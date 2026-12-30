@echo off
cd /d C:/Users/<USER>\finagent
C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe backfill_money_standalone.py >> backfill_log.txt 2>&1
