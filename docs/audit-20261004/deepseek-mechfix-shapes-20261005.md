# DeepSeek 咨询（2026-10-05）：机制审计两条【修法形状】

> ⚠️ 提问已**抽象化**（⛔ 无凭据、⛔ 无用户数据、⛔ 无第三方真实标识符）。
> ⚠️ 喂进去的实测**本笔已自核**（EXPLAIN QUERY PLAN + 分段计时 + 索引清单 + 窗口内值域计数）。
> ⚠️ 触发点：用户 2026-10-04「分析 → 外部顾问 → 决策最优 → 执行到底」，且我要自己定实现形状。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。每条请给【动手条件 / 停手条件 / 判据】。
> 
> 背景：单人长期维护的 A 股量化项目，SQLite 单文件库（11.6M 行 / 11.5M 行两张表）。
> 
> ────────────────────────────────────────
> 【问题 A】一条只读完整性检查，每次跑 192 秒，而它挂在【每次新会话启动】+【每次 git commit】上
> 
> 表与索引（我实测的原样清单）：
>   stock_daily       11,630,148 行
>     ix_stock_daily_code_date (code, date)
>     ix_stock_daily_date      (date)
>     idx_stock_daily_code_date(code, date)      ← 与第一条重复
>   stock_daily_qfq   11,481,947 行
>     idx_qfq_date (date)
>     idx_qfq_code (code)                        ← 注意：没有 (date, code) 复合索引
> 
> 被测的那条 SQL（原样，只读 mode=ro）：
>   SELECT s.date,
>          SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
>          COUNT(*) tot
>   FROM stock_daily s
>   LEFT JOIN stock_daily_qfq q ON q.date = s.date AND q.code = s.code
>   WHERE s.date >= (SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily
>                                           ORDER BY date DESC LIMIT ?))
>     AND s.code NOT LIKE '16%'
>   GROUP BY s.date ORDER BY s.date DESC
> 
> 用途：`stock_daily_qfq` 会【静默缺行】而日期是新的 ⇒ 另一个只判 MAX(date) 的哨兵全绿看不见它。
> 判据 = 逐日覆盖率 >= 0.995（排除 16 开头的 LOF 基金整类，那类本来就不在 qfq 里）。它抓到过真缺口。
> 
> 我实测的分段计时（同一进程内）：
>   · 只跑那个日期子查询          ⇒ 0.00 s
>   · 只单扫 s（无 join）         ⇒ 0.01 s
>   · 只单扫 q（无 join）         ⇒ 0.00 s
>   · 现状（上面那条完整 SQL）    ⇒ 192.6 s（冷启动时 226.5 s；days=1 时仍 189 s）
>   · join + INDEXED BY idx_qfq_code（用已有非覆盖索引）⇒ 50.9 s（只快 4 倍，不够）
>   EXPLAIN QUERY PLAN 的关键一行：
>     SEARCH q USING AUTOMATIC COVERING INDEX (code=?) LEFT-JOIN
>   ⇒ 即 SQLite 每次执行都为 11.48M 行的 q 表【现建】一个 code 自动覆盖索引；
>     已有的 idx_qfq_code 因【对 code+date 不覆盖】被弃用。
> 
> 我实测的数据事实（最近 10 个交易日的窗口内）：
>   · q 表 (date, code) 重复组数 = 0
>   · q 表里【不在 s 表】的 (date, code) 数 = 0
>   （注意：这只在【这个窗口】成立，不是全表性质。）
> 
> 三条候选（我列的，未必对）：
>   ① 在 stock_daily_qfq(date, code) 建持久覆盖索引 —— 但这是【写生产库 DDL】，
>      我这份授权明令不含写生产库 ⇒ 只能作为「向人申请」的选项。
>   ② 拆成两条单表计数：tot 取自 stock_daily，hit 取自 stock_daily_qfq，不再 join
>      （实测两端各 0.0x s）。⚠ 我担心它改变语义：上面那条 SQL 的 hit 是
>      「s 里有多少行在 q 里找到配对」，而单表计数给的是「q 里那个日期有多少行」
>      —— 只有当「q ⊆ s 且 q 无重复」时两者才相等。若将来出现 q 有重复行这类异常，
>      新写法会不会把它显示成别的东西 / 直接看不见？
>   ③ INDEXED BY（50.9 s，不够）
> 
> 请回答：
> A1. 你会选哪条？还是一定要做 ①（DDL）？
> A2. 如果做 ②，需要配一条什么守卫，才能让它对「q 有重复 / q 有孤儿 / 口径漂移」
>     【不静默】？（我倾向：把重复数与孤儿数也算出来，非 0 就 fail-loud，⛔ 不静默取快路径。
>     这套够不够？有没有我没想到的失效面？）
> A3. 有没有第四条我没想到的、纯代码、且【不改变它抓什么】的写法？
> A4. 一句话：这个「192 s 挂在 SessionStart + 每次 commit」的量级，值不值得为它申请一次 DDL？
> 
> ────────────────────────────────────────
> 【问题 B】一个 Stop 钩子（拦「下缺陷断言」的闸）对【否定式】失明
> 
> 它的判定是纯子串：把消息里出现的一批词（如「缺陷」）当「它在下缺陷断言」。
> 实测（走真钩子路径喂靶，未污染生产日志）：
>   · 「本轮一切正常，没有需要报告的。本轮未发现缺陷。」 ⇒ 被拦（假阳性）
>   · 「检查完毕：没有缺陷。」                          ⇒ 被拦（假阳性）
>   · 「没有任何失效/坏了的模块。」                     ⇒ 被拦（假阳性）
>   · 「本轮发现一个缺陷：daemon 静默丢单。」            ⇒ 被拦（正确）
>   · 「本轮无事，一切正常。」                          ⇒ 放行（正确）
> 拦截理由文本写的是「报告里出现了『缺陷』这类断言」—— 而报告说的是反面。
> 
> 历史实测：该闸 777 次判定里拦了 146 次（拦截率 18.8%）。
> 
> 本项目自己记过一条外部给的判断（我认同）：
>   「误拦有痛感、漏放无痛感 ⇒ 所以只打形状补丁会【系统性只治误拦】；
>     必须抽样审计『已放行』样本，否则闸会在静默中退化」
> ⇒ 我担心的是：为了治假阳性去加「否定式排除」，会不会把一批【真该拦的】
>    （比如「不是没有缺陷」这种双重否定、或「没有缺陷，但我发现 X 坏了」）放过去。
> 
> 请回答：
> B1. 该不该修？还是保持现状（假阳性只是多一次返工，而漏放会让闸名存实亡）？
> B2. 如果修，形状是什么？「否定式排除」需要怎么设计才【不会】把双重否定 / 转折句放走？
> B3. 有没有比「加排除表」更根本的形状（比如改成要求【给出证据形状】而不是禁止词）？

### 结论（`content`）

【A1】
- **结论**：选 **④（见 A3，预筛 q 到同一日期窗口）**；不做 ①；② 只作降级且必须带 A2 守卫；③ 不选。  
- **动手条件**：允许改 SQL，SQLite 支持 `MATERIALIZED` CTE，或可用 temp 表替代。  
- **停手条件**：新 SQL 对同一 `N` 与原 SQL 逐行 `(date,hit,tot)` 不一致，或冷启动仍 >10s。  
- **判据**：`EXPLAIN QUERY PLAN` 不再对 `stock_daily_qfq` 全表建 automatic covering index；P95 <2s；N=1/5/10 原慢 SQL vs 新 SQL 输出完全相等。

