-- A3 步骤2 —— 生产写回滚（<EXCLUDED_DATA_ROOT>/database/market_data.db，2026-10-06）
--
-- ⭐ 本件是【权威副本】：`logs/` 整个目录是 gitignored ⇒ 移植脚本自己落在
--    `logs/tmp/rollback_finance_pit_*.sql` 的那几份【不进库、不是唯一副本也没关系】。
--
-- 用法（⛔ 只在真的要撤这次落地时才跑）：
--   "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c \
--     "import sqlite3;s=sqlite3.connect('<EXCLUDED_DATA_ROOT>/database/market_data.db');\
--      s.executescript(open('docs/audit-20261006/rollback-finance-pit-20261006.sql',encoding='utf-8').read());\
--      s.commit();s.close()"
--
-- ⚠ 本件只删【本次新建的三个对象】；⛔ 不写、不删、不改任何既有表/列/行/索引。
-- ⚠ 事后可用只读清单核对：对象总数应回到 223、非-pit 指纹回到 c686214186e1a002。

DROP VIEW  IF EXISTS v_finance_pit_asof_latest;
DROP TABLE IF EXISTS finance_pit;
DROP TABLE IF EXISTS finance_pit_coverage;
