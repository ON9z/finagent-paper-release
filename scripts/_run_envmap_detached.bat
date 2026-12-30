@echo off
cd /d C:/Users/<USER>\finagent
C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 -m src.agent.factor_env_map run > scripts\_envmap_run.log 2>&1