【A2】
- **结论**：你的“重复数 + 孤儿数”不够；还缺 `s` 重复、`16%` 口径、NULL、窗口/过滤一致性、快慢路径漂移。非 0 必须 fail-loud。  
- **守卫形状**：同一 read txn、同一 `L`、同一 `code NOT LIKE '16%'` 下跑：
```sql
WITH L AS (...),
q AS (SELECT date, code FROM stock_daily_qfq WHERE date >= (SELECT lo FROM L)),
s AS (SELECT date, code FROM stock_daily
      WHERE date >= (SELECT lo FROM L) AND code NOT LIKE '16%')
SELECT
 (SELECT COUNT(*) FROM (SELECT date,code FROM q GROUP BY date,code HAVING COUNT(*)>1)) AS q_dup,
 (SELECT COUNT(*) FROM q WHERE code NOT LIKE '16%'
    AND NOT EXISTS (SELECT 1 FROM s WHERE s.date=q.date AND s.code=q.code)) AS q_orphan,
 (SELECT COUNT(*) FROM (SELECT date,code FROM s GROUP BY date,code HAVING COUNT(*)>1)) AS s_dup,
 (SELECT COUNT(*) FROM q WHERE code LIKE '16%') AS q_16,
 (SELECT COUNT(*) FROM q WHERE code IS NULL) AS q_null_code;
```
任一列 >0：停快路径，输出原因，不静默取数。  
- **额外失效面**：`hit` 取自 q 时必须同样加 `q.code NOT LIKE '16%'`；否则 16 开头 q 行会虚增。  
- **动手条件**：快路径和守卫能同事务跑；慢路径原 SQL 能作为离线 diff 基线。  
- **停手条件**：任一守卫非 0，或每周/版本变更后慢快 diff 不等。  
- **判据**：无守卫触发时，`hit_fast == hit_original` 且 `tot_fast == tot_original`。

【A3】
- **结论**：第四条纯代码写法：**先把 `stock_daily_qfq` 按同一个日期下界预筛成小窗口，再 LEFT JOIN**。不改变原 SQL 语义。  
```sql
WITH L AS (
  SELECT MIN(date) AS lo
  FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?)
),
qwin AS MATERIALIZED (
  SELECT date, code
  FROM stock_daily_qfq INDEXED BY idx_qfq_date
  WHERE date >= (SELECT lo FROM L)
)
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) AS hit,
       COUNT(*) AS tot
FROM stock_daily s
LEFT JOIN qwin q ON q.date = s.date AND q.code = s.code
WHERE s.date >= (SELECT lo FROM L)
  AND s.code NOT LIKE '16%'
GROUP BY s.date
ORDER BY s.date DESC;
```
- **动手条件**：SQLite ≥3.35 支持 `AS MATERIALIZED`；否则用 temp 表装 `qwin` 再建 temp 索引。  
- **停手条件**：`qwin` 物化后仍大（N 很大）导致 >2s；或无法阻止 planner 展开 CTE。  
- **判据**：时间主要花在 `idx_qfq_date` 取最近窗口；auto index 只建在 `qwin` 小结果上，不再建在 11.48M 全 q 表。

【A4】
- **一句话**：若 A3 能把每次跑压到 <2s，就不值得为它申请 DDL；若只能停在 50s/190s 且它真挂 SessionStart + 每次 commit，就值得申请一次 ①。  
- **动手条件**：A3 实测不达标，且该检查必须每次 commit 跑。  
- **停手条件**：A3 达标，或 DDL 授权/迁移窗口不可得。  
- **判据**：年化等待时间 vs 一次 DDL 风险/审批成本；以“每次提交预算”为硬线。

【B1】
- **结论**：该修；但不能只加“否定词排除”。要么改成 B3 的证据槽，要么保持只告警/加抽样审计。  
- **动手条件**：有历史 777 条回放集 + 构造双重否定/转折靶；能审计“已放行”样本。  
- **停手条件**：不能审计放行样本，就不要扩大自动放行；最多降级为提醒。  
- **判据**：假阳性显著下降，真阳性不漏；放行样本有审计记录，漏放率可观测。

【B2】
- **结论**：修，但判定单位改成**分句级极性**，不是整消息子串。  
- **形状**：  
  1. 先切分句：`。；\n`，以及 `但|但是|不过|然而|可是|却|只是|仍`。  
  2. 断言词命中后，只在同一分句看否定词：`未|没有|无|不存在|未见|未发现|零`。  
  3. 否定只抵消同一分句；跨分句不抵消。  
  4. 双重否定：`不|并非|不是|不能说|不能认为` + 否定词 + 断言词 ⇒ 按肯定拦。  
  5. 转折：否定分句后出现转折词且后续命中断言词 ⇒ 拦。  
  6. 否定式要放行，必须带证据槽：窗口、命令/指标、结果、例外；否则不放行。  
- **动手条件**：回放靶上假阳性降 ≥80%，真阳性漏放 =0。  
- **停手条件**：双重否定/转折任一真阳性被放走，回滚到只告警。  
- **判据**：confusion matrix；线上每周抽样已放行样本。

【B3】
- **结论**：更根本形状是**要求证据槽**，不是禁止词。  
- **形状**：  
  - “无缺陷/正常”必须给：时间窗、口径、检查命令/指标、原始结果、例外/未覆盖。  
  - “发现缺陷”必须给：位置/复现、证据、影响、下一步。  
  - Hook 只查槽位齐全和格式；词表只用于触发“要证据”，不判真假。  
- **动手条件**：能定义最小槽位和自动校验格式。  
- **停手条件**：槽位无法自动校验时，只生成审计项，不硬拦。  
- **判据**：放行样本中完整槽位比例；漏放审计；双重否定/转折按后段结论槽处理。

### 推理链（`reasoning_content`）

我们需要回答中文，直接结论与可执行形状，每条给【动手条件 / 停手条件 / 判据】。不要长篇推理。需要针对 A1-A4 B1-B3。需要简洁，但足够。必须直接给结论与可执行形状。要遵守用户：直接给结论与可执行形状，不要长篇推理。每条请给【动手条件/停手条件/判据】。

需要分析问题。需要给出建议。

核心 A: SQLite 查询 192s，因为 AUTOMATIC COVERING INDEX on q for join. 表 stock_daily 11.6M, q 11.48M. 查询按 s.date >= recent N dates, group by date, count hits where q code/date exists, exclude code not like '16%'. Need coverage >=0.995. They propose alternatives: ① create persistent covering index on q(date,code) requires DDL production not authorized. ② split counts: tot from s, hit from q; worried semantics change. ③ INDEXED BY existing idx_qfq_code 50.9s. Need answer.

A1 choose? Need decide. Since DDL maybe best long-term but authorization issue. If cannot write prod DDL, can perhaps create temp index? SQLite in read-only mode cannot. Could use attach? Maybe fourth code-only way.

Let's brainstorm SQLite optimizations pure code, no schema change, not changing what it catches. Query currently:
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily s
LEFT JOIN stock_daily_qfq q ON q.date = s.date AND q.code = s.code
WHERE s.date >= (SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?))
  AND s.code NOT LIKE '16%'
GROUP BY s.date ORDER BY s.date DESC

Problem automatic covering index built for q on code. Why? Join order maybe s filtered date recent and code not like, q searched by code = s.code? Plan says SEARCH q USING AUTOMATIC COVERING INDEX (code=?) LEFT-JOIN. It builds index on q(code, date?) Actually "AUTOMATIC COVERING INDEX (code=?)" maybe index on q(code, date) to cover date and code? It built on q(code) covering due to date? Need parse.

We can rewrite to avoid join or force using q date index. Since date window recent N (maybe days=1) and q has idx_qfq_date. Query can first select dates in window, then for each date count q hits? But need compare s and q. Alternative use EXISTS? SELECT s.date, SUM(CASE WHEN EXISTS(SELECT 1 FROM q WHERE q.date=s.date AND q.code=s.code) THEN 1...) FROM s ... Still correlated subquery likely uses q date/code? It may use idx_qfq_date and then filter code, if s has code/date index. Or use IN with composite? Need pure SQL.

