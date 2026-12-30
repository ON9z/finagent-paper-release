@echo off
rem FM cross-sectional regression -- detached launcher (heavy; detach avoids run_in_background kill).
rem NOTE: keep this file pure ASCII (cmd parses .bat as OEM codepage).
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.run_fm_regression > generated_factors\fm_run.log 2>&1
