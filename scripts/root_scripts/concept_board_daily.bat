@echo off
REM ⚠⚠ 2026-12-06 实测：同花顺详情页按当日涨跌幅降序分页（field/199112），
REM 前 5 页 = 当天涨幅前 50 名；p6+ 被 chameleon 拦。⇒ 这里抓的是【涨幅样本】，
REM ⛔ 不是概念成分 membership。真正的 membership 见 em_board_daily.bat（东财 slist）。
REM 本文件保留为【样本】手动入口，默认 20 概念/天；不要再用它做逐日全量。
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 collect_concept_boards_ths.py --snapshot --limit 20 --max-pages 5 >> "concept_board_ths.log" 2>&1
