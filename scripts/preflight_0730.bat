@echo off
REM FinAgent 07:30 preflight - READ ONLY, no kill no restart.
REM NOTE: keep this file pure ASCII. cmd.exe reads .bat in the GBK code page;
REM       UTF-8 Chinese comments here corrupt batch parsing (learned 09-18).
cd /d "C:/Users/<USER>\finagent"
if not exist logs mkdir logs
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\preflight_0730.py" >> "logs\preflight_0730.log" 2>&1