Could split into tot and hit but with guards. For hit we need count only s rows that match q, excluding 16. If q ⊆ s and no duplicates, hit = distinct q codes not like 16 in window. But to preserve exact semantics and catch q duplicates/orphans, maybe compute:
tot = count s rows (not like 16) per date.
hit = count distinct q.code? Wait original hit counts s rows that match q. If q has duplicate (date,code), original LEFT JOIN will produce multiple rows for that s, and COUNT(*) tot and SUM hit both inflated? Let's see: LEFT JOIN s to q; if q duplicates for a matching (date,code), one s row matches multiple q rows, so group row multiplies. SUM(CASE q.code IS NOT NULL) counts number of q matches, not number of s rows. COUNT(*) counts joined rows. So original query's hit and tot both inflated equally for duplicates. Coverage ratio maybe still hit/tot? If duplicate q for one s, both +1 extra? Actually for each s row with d duplicate q rows: contributes d to tot and d to hit. For s row with no q: contributes 1 tot, 0 hit. Ratio = (# s matched weighted by q multiplicity) / (total s + extra duplicates). If q duplicate on a code, ratio may not drop, can hide missing rows? Example 100 s, 99 matched once, 1 missing. Original hit=99 tot=100 ratio=.99. If one matched code has duplicate q, hit=100? tot=101? ratio=.9901 still below .995? Hmm if missing one, duplicate one: hit=100, tot=101 ratio=.9901, still below. If many duplicates can mask missing? Suppose 100 s, 99 missing? Duplicates on matched? Need q duplicate increases tot too, maybe could compensate? Missing rows contribute 1 to tot no hit; duplicates matched contribute extra 1 to both. Ratio = (matched_count + D)/(total_s + D) where D duplicates. As D grows, ratio ->1 even if missing. Thus original SQL's coverage can be masked by q duplicates! Wait original intent likely coverage of s rows with q. If q duplicates, original is semantically weird. They want detect q missing rows. So duplicate q is an anomaly; original may not fail loudly, could even mask. Their split writing with q count and guard for duplicates perhaps better.

But user specifically asks "不改变它抓什么". Need evaluate ② and guards.

A2: For ② need guards to not silently change. They propose duplicate and orphan counts. Need maybe more failure surfaces:
- q duplicate (date, code) -> breaks count equivalence.
- q orphan (date, code not in s) -> hit count > s matches? Actually if q has codes not in s, single-table hit counts them, inflates coverage. Need orphan guard.
- q codes of 16%? Original join matches s.code not like '16%' only, so q rows for 16 codes never counted even if q has them. Single-table q count must apply NOT LIKE '16%' too? Wait original hit counts s rows not like 16 that match q. If q has 16 code and s has 16 code, s filtered out, no contribution. If q has 16 orphan, single q count if not filtered would inflate. So hit from q must also filter q.code NOT LIKE '16%'? But original doesn't filter q directly; it only includes q rows that match s rows after s.code NOT LIKE '16%'. If q has 16 code and s has same 16 code, s row excluded, so q row not counted. If q has 16 code not in s, not counted. So single-table hit should count q rows with code NOT LIKE '16%' AND date in window AND also ensure q⊆s? If orphan guard non-zero, fail. But q may legitimately not have 16. So filter q.code NOT LIKE '16%' to match. But if q contains 16 and s contains 16, original excludes; split q with filter excludes. Good.
- Date window: original date lower bound from stock_daily dates. q rows with dates outside s? Or q dates not in s? Need orphan by date too? The query groups by s.date only. q rows for date not in s don't appear. Single q count per date should only include dates that exist in s? Or orphan guard includes q not in s. If q date not in s, single query if grouped by q.date could include extra date; if join with date list from s, ignore. Need define.
- s duplicates? If stock_daily has duplicate (date,code), original counts each s row; split tot from s same. q match counts join multiplicity; if s duplicates, original hit counts each duplicate s row if q exists. Split q distinct? If computing hit from q count, if s has duplicate rows, q count less than original hit. Need guard for s duplicates? Original semantics counts s rows, so if s duplicates, two s rows matching one q -> hit +2, tot +2? Wait LEFT JOIN one q for each s duplicate, so hit=2, tot=2, ratio unaffected. Split tot from s counts 2; hit from q counts 1 -> ratio halves -> false fail. But if q⊆s and q no dup, q count equals distinct (date,code) in q. If s duplicates, hit should count duplicate s rows. So need either guard s duplicates (date,code) = 0 or compute hit from s with EXISTS to preserve multiplicity. But user's data maybe s unique? They didn't mention. Stock_daily likely code/date unique, but guard needed.
- q has duplicate but original may not fail; split + duplicate guard fail loud. Good.
- q missing date entirely? q count per date lower.
- q has extra code not in s for same date? Orphan guard.
- q has extra date not in s? Orphan/date guard.
- q has code '16%'? If q has 16 rows, original excludes if s 16 excluded; split filter q NOT LIKE '16%'. But if s has non-16 code that matches q? q.code same, so q code not 16. So filter okay.
- LIKE '16%' with index? Need escape? not issue.
- NULLs? code not null likely. If q.code null? Join on code null no match. Single q count null? Need guard q.code IS NULL. Similarly date null.
- Collation? code,date.

Maybe a better pure code method: Use s as driver with correlated EXISTS on q using idx_qfq_date? Let's explore A3. Need fourth option code-only not change what it catches. Could use `LEFT JOIN` but force order manually: First materialize recent s rows into temp table with index? SQLite read-only can create temp tables? `CREATE TEMP TABLE` in read-only connection? I think SQLite read-only mode allows temp tables? The main DB is read-only but temp database is writable. You can create temp table, indexes. That is pure code, no production DDL. But session startup/commit hook may allow temp? Yes, `PRAGMA query_only`? mode=ro opens main read-only; TEMP is allowed? SQLite docs: read-only connection can still create temp tables? Need verify. I think `SQLITE_OPEN_READONLY` disallows writes to database, but temp store can be written? There is `SQLITE_OPEN_READONLY` "database opened in read-only mode" maybe all writes fail including temp? Actually SQLite has separate temp database; read-only main does not prevent temp writes? Let's recall: `sqlite3_open_v2` with SQLITE_OPEN_READONLY: "The database is opened in read-only mode. If the database does not already exist, an error is returned." It affects main. Temp database is separate and may be readonly? There is `SQLITE_OPEN_READWRITE` etc. I think temp tables allowed unless `SQLITE_OPEN_READONLY`? Hmm. Need be careful. If not, can use CTE? SQLite materializes CTE but no index. Could use `WITH recent_s AS MATERIALIZED (...)`? But index not.

Alternative pure SQL: Use q's idx_qfq_date as driver. For recent date window, scan q by date, and join to s using s indexes (code,date). Query:
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily s
LEFT JOIN stock_daily_qfq q INDEXED BY idx_qfq_date ON q.date = s.date AND q.code = s.code
WHERE s.date >= ... AND s.code NOT LIKE '16%'
GROUP BY s.date
But will SQLite choose q as outer? If we put q first:
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily_qfq q
RIGHT JOIN stock_daily s ON q.date=s.date AND q.code=s.code
WHERE ... 
SQLite RIGHT JOIN maybe not available older. Use `FROM stock_daily s LEFT JOIN q ON ...` cannot force join order unless CROSS JOIN? Could use `q` as left with `LEFT JOIN s` but need include all s rows, i.e., q RIGHT JOIN s. SQLite 3.39 supports RIGHT/FULL. If version supports, `FROM stock_daily_qfq q RIGHT JOIN stock_daily s ON ...` might use q.date index? But q is right? Plan uncertain. Alternatively use `FROM stock_daily s LEFT JOIN stock_daily_qfq q ON ...` with `INDEXED BY idx_qfq_date`? Does INDEXED BY idx_qfq_date force use but for q as inner? If q is inner, search q using idx_qfq_date requires date=? and code=?; idx_qfq_date only date, so it can use date=s.date then filter code. But if many codes per date, for each s row (one per code) it scans all q rows for that date (maybe 5k) -> O(days*5000^2)? Not good. But maybe it chooses q as outer? No.

Could rewrite as:
SELECT s.date, COUNT(q.code) hit, COUNT(s.code) tot? Need preserve s rows.
Use `LEFT JOIN` with subquery on q prefiltered by date window and code not like 16 and maybe unique. But q date index can scan q for recent dates, then left join to s? Need include s rows with no q. If q⊆s, can count tot from s and hit from q. That's split.

Fourth pure code: use `EXISTS` correlated:
SELECT s.date,
       SUM(CASE WHEN EXISTS (SELECT 1 FROM stock_daily_qfq q
                             WHERE q.date = s.date AND q.code = s.code) THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily s
WHERE s.date >= ... AND s.code NOT LIKE '16%'
GROUP BY s.date ORDER BY s.date DESC;
Plan? For each s row (recent dates, codes not 16) it does EXISTS lookup. q has no (date,code) index, only idx_qfq_date and idx_qfq_code. It may choose idx_qfq_code? For equality on q.code and q.date, idx_qfq_code gives all dates for code, filter date; or idx_qfq_date gives all codes for date, filter code. Which is faster? For recent N days, s rows per date ~5000, N*5000 lookups. idx_qfq_code per code maybe 2500 history rows, filter date. idx_qfq_date per date ~5000 rows, filter code. None efficient. Could be 50s? Not enough. But maybe with `IN`? 
Use `SELECT s.date, COUNT(*) tot, COUNT(q.code) hit FROM (SELECT code,date FROM s WHERE ...) s LEFT JOIN (SELECT DISTINCT code,date FROM q WHERE date >= ...) q USING(code,date) GROUP BY s.date`. The q subquery with DISTINCT may use idx_qfq_date to scan recent q only, then build temp b-tree? This is pure code. Since date window is small (last N days), scanning q for recent dates via idx_qfq_date is cheap (N*5000). Then join to s using s index (code,date) or s date? Query:
WITH qwin AS MATERIALIZED (
  SELECT DISTINCT date, code FROM stock_daily_qfq
  WHERE date >= (lower bound)
)
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily s
LEFT JOIN qwin q ON q.date=s.date AND q.code=s.code
WHERE s.date >= lower AND s.code NOT LIKE '16%'
GROUP BY s.date;
The qwin only has recent q rows (maybe 5k*N). SQLite can build automatic index on qwin(date,code) of small size, or materialize and scan. This avoids building auto index on full q 11.48M. Because q filtered by date before join. Will SQLite do that? It may flatten CTE and push? Use `MATERIALIZED` to force. In SQLite, CTE MATERIALIZED prevents flattening; qwin is small. Then join with s. This is pure code, no schema change, preserves semantics? Let's check: qwin contains all q rows for date >= lower. Original join matches q rows for s rows with s.date >= lower. Since lower is min of recent s dates? Original date lower from s. Any q with date < lower cannot match s.date >= lower. So prefiltering q by date >= lower is safe. Need compute lower bound first or inline. Then left join same. But q duplicates in qwin? If q has duplicate, original would duplicate join; qwin with DISTINCT would remove duplicates and change semantics. To preserve exactly, do not DISTINCT. qwin as raw q rows date>=lower. Then left join qwin; if q duplicates, same as original. qwin size = q rows in recent window, maybe 5k*N, not 11.48M. Automatic covering index on qwin (small) okay. This might be the fourth. It doesn't require DDL and preserves what it catches (including duplicates? It may still not fail on duplicates, but same as original). Query plan: qwin materialized using idx_qfq_date? If `WITH qwin AS MATERIALIZED (SELECT date,code FROM stock_daily_qfq WHERE date >= lower)`, then join s to qwin. SQLite may build automatic covering index on qwin(date,code) (small). Need ensure lower bound known. The original lower bound subquery is fast. Could write:
WITH win AS MATERIALIZED (
  SELECT date, code
  FROM stock_daily_qfq
  WHERE date >= (SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?))
)
SELECT ...
FROM stock_daily s
LEFT JOIN win q ON q.date=s.date AND q.code=s.code
WHERE s.date >= (same) AND s.code NOT LIKE '16%'
...
But if CTE uses same subquery, lower computed. The qwin scan uses idx_qfq_date if date >= lower. If `date >= subquery`, SQLite might not use index unless subquery constant? It can. Alternatively compute lower in app: one fast query `SELECT MIN(date) FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?)`; then parameterize qwin and main. That is pure code. Use two statements in same read transaction? To avoid race with writes? The hook likely read-only and commit maybe. Need consistency: If DB being written concurrently? SQLite read transaction. But if app computes lower then query, slight race. Could do single SQL with CTE.

This is likely A3 fourth option. Need test expected time. qwin recent window size: q has 11.48M rows over maybe 2500 dates * 4600 codes. For N=1, qwin ~4600. Scanning via idx_qfq_date cheap. Join to s: s has 11.6M; filter s.date >= lower and code not like 16. It may scan s using ix_stock_daily_date for recent dates (N*5000), then lookup qwin. qwin small automatic index. Total maybe 0.0x s? Should be fast. That seems best. Could also pre-aggregate qwin by date,code but duplicates semantics? If we want preserve original exactly, don't aggregate. If we want guard duplicates, can aggregate with count. But A3 asks pure code not changing what it catches. The CTE prefilter q by date is exactly equivalent (assuming lower bound). It avoids full q auto index. This might be answer A1/A3: choose ④ CTE prefilter q to recent date window, no DDL; optionally add guards for anomalies separately. If performance still not enough, then request DDL ①. Need include conditions.

Let's validate equivalence: Original:
s rows where s.date >= L and s.code not like '16%'.
LEFT JOIN q ON q.date=s.date AND q.code=s.code.
Since s.date >= L, only q rows with q.date >= L can match. Prefilter q to q.date >= L. Equivalent. If q has null date? q.date >= L false, original q.date=s.date (not null) false, same. If q has duplicate, both include duplicates. Good. If q has orphan, qwin includes but no s match, not counted. Same. So exact semantics preserved. Great. This is fourth.

Need maybe use `INDEXED BY idx_qfq_date` in qwin to force date index. The subquery `SELECT date, code FROM stock_daily_qfq WHERE date >= L` can use idx_qfq_date. It may choose full scan? For recent N days, idx_qfq_date should be good. Force `INDEXED BY idx_qfq_date`. Need note if date lower is dynamic subquery, maybe use `INDEXED BY idx_qfq_date`. Plan: `MATERIALIZED` CTE qwin. Then join. Should be fast.

Could also use `LEFT JOIN (SELECT date, code FROM stock_daily_qfq WHERE date >= L) q` as subquery, not CTE. SQLite may flatten subquery? Use `MATERIALIZED` or `AS q`? In SQLite, subquery in FROM may be materialized if contains DISTINCT/GROUP; otherwise may flatten. To force materialization, use `WITH qwin AS MATERIALIZED`. SQLite versions >=3.35. If older, use `CREATE TEMP TABLE` or `SELECT ... GROUP BY date,code`? But grouping changes duplicates. Could use `LIMIT -1`? Not. Or `CROSS JOIN`? Better CTE MATERIALIZED.

If SQLite doesn't support MATERIALIZED, use temp table:
CREATE TEMP TABLE qwin AS SELECT date, code FROM stock_daily_qfq WHERE date >= ? AND date IS NOT NULL;
CREATE INDEX temp.idx_qwin_date_code ON qwin(date, code);
Then query. But temp writes maybe allowed? But pure code. However if read-only connection disallows temp? Need not rely. CTE is safer.

Need answer A1: 选④（CTE MATERIALIZED 预筛 q 到同日期窗口）优先，A2 守卫一起加也行；不一定要 ①。若 ④ 实测仍 > 5-10s 且该闸必须每次 SessionStart/commit，才申请 ①。因为 DDL 是长期最优，但授权成本高；代码可解则不动生产库。

Need give conditions.

A1:
- 结论：先做 ④，不做 ①；② 作为降级/备选，必须带 A2 守卫。
- 动手条件：如果允许改 SQL/调用代码，且 SQLite 支持 MATERIALIZED CTE（或可用临时表）。
- 停手条件：实测冷启动 < 2s（或你的 commit 预算 <5s）且结果与原 SQL 对同一 N 的 (date,hit,tot) 完全一致（含异常样本）；若 >10s 或无法保证一致性，转申请 ①。
- 判据：先跑 EXPLAIN QUERY PLAN：qwin 用 idx_qfq_date 预筛，join 不再出现 q 的 AUTOMATIC COVERING INDEX 扫描全表；计时 P95 < 2s；原/新 SQL 在 N=1/5/10 输出逐行相等。

A2: If ②, guards. Need specify shapes. They ask "需要配一条什么守卫，才能让它对 q 有重复 / q 有孤儿 / 口径漂移 不静默？我倾向：把重复数与孤儿数也算出来，非0 fail-loud。这套够不够？有没有没想到的失效面？"

Answer: 只算重复+孤儿不够；还要算 s 重复/空值/日期边界/16过滤口径/窗口一致性。 Provide guard query shape. Maybe use single guard SQL:
For window L:
- q_dup: SELECT COUNT(*) FROM (SELECT date,code FROM stock_daily_qfq WHERE date>=L GROUP BY date,code HAVING COUNT(*)>1)
- q_orphan: SELECT COUNT(*) FROM (SELECT date,code FROM stock_daily_qfq WHERE date>=L EXCEPT SELECT date,code FROM stock_daily WHERE date>=L)
But need exclude 16? Orphan definition depends on original join: original only matches s rows not like 16. q rows with code like 16 and s rows code like 16 are not counted; they are "ignored by filter" not orphan. If guard q_orphan includes 16 q rows not in s? If q has 16 code not in s but original ignores, should not fail? Maybe if q contains 16, original never counts because s.code not like 16. But q should not have 16? If q has 16 and s has 16, original ignores them. If we compute q_orphan all q, 16 q rows in s are in s but filtered out; not orphan. If q has 16 orphan not in s, original ignores, but should we fail? It could indicate q extra garbage. Since original doesn't care, but if ② counts q with NOT LIKE 16, it ignores too. To preserve口径, guard should align: q_orphan among q.code NOT LIKE '16%' and q.date>=L not in s (all s or s not like? Original matches q to s regardless of s.code? Actually join condition q.code=s.code, but WHERE s.code NOT LIKE '16%' filters s before/after? In SQL, left join then where on s; so s rows 16 removed after join, but q matching 16 s rows removed. So q rows with code not like 16 match s rows code not like 16. So orphan for non-16 q: not in s (any code? If q.code non-16, any matching s code is non-16, so same as not in s with same code/date). So guard q_orphan for q.code NOT LIKE '16%' and date>=L not in s(date,code). If q has 16, original ignores; but maybe you want guard q_16_count to detect口径漂移. Add.
- q_dup should include all q? If duplicate 16 q, original ignores (because s 16 excluded), but if q duplicate non-16, original may mask. To be safe, fail on any q duplicate in window? Could be fine.
- s_dup: original counts s rows; ② hit from q distinct? If ② counts q rows? Need define ②. If hit from q count rows, q duplicates guard, q orphans guard. But s duplicates would make original hit > q count. To avoid, either compute hit from s with EXISTS or guard s_dup. If s_dup=0 in window, equivalence holds. Add s_dup guard.
- nulls: date/code null. Original join null no match; group by s.date includes null? s.date >= L false? Null not >=. q null date/code no match. If ② counts q rows, null code/date could inflate if not filtered. Add `date IS NOT NULL AND code IS NOT NULL` to all guards/counts or fail on null. Better fail if q null date/code in window? If date null not in window. code null with date>=L could be counted by q count if not filtered; original won't match. So guard q_null_code = count q where date>=L and code IS NULL. Also s_null_code? s.code NOT LIKE filters null? In SQL `NULL NOT LIKE '16%'` is NULL, so WHERE removes null. So original excludes s null. ② tot from s should apply same `code NOT LIKE '16%'`; null excluded. Good.
- date boundary: L computed from s; q dates outside? If hit from q grouped by q.date, need restrict to dates that exist in s and >=L. If q has date not in s, orphan date guard. If q date in s but s no code? q_orphan covers. If ② uses q dates, missing s date? tot from s includes it, hit 0 -> fail. Good.
- filter口径: both tot and hit apply same `code NOT LIKE '16%'` and same L. Guard compare `COUNT(*)` from s with 16 filter vs original tot? Maybe.
- "口径漂移" guard: For the actual window, compute original exact query (maybe slow) on small sample? But if original slow, no. Could run equivalence only for N=1 daily? Or maintain a checksum? But A2 asks guard. Could include "新快路径与慢路径在 N=1（或抽样日期）输出逐行相等；不等 fail". But that reintroduces 192s if run every time. Maybe only on schema change or weekly. For every run, use structural guards.

Need maybe provide one guard SQL. Could be:
WITH L AS (...),
qd AS (
  SELECT date, code, COUNT(*) c
  FROM stock_daily_qfq
  WHERE date >= (SELECT L FROM L)
  GROUP BY date, code
  HAVING c > 1
),
qo AS (
  SELECT q.date, q.code
  FROM stock_daily_qfq q
  WHERE q.date >= (SELECT L FROM L)
    AND q.code NOT LIKE '16%'
    AND NOT EXISTS (SELECT 1 FROM stock_daily s WHERE s.date=q.date AND s.code=q.code)
),
sd AS (
  SELECT date, code, COUNT(*) c
  FROM stock_daily
  WHERE date >= (SELECT L FROM L) AND code NOT LIKE '16%'
  GROUP BY date, code
  HAVING c > 1
)
SELECT
 (SELECT COUNT(*) FROM qd) q_dup,
 (SELECT COUNT(*) FROM qo) q_orphan,
 (SELECT COUNT(*) FROM sd) s_dup,
 (SELECT COUNT(*) FROM stock_daily_qfq WHERE date >= L AND code IS NULL) q_null_code;
Then if any >0 fail. Also q 16 count? If q has 16 rows, original ignores; but if ② filters q NOT LIKE 16, no effect. If q has 16 and you don't filter, hit inflates? Actually if q 16 code, s 16 excluded, original hit 0 for those. Single q count without filter would include them, inflating. So hit from q must filter `q.code NOT LIKE '16%'`. Guard q_16 if q should not have 16? Could be expected? They said 16 LOF not in qfq. So guard q_16_count=0 in window. Add:
q16 = count q where date>=L and code LIKE '16%' -> fail? Since qfq shouldn't have 16. But original doesn't care. If q16 >0 and hit filters it out, no semantic change. If q16 >0 and s has 16, original excludes; if q16 matches non-16 impossible. So safe. But if q16 >0 indicates口径漂移; fail loud optional. Include as guard for口径.
- q_orphan should maybe exclude 16? If q16 orphan, original ignores, so not affecting hit if hit filters q16. But if q16 present, might indicate q extra; fail via q16 guard. Then q_orphan for non-16 only.
- q_dup for 16? If q16 guard >0 fail anyway.
- s_dup: original with s duplicates and q unique: hit counts duplicates, tot counts duplicates. ② hit from q count would undercount. Guard s_dup=0. If s_dup >0, fail. Or compute hit via EXISTS to preserve multiplicity. Actually if ② uses `hit` from q count, s_dup guard needed. If ② computes hit by `SELECT count(*) from s WHERE EXISTS(q)` then s_dup safe and q_dup/orphan? Let's think: ② can be split as tot from s, hit from s with EXISTS:
SELECT s.date, COUNT(*) tot,
       SUM(CASE WHEN EXISTS (SELECT 1 FROM q WHERE q.date=s.date AND q.code=s.code) THEN 1 ELSE 0 END) hit
FROM stock_daily s
WHERE s.date >= L AND s.code NOT LIKE '16%'
GROUP BY s.date;
This preserves s multiplicity and q duplicates don't affect hit (EXISTS one). But original hit with q duplicates would overcount. So not same if q duplicates. But q duplicates are anomaly; guard q_dup fail. q orphans don't affect hit. This split is better than q count because s duplicates preserved and q orphans don't inflate. But performance? It uses correlated EXISTS per s row. If q has no composite index, may be slow. But if we prefilter q to recent window and create temp? Hmm.

② as user says: tot from stock_daily, hit from stock_daily_qfq (no join). That hit from q count. Guards.

Maybe better ② with `hit` from q count but guarded q⊆s, no dup, s unique. Equivalent. But if s duplicates, guard.

Could also compute hit from q with `COUNT(DISTINCT code,date)`? But original counts s rows, not distinct. If q no dup and s unique, same.

Need answer B. Stop hook substring. Need decide B1.

B1: 该修，但不能只加否定词排除。理由：假阳性 18.8% 高，痛感；但漏放风险更大? They say 误拦有痛感、漏放无痛感 ⇒ only shape patches treat false positives; must sample audit allowed. So fix with two-track: (1) 降低假阳性用结构化判定，不从词表； (2) 强制抽样审计放行样本。 保持现状不可取，因为 18.8% 会让人学会绕过或忽略，闸名存实亡。 But if cannot implement structurally, don't just add "没有"排除，会漏双重否定/转折。 动手条件：已有真实反馈样本和可回放靶场；停手条件：若不能同时上放行抽样审计，则只降低告警等级不拦截。判据：回放集上假阳性下降，真阳性不漏（尤其双重否定/转折），放行样本审计有记录。

B2: If fix with negation exclusion, design not simple substring. Need shape:
- 判定单位不是消息，而是句子/分句（按句号、分号、换行、但/然而/不过/可是/却/不过/其实/但/但问题等切）。
- 对每个分句做小语法：找断言核心：缺陷/失效/坏/丢单/异常/错误/不满足/回归 + 极性（否定/肯定） + 转折。
- 否定作用域：否定词（没有、未、无、不存在、未发现、未见、未出现、零）必须与断言词在同一分句，且不被双重否定/转折抵消。若分句中有「不是没有」「并非未」「不能说不」等双重否定或「未发现缺陷，但/不过/然而/可是/却 + 断言」先按真阳性/人工。
- 最简可执行：先切分句；若任一分句同时含 (断言词) 且不满足「否定词紧邻且该分句无转折词」则拦截；若整句是否定但后接转折词，拦截；若出现双重否定模式，拦截。 
But user asks "会不会把双重否定/转折句放走？怎么设计才不会". So design:
  - 转折词：[但|但是|不过|然而|可是|却|只是|但问题|但仍|仍|依然|仍存在|发现] 在否定分句后出现，且后续分句有断言词 => 拦。
  - 双重否定：否定词序列长度>=2 或模式「不/并非/不是 + 没有/未/无」紧邻断言词 => 视为肯定，拦。
  - 范围：只在同一分句内抵消否定；跨分句不抵消。这样 "没有缺陷，但 X 坏了" 后半分句 "X 坏了" 被拦。
  - 证据形状要求：若是否定式放行，必须能回答「哪些日/模块/指标覆盖了」？ Hmm.

B3: More fundamental shape: 不再禁止词，改为要求给出证据形状/可核验 claim。 Stop hook should check report contains required evidence slots when it makes any health/defect claim:
- 若声称「无缺陷/正常」：必须给出时间窗、样本/全量口径、检查命令或指标、结果、例外；否则不放行? But Stop hook cannot verify truth, only shape. 
- 若声称「发现缺陷」：必须给出 复现/位置/证据/影响/下一步 或 issue id.
- 判定改为：缺少证据槽 => 拦；有证据槽 => 放行并抽样审计。
- 断言词表退化为触发证据要求的信号，不做真假判定。
This avoids negation problem because both否定和肯定都需证据：否定式 "没有缺陷" 需覆盖证据；肯定式 "发现缺陷" 需缺陷证据。 双重否定/转折自然落到证据槽：如果报告先说没有缺陷后说 X 坏了，则 X 坏了的 evidence slot 缺失/存在触发。
动手条件：能定义最小证据槽（窗口、命令、结果、例外）。停手条件：若证据槽无法自动校验，至少生成审计项，不拦截。判据：回放集中双重否定/转折有正确走向；放行样本每周/每日抽样人工审计，记录漏放率。

Need include every answer with 动手条件/停手条件/判据. The user says "每条请给【动手条件 / 停手条件 / 判据】." So for each A1-A4, B1-B3, give three bullets. Need not长篇推理. But need enough. Desired oververbosity 5. We can structure:

A1.
- 结论...
- 动手条件...
- 停手条件...
- 判据...

A2.
- 结论...
- 守卫形状...
- 动手条件...
- 停手条件...
- 判据...

A3.
- 结论：第四条 = CTE MATERIALIZED 预筛 q 到同一日期窗口。
- SQL shape.
- 动手条件...
- 停手条件...
- 判据...

A4.
- 一句话结论...
- 动手/停手/判据 maybe.

B1.
B2.
B3.

Need ensure not too long. But user requested direct conclusions. Could use code block for SQL.

Need maybe include exact SQL for A3. Let's formulate.

A3 SQL:
WITH L AS (
  SELECT MIN(date) AS lo
  FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?)
),
qwin AS MATERIALIZED (
  SELECT date, code
  FROM stock_daily_qfq INDEXED BY idx_qfq_date
  WHERE date >= (SELECT lo FROM L)
)
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) hit,
       COUNT(*) tot
FROM stock_daily s
LEFT JOIN qwin q ON q.date = s.date AND q.code = s.code
WHERE s.date >= (SELECT lo FROM L)
  AND s.code NOT LIKE '16%'
GROUP BY s.date
ORDER BY s.date DESC;

Need check CTE L used in qwin and main. In SQLite, can reference CTE L? Yes. But CTE L is non-materialized? It has MIN from subquery. Fine. `qwin AS MATERIALIZED` supported 3.35+. If not, use temp table. The join may still build automatic index on qwin, but qwin small. Plan should show `MATERIALIZE qwin`, `SEARCH q USING AUTOMATIC COVERING INDEX (date=? AND code=?)` on qwin, not stock_daily_qfq. That's okay.

Could also avoid `INDEXED BY` in CTE if date index chosen. But to force, use `INDEXED BY idx_qfq_date`. However if `date >= (SELECT lo FROM L)` with CTE, optimizer may not use index? It should. If not, compute L separately and bind. Maybe provide two-statement shape:
1. `SELECT MIN(date) FROM (...)` -> lo.
2. 
WITH qwin AS MATERIALIZED (
  SELECT date, code FROM stock_daily_qfq INDEXED BY idx_qfq_date WHERE date >= :lo
)
SELECT ...
This is pure code but two statements. Need consistency? Use same read transaction. But CTE single statement better. SQLite may materialize L. Use `CROSS JOIN L`? 
```
WITH L(lo) AS (SELECT MIN(date) FROM (...)),
qwin AS MATERIALIZED (
  SELECT date, code FROM stock_daily_qfq INDEXED BY idx_qfq_date, L
  WHERE date >= L.lo
)
...
WHERE s.date >= (SELECT lo FROM L)
```
Maybe syntax. Simpler.

Need note if `MATERIALIZED` unavailable, use `CREATE TEMP TABLE qwin AS ...; CREATE INDEX temp...;` but user asked pure code. But DDL on temp not production. Could mention as fallback.

A2 guard SQL shape. We can present as "一条 guard 查询返回四列；任一非0 fail". Need include s_dup and q16. Let's write:
```
WITH L AS (...),
q AS (SELECT date, code FROM stock_daily_qfq WHERE date >= (SELECT lo FROM L)),
s AS (SELECT date, code FROM stock_daily WHERE date >= (SELECT lo FROM L) AND code NOT LIKE '16%')
SELECT
 (SELECT COUNT(*) FROM (SELECT date,code FROM q GROUP BY date,code HAVING COUNT(*)>1)) AS q_dup,
 (SELECT COUNT(*) FROM q WHERE code NOT LIKE '16%'
    AND NOT EXISTS (SELECT 1 FROM s WHERE s.date=q.date AND s.code=q.code)) AS q_orphan_non16,
 (SELECT COUNT(*) FROM (SELECT date,code FROM s GROUP BY date,code HAVING COUNT(*)>1)) AS s_dup,
 (SELECT COUNT(*) FROM q WHERE code LIKE '16%') AS q_16,
 (SELECT COUNT(*) FROM q WHERE code IS NULL OR date IS NULL) AS q_null;
```
But `q` CTE includes q rows date>=L. `code IS NULL` in q: date>=L true possible. `date IS NULL` won't be in q because date>=L false? Actually `NULL >= L` false, so q CTE excludes null date. To check null date in window? If null date not in window, original ignores. Could check full q null? Not needed. But if q count from q CTE excludes null date, original also excludes. For q_null_code, include.
Need guard for q orphans: The `s` CTE filters code NOT LIKE '16%'. If q.code non-16, matching s code non-16. Good. But if q.code is NULL, `q_orphan_non16` condition `code NOT LIKE '16%'` is NULL, so not counted. q_null catches.
Need s_dup: s CTE filters 16. Original s duplicates with 16 excluded. Good.
Need q_16: q CTE all date>=L. If q16 >0, original ignores because s16 excluded. But if q16 duplicates/orphans, no effect on hit if hit filters 16. However q16 indicates q has LOF rows; user said qfq doesn't have. Fail loud for口径.
Need "口径漂移" maybe compare counts:
- `tot_fast` vs original? Maybe not every run.
- `hit_fast` from q count after guards should equal original. To detect drift, on schema/version change run slow vs fast once and compare. Or maintain a "witness" sample: run original for one date and compare.
Could mention "结构守卫 + 每周/每次版本变更抽样跑原 SQL 对 N=1 逐行 diff". But if every commit, maybe too slow. Could run slow only when guard triggers or weekly.

Need answer A4: 值不值得申请 DDL? If ④ makes <2s, not worth. If any每次 SessionStart+commit needs <1s and ④ still 50s, then yes申请一次. DDL 是一次性，收益每天多次。 判据：收益/成本; 若 ④ <5s，不申请；若 >10s 且无法缓存，申请。 But user asks "一句话". We can say: 若④能把冷启动压到 <2s，就不值得；若只能到 50s 且每次 commit 都跑，值得申请一次。 But maybe "值得" because 192s * many times. Need direct. They want one sentence. We'll answer.

Need B details.

B1: 
- 结论：修，但不是"加否定词排除"，而是改成证据形状+审计；若只能做词表补丁，先只降级告警，不拦截。因为 18.8% 假阳性会训练人忽略，漏放无感更危险。
- 动手条件：有回放靶场（历史 777 条 + 构造的双重否定/转折）；能加放行样本抽样审计。
- 停手条件：若不能审计放行样本，则不要扩大自动放行，保持现状/降级为提醒。
- 判据：回放集真阳性不掉，假阳性显著降；放行审计有记录；双重否定/转折样例不误放。

B2: If fix with negation exclusion:
- 形状：分句级极性判定，不做整消息子串。
  - 切分：句号/分号/换行/但/然而/不过/可是/却/只是/但仍/仍.
  - 断言词命中后，看同分句内否定词（未、没有、无、不存在、未见、未发现、零）是否紧邻/支配断言词。
  - 否定只抵消同一分句；跨分句不抵消。
  - 双重否定：`不/并非/不是/不能说 + 没有/未/无` 紧邻断言词 -> 按肯定拦。
  - 转折：否定分句后 20 字内有转折词且后续分句有断言词 -> 拦。
  - 否定式放行必须同时无后续转折、无双重否定、且给出覆盖证据槽（时间窗/命令/结果/例外）；否则不放行。
- 动手条件：先跑回放，假阳性降 >=80% 且真阳性漏放=0，才上线。
- 停手条件：若真阳性漏放 >0，尤其双重否定/转折，回滚到只告警。
- 判据：靶集 confusion matrix；线上每周抽样放行样本，漏放率可观测。

B3: More fundamental shape:
- 结论：改成"证据槽"判定。任何健康/缺陷结论必须带：窗口、口径、命令/指标、原始结果、例外/未覆盖。缺槽 -> 拦或要求补；有槽 -> 放行但审计。
- 这样否定式也需证明"我查过哪些"; 肯定式需证明"哪里坏了"。
- 双重否定/转折自然按结论槽处理：后半句若说 X 坏了，缺 X 的证据槽则拦。
- 动手条件：能定义最小槽和自动校验格式。
- 停手条件：若槽无法自动校验，先只生成审计项，不硬拦。
- 判据：放行样本中带完整槽比例；漏放审计；回放靶。

Need maybe mention B3 example:
- 正常：`本轮无缺陷。窗口: last 10d; 命令: coverage.py; 结果: 0.998; 例外: 16% 排除`
- 缺陷：`发现缺陷 daemon 静默丢单。证据: log X; 影响: ...; 下一步: ...`
The hook doesn't decide truth, just shape.

Need ensure each "每条请给动手条件/停手条件/判据" We'll include for each A1-A4 B1-B3. Might be repetitive but okay.

Need maybe answer A1 with "选④，不做①；②仅降级且带守卫；③只临时兜底." Good.

Need maybe mention "写生产库 DDL 授权不包含" so ① cannot. But if ④ works, no need.

Let's consider if A3 CTE prefilter q by date >= L changes semantics if q has duplicate rows? No. If q has rows with date >= L but s.date >= L? Only matches s. Same. If q has rows with date < L but s.date >= L? Cannot match. Good. If q.date null? No. If q has code null? join null false. Same. So exact.

Will CTE MATERIALIZED qwin include all q rows date>=L. If L is min of last N distinct dates. Suppose N=1, L = max date. qwin only max date. Original join only s.date >= L i.e. max date. So q rows date max only. Equivalent. Good.

Potential issue: The original WHERE clause uses subquery for L. The qwin CTE references same L. If L computed as MIN(date) from last N dates. If stock_daily has duplicate dates? distinct. Fine.
Potential issue: `INDEXED BY idx_qfq_date` with `date >= (SELECT lo FROM L)` might not use index because subquery? It should. If not, use app parameter.

Could also write:
```
WITH L AS (...),
qwin AS MATERIALIZED (
  SELECT date, code
  FROM stock_daily_qfq
  WHERE date >= (SELECT lo FROM L)
)
...
```
Plan should show `SCAN qwin`? Actually qwin materialization: `SCAN stock_daily_qfq USING INDEX idx_qfq_date` if forced. Then join: `SEARCH q USING AUTOMATIC COVERING INDEX (date=? AND code=?)` on qwin. That's okay. The automatic index is on qwin small. If qwin not small for N large, performance grows with N. But N likely days=1. If N=last 10, qwin 50k, still tiny. 192s issue full 11M. So fine.

Need maybe mention "如果 SQLite <3.35 不支持 MATERIALIZED，用两步 + 临时表或子查询 + `LIMIT -1` 阻止展开?" SQLite has `AS MATERIALIZED` only 3.35. For older, you can use `WITH qwin AS (SELECT date, code FROM stock_daily_qfq WHERE date >= L GROUP BY date, code)` but that removes duplicates. Or `SELECT date, code, COUNT(*) OVER ()`? Not. Or use `CREATE TEMP TABLE`. We can mention fallback in one line.

Need maybe answer A2 "够不够？有没有没想到的失效面？" We'll explicitly say "不够，还少 s_dup、q_16、NULL、窗口/过滤器一致性、以及慢路径抽样". Good.

Need maybe mention "q 有重复 / q 有孤儿" guard: q_dup and q_orphan. But if q_orphan = 0 and q_dup = 0 and s_dup=0, and both use same L and 16 filter, then hit_q = original hit. Proof? Let's verify with q duplicates none, q⊆s, s unique. For each date, original hit = number of s non16 rows with q match. Since q⊆s and no dup, q non16 rows per date are exactly matched s rows. So hit_q = count q non16 rows. Yes. tot_s = original tot if s unique and same filter. Good. So guards sufficient for equivalence. Need also q rows for 16? If q has 16, q⊆s? If q16 matches s16, original excludes s16; hit_q filtering q16 excludes. But q⊆s guard maybe q_orphan non16 only. If q16 not in s, original ignores; hit_q filtering excludes. So q16 doesn't affect equivalence as long as hit_q filters q.code NOT LIKE '16%'. But if q16 present and hit_q doesn't filter, bad. So mention "hit 取自 q 时必须复制 `code NOT LIKE '16%'`". Good.
Need also date filter: hit_q must group by date and only for dates in s? If q⊆s non16, any q date/code has s, so date in s. If q date not in s but q_orphan catches. If q date in s but no code? q_orphan catches code. So okay. But if q has date >= L but date not in s, q_orphan catches because not in s. Good.
Need s_dup: s_dup guard. If s has duplicate, original hit counts both if q exists. q count undercounts. So guard.
Need s.code null: original excludes. tot_s with same filter excludes. Good. If s.date null, not >= L. Good.
Need q.code null: q_orphan non16 condition excludes null due NULL, q_null catches. If hit_q filters code NOT LIKE 16, null excluded. Original ignores. But if q_null present, fail loud.
Need q.date null: q date >= L false, not in window. Original ignores. Could ignore.
Need "口径漂移" includes SQLite version/plan changes? Add "每次 SQL/索引/版本变更跑一次原慢 SQL 对 N=1/10 逐行 diff; 不等 fail". That's strong.

Need B "直接给结论与可执行形状". Could be concise.

Let's draft final.

Need maybe use headings. Each item with bullets:
【A1】
- 结论：选④优先；①暂不申请；②只作降级且必须带 A2 守卫；③不选。
- 动手条件...
- 停手条件...
- 判据...

A2:
- 结论：你的重复+孤儿不够。
- 守卫形状：... SQL maybe.
- 补失效面...
- 动手/停手/判据.

A3:
- 第四条：预筛 q 到同一日期窗口，再 join。
- SQL.
- 动手/停手/判据.

A4:
- 一句话...
- 动手/停手/判据.

B1:
- 结论...
- 动手...
- 停手...
- 判据...

B2:
- 结论：修，但分句极性，不解整句子串。
- 形状...
- 动手...
- 停手...
- 判据...

B3:
- 结论：证据槽...
- 形状...
- 动手...
- 停手...
- 判据...

Need maybe avoid too much reasoning. We can keep SQL code.

Let's ensure no "长篇推理". It's okay.

Potential issue: User asked "每条请给【动手条件 / 停手条件 / 判据】." For A2/A3/B2/B3, we need include all three. For A4 one sentence plus bullets. Good.

Let's refine A3 SQL with correct syntax:
```
WITH L AS (
  SELECT MIN(date) AS lo
  FROM (SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT ?)
),
qwin AS MATERIALIZED (
  SELECT date, code
  FROM stock_daily_qfq INDEXED BY idx_qfq_date
  WHERE date >= (SELECT lo FROM L)
)
SELECT s.date,
       SUM(CASE WHEN q.code IS NOT NULL THEN 1 ELSE 0 END) AS hit,
       COUNT(*) AS tot
FROM stock_daily s
LEFT JOIN qwin q
  ON q.date = s.date AND q.code = s.code
WHERE s.date >= (SELECT lo FROM L)
  AND s.code NOT LIKE '16%'
GROUP BY s.date
ORDER BY s.date DESC;
```
Is `INDEXED BY idx_qfq_date` allowed with CTE? Yes in SELECT. But syntax `FROM stock_daily_qfq INDEXED BY idx_qfq_date` correct. If using `INDEXED BY` and date filter, good. If optimizer still builds auto index on qwin, small. Plan should show qwin materialized from idx_qfq_date.

If SQLite doesn't support MATERIALIZED, use:
```
CREATE TEMP TABLE qwin AS
SELECT date, code FROM stock_daily_qfq INDEXED BY idx_qfq_date WHERE date >= :lo;
CREATE INDEX temp.ix_qwin_date_code ON qwin(date, code);
...
```
But temp DDL. Mention.

A2 guard SQL syntax: Need maybe not overly complex. We can present concept not full SQL. But user likes executable shape. Provide pseudocode/SQL. Let's write:
```
WITH L AS (...),
q AS (SELECT date, code FROM stock_daily_qfq WHERE date >= (SELECT lo FROM L)),
s AS (SELECT date, code FROM stock_daily WHERE date >= (SELECT lo FROM L) AND code NOT LIKE '16%')
SELECT
 (SELECT COUNT(*) FROM (SELECT date,code FROM q GROUP BY date,code HAVING COUNT(*)>1)) AS q_dup,
 (SELECT COUNT(*) FROM q WHERE code NOT LIKE '16%'
    AND NOT EXISTS (SELECT 1 FROM s WHERE s.date=q.date AND s.code=q.code)) AS q_orphan,
 (SELECT COUNT(*) FROM (SELECT date,code FROM s GROUP BY date,code HAVING COUNT(*)>1)) AS s_dup,
 (SELECT COUNT(*) FROM q WHERE code LIKE '16%') AS q_16,
 (SELECT COUNT(*) FROM q WHERE code IS NULL) AS q_null_code;
```
Any nonzero fail loud. Also require fast hit query uses same `L` and `q.code NOT LIKE '16%'`.

Need maybe q_orphan with q code null: not counted. q_null catches. Good.
Need q_dup includes q16 duplicates. If q16 >0 fail anyway. Good.
Need s_dup includes s16? s CTE filters 16. Original excludes 16. Good.

Potential issue: q_orphan: if q has code non16 and date>=L but s has same code/date but s.code LIKE '16%'? Impossible because code same. If s has no row, orphan. Good.
Need "q 有孤儿" maybe q rows not in s. If q has code 16 orphan, q_16 catches. If q has code null, q_null catches. Good.
Need "口径漂移": add `slow-vs-fast diff` guard. Mention separately.

A1 stop condition: If ④ exact and <2s, no DDL. If not, apply ①. Need maybe mention ① would be `CREATE INDEX ix_qfq_date_code ON stock_daily_qfq(date, code);` and then maybe drop duplicate `idx_stock_daily_code_date`? But not needed.

B2 shape more detail. Let's draft:

B2:
- 不要做整消息 `in`；做分句级：
  1) 切分：`。；\n` 和转折词 `但|但是|不过|然而|可是|却|只是|但仍|仍`。
  2) 断言触发词命中后，只看同一分句。
  3) 同分句否定词 `未|没有|无|不存在|未见|未发现|零` 在断言词左侧且中间无转折/冒号？ 可抵消。
  4) 双重否定：`不|并非|不是|不能说|不能认为` 后再出现否定词 + 断言词 => 按肯定拦。
  5) 转折：任何分句是否定式，但后续分句/同分句转折后有断言词 => 拦。
  6) 否定式要放行，必须附带证据槽（窗口、命令、结果、例外），否则不放行。
- 动手条件：先离线回放 777 + 构造靶；假阳性降 >=80%，真阳性漏放=0。
- 停手条件：真阳性漏放>0，回滚到只告警。
- 判据：confusion matrix；线上抽样放行。

B3:
- 根本形状：门禁从"词"转到"证据槽"。
- 正常/无缺陷 claim must include: 时间窗、口径、检查命令/指标、原始结果、例外/未覆盖。
- 缺陷 claim must include: 位置/复现/证据/影响/下一步.
- Hook 只查槽位齐全和格式；词表只用于要求槽位。
- 人工/自动抽样审计放行样本。
- 动手/停手/判据.

Need maybe mention "B1 该不该修？" I think answer yes. But maybe "保持现状" if cannot audit? Hmm. Let's be direct: 修，但不能只加排除表。 If no resource for B3, at minimum keep hook but降级为警告，别硬拦否定式。 Because false positives 18.8% high. But漏放 risk. The external judgment says must sample audit released. So yes fix with audit.

Need maybe include "漏放无痛感" in B1: Need sample audit "已放行" because no pain. So B1 action: add audit of allowed samples. Good.

Potential issue: "直接给结论与可执行形状，不要长篇推理" We should avoid explanation. Use bullets.

Let's prepare final.

Need ensure not use markdown tables? Could, but bullets fine. We can use bold.

Let's write in Chinese. Keep concise.

Final structure:
```
【A1】
结论：...
【动手条件】...
【停手条件】...
【判据】...
```
For A2, include guard SQL. That may be long but okay.

Let's produce.

Need maybe mention "A2 的守卫查询和快路径必须同一 read txn / 同一 L". Add.

A2 失效面:
- s 重复
- q 16
- NULL code
- 日期/窗口/过滤不一致
- 快慢路径漂移（版本/索引变化）
- q 有重复 but original doesn't fail; guard will fail. Good.

A4: "若④ <2s：不值得；若只能③ 50s 且每次 SessionStart+commit：值得申请 ①。" But user wants one sentence. We'll phrase.

Let's final.
