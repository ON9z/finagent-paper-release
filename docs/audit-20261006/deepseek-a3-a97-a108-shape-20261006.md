# DeepSeek 咨询（2026-10-06）：A3 的 PIT 表形状 · A97 的判别器 · A108 的改判

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。

## 我的提问（全文）

> 我在一个 A 股量化系统里做三件事，都已**只读实测**过，现在卡在「实现形状」上，请你判形状并指出失败模式。
> 
> ## 背景约束（不可违反）
> - 有一条硬红线：**不允许写生产数据库**（DDL/DML 都不行）。允许在临时库/只读副本上跑。
> - 系统有一条既有协议：这类事「先做非生产准备（可跑脚本 + dry-run 证据 + 回滚 + 目标表/行数/影响报告 + 只读校验），然后停下等点名」。
> 
> ## 问题一：点对点（point-in-time）财务表的表形状
> 供应商提供一个 as-of 接口：给定交易日 D 和报表类型 T，返回「截至 D 已发布的最新一期」财务数据。实测：返回带 `pubDate`（公告日）与 `statDate`（报告期）两列，且 as-of 语义正确（D 越早看到的报告期越旧，无前视）。五种报表类型返回的列数差异极大（26 / 71 / 18 / 12 / 26 列）。
> 
> 我打算落成**一张长表**：
> `pit(table_name, as_of, code, statDate, pubDate, payload_json)`，主键 `(table_name, as_of, code)`，把原始行整体塞进 `payload_json`。
> 理由是：宽表会随源改列而炸，长表 as-of join 只要 `WHERE as_of <= :d GROUP BY code HAVING max(as_of)`。
> 
> **请判**：(a) 这个形状对吗？(b) 它的失败模式是什么？(c) 有人之前给过一条意见：「建 PIT 表是**必要** schema，但在稀疏源下**不是充分**真修 —— 还需要 as-of join + 无未来回退 + 覆盖阈值/缺失处理」。这个长表形状**满足**那条意见吗？如果不满足，缺的是哪一环、该怎么补？
> 
> ## 问题二：一批 100 倍错值的存量修复，选判别型还是近似型
> 一个日频表的 5 个数值列里，实测有尖峰（某列在 `abs(x)=1.0` 上的行数是邻近 8 个小格基线的 67~137 倍，显然有第二个生成过程：原始值是个整数哨兵 ±1，被漏除 100）。代码那半边已经修好（删掉了旧启发式），只剩**存量**没回改。
> 
> 实测（只读）净污染 ≈ **2,011,017 行**，分布在 **3 个列**（另一个只 1 列 ≈470K 的旧估计低估了 ~4 倍）。
> 
> 两个方案：
> - **(a) 重取源**：按 `(代码, 日期)` 从源头重拉，源说 0.01 而库里是 1.0 ⇒ 确定是污染。**判别型**。代价：要写生产库。
> - **(b) 邻格近似**：直接把所有 `abs(x)=1.0` 的行除 100。代价：已知会**误伤**邻近基线里的**真值**（实测约 5.6K~9.8K 行），且**不可逆**。
> 
> 我推荐 (a)（判别型、无损，而 (b) 有一个已知假阳性类）。
> 
> **请判**：(a) 我的推荐对吗？(b) 有没有第三条路（例如先在临时库上跑 (b)、再拿 (a) 的结果做**差异审计**，只落两边一致的那些行）？(c) 如果最终必须写生产库，最小的可回滚形状是什么（先备份受影响行？先建影子列？）？
> 
> ## 问题三：一条账本条目「前提被证伪」，我该判它已解决吗
> 账本里有条待办，原文断言两件事构成因果链：① 一张 1780 万行的大表**缺**某个索引；② 唯一会建该索引的脚本在计划任务路径下**够不到**那个库 ⇒ 索引一直没建 ⇒ 表一直全表扫。
> 
> 我今天只读实测：
> - 该索引**存在**，DDL 就是预期的 `(code, timestamp)`；
> - 查询计划实测是 `SEARCH … USING INDEX <该索引>` ⇒ 不只是存在，**被用上了**；
> - ② 那半边也已修：脚本里已有 `os.chdir(仓库根)` + `finally` 切回。
> 
> 真库实测 11.05 GB / 19,023,843 行（原文写 10.19 GB / 17,829,911 行 ⇒ 索引是在那之后建的）。
> 
> **请判**：(a) 我判它「已解决、条目陈旧」对吗？(b) 有什么**残余**是我这样测不出来的？我担心的是：索引可能是**人工**建的而不是机制建的 ⇒ 那么「机制仍然够不到库」这个病还在，只是被一次手工动作掩盖了。**怎么用只读手段区分这两者？**
> 
> 请给出：每一问的**判决**、**理由**、**可执行的下一步（含判据）**，以及**你不同意我的地方**。

### 结论（`content`）

总判决：  
- Q1：你的长表作为**原始 as-of 快照落地表**基本可用；作为**最终 PIT 查询表**不够，未满足“as-of join + 无未来回退 + 覆盖阈值/缺失处理”的充分条件。  
- Q2：推荐 (a) 判别型是对的；但在你的硬红线下，现在只能做 dry-run/临时库/补丁与回滚证据，不能落生产。第三条路可做，但本质是“用 (a) 逐行确认后再落”，不是独立近似修复。  
- Q3：只能判“索引缺失/全表扫这个症状已解决”，不能直接判“机制已修复”。你担心的“人工建索引掩盖机制病”是真实残余，且只靠当前生产库只读通常无法区分。

---

## Q1：PIT 财务表形状

### (a) 形状对吗？

**半对。**

`pit(table_name, as_of, code, statDate, pubDate, payload_json)` 作为**raw as-of snapshot 表**可以接受，因为：

- 供应商本来就是 as-of 接口，你按交易日 D 抓快照，`as_of` 是观察日。
- `payload_json` 可以吸收五种报表 26/71/18/12/26 列的 schema 漂移。
- `table_name` 区分报表类型，`code` 区分标的，`statDate/pubDate` 抽出为可查字段是对的。

但作为**最终服务 PIT 表**，不够。建议至少：

- 加 `ingest_ts`、`ingest_seq`、`source_version`、`schema_version`、`payload_hash`。
- 主键不一定够：如果同一 `(table_name, as_of, code)` 可能有多版本、重述、同日多次发布，则 `(table_name, as_of, code)` 会覆盖。需要 `revision_id` 或 `ingest_seq`。
- 索引要补：PK `(table_name, as_of, code)` 不适合按 `code` 做 as-of join。建议 `(table_name, code, as_of DESC)` 或 `(code, table_name, as_of DESC)`。
- `payload_json` 只能当 raw/landing，不应直接当唯一真相。下游应有每类报表的 schema contract + 展开视图。

### (b) 失败模式

主要失败模式：

1. **稀疏快照导致 as_of join 看起来对、实际漏公告。**  
   如果 `as_of` 不是每个交易日都抓，`WHERE as_of <= :d ORDER BY as_of DESC LIMIT 1` 拿到的是“上次抓取日”，不是“D 日真实可见状态”。中间新发布的公告、修正、重述会漏掉。

2. **后验回填陷阱。**  
   你以后调用 as-of 接口时用了较晚的 `as_of`，返回行里可能有 `pubDate <= d`，但 `as_of > d`。  
   如果你的查询只用 `as_of <= d`，会排除这行；如果忽略 `as_of` 只用 `pubDate <= d`，又可能把后来重述后的值当成历史 PIT 值。  
   所以 `as_of` 和 `pubDate` 不是一回事，必须保留版本。

3. **重述/更正覆盖。**  
   同一 `statDate` 可能先发布一版，后来重述。PK `(table_name, as_of, code)` 不一定能表达“同一观察日同一 code 多版本”。`payload_json` 里如果只存最新，会丢历史。

4. **同日 lookahead。**  
   `pubDate` 如果只有日期，没有 `pubTime`，那么 D 日盘后公告可能被 D 日决策使用。需要定义 cutoff：D 日收盘前可用的 `pubDate/pubTime`。

5. **JSON 黑盒的工程失败。**  
   无类型、无单位、无 not-null、无列级约束；源改字段名/类型时解析静默错；查询要 JSON 抽取，慢且不可索引；每日快照重复存储，膨胀快。

6. **查询写法本身容易错。**  
   `WHERE as_of <= :d GROUP BY code HAVING max(as_of)` 不直接返回 max 那一行的 payload，通常要 join 回去。更稳的是 window/lateral：

   ```sql
   SELECT *
   FROM (
     SELECT p.*,
            ROW_NUMBER() OVER (
              PARTITION BY table_name, code
              ORDER BY as_of DESC, ingest_seq DESC
            ) rn
     FROM pit p
     WHERE p.table_name = :t
       AND p.as_of <= :d
   ) x
   WHERE rn = 1;
   ```

7. **没有缺失/覆盖表达。**  
   表里没有 `is_missing`、`is_stale`、`last_seen_as_of`、`expected_universe`、`coverage_run`。稀疏源下，缺失会被静默当成“没有该股票”或“用旧值”，回测会吃毒。

### (c) 满足那条意见吗？

不满足。它满足“必要 schema”的一部分，但不满足“充分真修”。

那条意见拆开是：

- 建 PIT 表：必要 schema。
- as-of join：必须实现查询语义。
- 无未来回退：必须保证只用 `pubDate <= d` / `as_of <= d` 的信息。
- 覆盖阈值/缺失处理：必须显式判断稀疏源有没有漏、旧值能不能用。

你的长表缺的是后三环，不是表名或 JSON 字段。

补法：

1. **显式 as-of join 视图/函数。**  
   快照表：
   ```sql
   WHERE table_name = :t
     AND code = :code
     AND as_of <= :d
     AND pubDate <= as_of
   ORDER BY as_of DESC, ingest_seq DESC
   LIMIT 1
   ```
   事件表：
   ```sql
   WHERE table_name = :t
     AND code = :code
     AND pubDate <= :d
   ORDER BY pubDate DESC, statDate DESC, revision_id DESC
   LIMIT 1
   ```

2. **无未来回退。**  
   永远不要用 `statDate <= d` 当“当时可见”。缺失时返回 null/NaN 或 stale 标记，不要静默回退到未来 `pubDate`。

3. **覆盖阈值/缺失处理。**  
   增加 coverage 表，例如：
   ```sql
   coverage_run(
     table_name, as_of, expected_codes, present_codes,
     missing_codes, max_pubDate, min_statDate,
     status, error_count
   )
   ```
   查询结果带：
   - `staleness_days = d - last_seen_as_of`
   - `is_stale = staleness_days > threshold`
   - `is_missing`
   - `missing_reason`

   判据：随机抽 100 个历史 `d`，用供应商 as-of 接口重放 `as_of=d`，与你 PIT join 结果对比；要求 `pubDate<=d`、payload 一致、缺失显式标记，不能有静默旧值或未来值。

4. **如果源天然稀疏，最好改成/增加 bitemporal 事件表。**  
   例如：
   ```sql
   pit_event(
     table_name, code, statDate, pubDate, pubTime,
     ingest_ts, valid_from, valid_to,
     revision_id, schema_version, payload_json
   )
   ```
   这样不依赖每天抓快照，而是按“发布事件”做 PIT。raw snapshot 表可以保留，但服务层应压成事件/版本表。

**我不同意你的地方：**  
“宽表会随源改列而炸”不是选长表的充分理由。长表只是把 schema 风险从列转移到 JSON 解析和契约层；如果没有 schema registry、字段抽取、覆盖检查，它一样会炸，只是更晚、更隐蔽。

---

## Q2：100 倍错值存量修复

### (a) 你的推荐 (a) 对吗？

**对，判别型优先。**  
但注意：在你的硬红线下，现在不能执行写生产库那一步。正确表述是：

> 推荐 (a) 作为修复策略；当前只做只读重取源、临时库补丁、dry-run、差异审计和回滚准备，停下等点名。

理由：

- 污染定义是“源为 0.01，库里为 1.0”。这是可判别的。
- (b) 把所有 `abs(x)=1.0` 除 100，会把真值 ±1.0 误伤为 ±0.01。你已实测误伤约 5.6K~9.8K 行，金融数值不能静默改。
- (b) 如果无逐行旧值备份，不可逆。
- (a) 可以逐行/逐列确认，误伤可降到接近 0；源缺失的行进入 quarantine，不写。

### (b) 第三条路：先在临时库跑 (b)，再用 (a) 差异审计，只落两边一致的行？

**可以，但要严格定义。**

这不是“独立第三方案”，而是：

> 用 (b) 生成候选补丁，用 (a) 做逐行判别，只落源确认的行。

流程：

1. 在临时库建候选集：
   ```sql
   -- 对每个受影响列
   SELECT pk, col, col/100 AS proposed
   FROM t
   WHERE col IN (1.0, -1.0);
   ```

2. 对每个候选 `(code, date)` 拉源，比较：
   - `db_old = 1.0` 且 `source ≈ 0.01` 且 `proposed = 0.01` ⇒ confirmed pollution，可进入补丁。
   - `db_old = 1.0` 且 `source = 1.0` ⇒ true value，拒绝。
   - `source` 缺失、类型异常、与两者都不一致 ⇒ quarantine，不写。
   - 注意符号：`-1.0 -> -0.01`。

3. 产出三类：
   - accepted：约 2,011,017 行级别污染，按列统计。
   - rejected：约 5.6K~9.8K 真值。
   - quarantine：源不可用/不确定。

4. 只把 accepted 做成生产补丁。  
   如果你只抽样审计 (a)，然后全量落 (b)，那还是近似型，不安全。

**判据：**  
accepted 行里，源值与 `old/100` 的误差应满足列精度；rejected 行源值与 `old` 一致；quarantine 不为 0 时不得静默写。

### (c) 如果最终必须写生产库，最小可回滚形状

在当前红线下，先不要写。准备以下形状，等点名：

1. **补丁清单 + 旧值备份。**  
   最小回滚核心是逐行旧值：
   ```sql
   rollback_...
   (
     pk_code, pk_date, column_name,
     old_value, new_value,
     batch_id, source_evidence_hash, applied_at
   )
   ```
   如果生产库 DDL/DML 被禁止，这份清单先落临时库/外部文件。

2. **批量条件更新。**  
   不要一条 mass update。分批：
   ```sql
   UPDATE t
   SET col = :new_value
   WHERE code = :code
     AND date = :date
     AND col = :old_value;  -- 防并发覆盖
   ```
   每批记录 `batch_id`、影响行数、checksum。

3. **回滚。**  
   按 `batch_id` 从旧值表反向更新，并加条件：
   ```sql
   UPDATE t
   SET col = :old_value
   WHERE code = :code
     AND date = :date
     AND col = :new_value;
   ```
   如果当前值不等于 `new_value`，说明中间又被改过，进入人工处理，不要自动覆盖。

4. **影子列方案。**  
   如果允许 DDL，可以加 `col_new`，回填 accepted 值，双读校验，最后事务内 swap/rename。回滚更简单，但 DDL 更重，且影响 readers。最小侵入通常是“旧值备份 + 分批条件更新”。

5. **写完后的只读校验。**  
   按列统计：accepted/rejected/quarantine 数、`abs(col)=1.0` 剩余数、抽样源复核、min/max、与邻格分布对比。

**我不同意你的地方：**

- (b) 不是“有一点误伤”的近似，而是已知假阳性类。金融数值修复里，不能因为假阳性比例小就默认接受。
- (a) 虽然是判别型，但源也可能缺历史、被修正、限流。源缺失时必须 quarantine，不能回退到 (b)。
- “先跑 (b) 再审计”只有在你**逐行**用 (a) 确认后才安全；否则它只是给 (b) 增加一层仪式感。

---

## Q3：账本条目“前提被证伪”，该判已解决吗？

### (a) 判决

**部分正确。**  
更准确是：

- 作为“索引缺失 ⇒ 全表扫”的症状条目：已解决，条目陈旧。
- 作为“唯一建索引脚本够不到库 ⇒ 机制长期失效”的机制条目：未解决，除非你证明计划任务机制现在确实能到库并会建索引。

你目前的只读实测只证明了：

1. 索引存在，DDL 符合预期；
2. 当前某条查询计划用了该索引；
3. 脚本代码里有 `os.chdir(仓库根)` + `finally`。

但没有证明：

4. 计划任务实际运行时，用的是修好后的代码；
5. 调度环境的 cwd/env/user/venv/DB 路径确实正确；
6. 这个索引是机制建的，还是人工/迁移/其他脚本建的；
7. 以后缺索引时，机制会自动补。

所以不能直接判“机制已修复”。

### (b) 残余风险，以及只读手段怎么区分“人工建 vs 机制建”

残余风险：

- 人工建索引掩盖脚本仍失败。DB 元数据通常不记录“谁在何时创建了索引”。  
  如果是 SQLite，`sqlite_master` 只有 `sql`、`rootpage`、`rowid`，没有 created_by/created_at。
- 代码里有 `os.chdir` ≠ 调度环境执行成功。调度器可能 cwd 不同、env 不同、venv 不同、容器不同、权限不同。
- 脚本可能仍然连到错 DB，只是索引已存在，所以 no-op 成功。
- 查询计划只证明这一条查询用索引，不代表所有慢查询都不再全表扫。
- 如果生产库从备份恢复或新建环境，人工索引可能不在，病复发。

只读区分手段，按证据强度：

1. **查元数据和 SQL 文本。**  
   SQLite：
   ```sql
   SELECT rowid, type, name, tbl_name, sql
   FROM sqlite_master
   ORDER BY rowid;
   ```
   对比索引 SQL 文本、索引名、列顺序是否与脚本 DDL 完全一致。  
   这只能证明“像脚本建的”，不能证明“就是脚本建的”。

2. **查历史备份/WAL/快照时间线。**  
   找第一个含该索引的备份，与脚本修复部署时间、计划任务成功运行时间对比。  
   判据：索引首次出现是否紧跟在脚本成功运行之后。若是，机制建的概率高；若在修复前就出现，人工/其他机制概率高。

3. **查调度日志/应用日志/DB 审计日志。**  
   搜索脚本名、`CREATE INDEX`、目标 DB 路径、exit code。  
   如果日志显示脚本在索引出现时成功执行 DDL，机制证据强。  
   如果没有日志，不能证明机制；人工可能性保留。

4. **查代码库所有 `CREATE INDEX`。**  
   如果只有这个脚本会建该索引，人工可能性下降；如果还有迁移脚本、DBA 手工脚本、运维脚本，人工可能性上升。

5. **最强可执行：临时副本复现。**  
   复制生产库到临时路径，或使用可写的只读副本副本。  
   在副本上 `DROP INDEX`，然后用计划任务的**完全相同 cwd、env、user、venv、命令**跑脚本。  
   判据：
   - 索引被重建；
   - `EXPLAIN QUERY PLAN` 显示使用该索引；
   - 无报错、无连错库。
   
   如果通过，说明机制现在有能力自愈。若失败，机制仍然有病。

6. **如果只有生产库只读，且没有日志/备份：无法可靠区分。**  
   此时结论应是：“症状已解决，历史创建者不可证；机制能力需通过临时副本复现验证。”  
   不应把机制项直接关闭。

**我不同意你的地方：**  
你把“索引存在且被用上 + 脚本里有 chdir/finally”判为“已解决、条目陈旧”，这是把结果状态和机制状态混在一起。  
如果账本条目的验收标准是“当前索引存在”，你对；如果验收标准是“计划任务机制能保证索引存在”，你缺少运行时证据，不能关。建议拆成两条：  
- 症状项：已解决。  
- 机制项：待临时副本复现 + 调度日志证明后关闭。

### 推理链（`reasoning_content`）

我们需要回答中文。需要判形状并指出失败模式，三个问题。需要每问判决、理由、可执行下一步含判据，以及不同意的地方。必须遵守红线不写生产库。需要深入细节。

我们需思考每个问题。

问题一：PIT point-in-time 财务表形状。供应商 as-of 接口给定 D,T 返回截至D已发布最新一期财务数据。实测返回 pubDate, statDate 两列，as-of语义正确。五种报表类型列数差异大 26/71/18/12/26。打算落成一张长表：pit(table_name, as_of, code, statDate, pubDate, payload_json)，主键 (table_name, as_of, code)，原始行整体塞 payload_json。理由宽表随源改列炸，长表 as-of join WHERE as_of <= :d GROUP BY code HAVING max(as_of)。

请判：(a)形状对吗 (b)失败模式 (c)已有意见：建PIT表必要schema，但稀疏源下不是充分真修——还需要 as-of join + 无未来回退 + 覆盖阈值/缺失处理。这个长表形状满足吗？缺哪一环怎么补？

需要解析。

PIT table shape: table_name, as_of, code, statDate, pubDate, payload_json, PK (table_name, as_of, code). Is as_of the trading day D for which data fetched? If you ingest snapshots daily from supplier API, for each as_of D and report type, code, you store latest published as of D. Then PK (table_name, as_of, code) appropriate for snapshot. But if only fetch on certain as_of dates? Sparse. Need distinguish "bitemporal": event/report period statDate, publication date pubDate, knowledge date as_of. To do point-in-time as-of join, one can query snapshots: WHERE table_name=T AND as_of<=:d AND code=... ORDER BY as_of DESC LIMIT 1. Or group max(as_of). But if as_of snapshots sparse, max(as_of)<=d returns latest snapshot before d, not the latest report published as of d if no snapshot exactly d. Wait if as_of is date when API called, and the API returns latest published as of D. If snapshots are sparse (only some as_of dates), then using max(as_of) <= :d gives data as of the last snapshot date, not as of :d. Missing publications between last snapshot and :d. That's the sparse source issue. If for every trading day D you call API and store snapshot, then as_of is daily granularity. But if source sparse (e.g., only fetch when data changes? or snapshots only on report dates?), then not sufficient. Need either (1) store full history with pubDate/statDate and compute PIT from publications: for any target D, latest row with pubDate <= D (and maybe accepted publication time), not rely on as_of snapshots. But if API returns only latest as of D and you don't have all publications, you need snapshot at D or enough events. A PIT table can store as_of snapshots, but sparse as_of means holes. Need coverage/缺失 handling. Also "无未来回退": restrict pubDate <= as_of? Since API as-of correct, pubDate<=as_of. But when querying later, if using max(as_of)<=d, each snapshot's payload may contain pubDate; need ensure pubDate <= :d? Actually if as_of <= d then pubDate <= as_of <=d. But if as_of sparse, no issue future, but coverage hole. "无未来回退" maybe avoid falling back to future publication? Need use pubDate not statDate. Need not use latest statDate. Need handle restatements? Financial data can be corrected/restated; pubDate captures announcement. PIT should preserve versions: same statDate can have multiple pubDate/restatements. If long table PK (table_name, as_of, code) only one row per as_of code, payload may contain latest as-of. But if multiple report types? table_name distinguishes. If within payload there are multiple rows? For a code and report type, latest period one row? Financial statements may have multiple line items in columns. The payload JSON contains columns. Okay.

But shape issues:
- Using payload_json as opaque: loses type constraints, indexing/query performance, schema evolution in a different way; need JSON schema/version; no column-level validation; cannot easily enforce not null, types, units; payload bloat; duplicate storage every as_of (if daily snapshots, huge: 5 types * ~5000 stocks * 250 days = 6.25M rows/year? Actually 5*5000*250=6.25M, okay maybe. But if full history daily, fine. But payload JSON large: 71 columns per row, daily snapshots duplicate unchanged data. Storage/IO. Could be millions rows/year and GBs. Need maybe store only changes? But for PIT as-of join, snapshots are simple. Alternative: bitemporal event table with one row per (table_name, code, statDate, pubDate) plus knowledge/ingest time, not every as_of. Query latest pubDate <= D. That is more normalized and avoids daily duplication. But if supplier API only gives as-of snapshots and not all publication events, snapshot table is needed. Hybrid: raw snapshot table + compacted version table. The proposed shape as raw snapshots with payload_json is acceptable as landing/raw immutable, not necessarily serving. But as final query table? Need indexes: PK (table_name, as_of, code) supports query by code? Query WHERE table_name=:t AND as_of<=:d AND code IN (...) GROUP BY code HAVING max(as_of). For many codes, primary key order (table_name, as_of, code) is bad for per-code latest? Actually query for one code: table_name, as_of<=d, code=... PK first table_name then as_of then code; can scan as_of range for table_name and filter code; not efficient if many as_of. Need index (table_name, code, as_of) or (code, table_name, as_of) for as-of join. For all codes at D, WHERE as_of<=d GROUP BY code HAVING max(as_of) may scan all history. Need better. If daily snapshots, can query as_of=D if exists, but sparse. For per code, index (table_name, code, as_of DESC). Also if payload_json, any filtering by statDate/pubDate requires JSON extraction or additional columns? You already have statDate/pubDate. Need maybe payload_hash to avoid duplicates.

- PK (table_name, as_of, code) assumes one row per code per as_of per table. If supplier returns multiple rows per code for a report type (e.g., consolidated vs parent? multiple segments? restatements? report type T maybe annual/quarter?). Need clarify. If multiple financial report rows per code per report type (e.g., different statDate? But "latest period" one per code). For balance sheet, one row per code. For income cash flow maybe one row. But if multiple announcements same as_of? Latest one only. If multiple report types in same table_name? table_name distinguishes. If source returns multiple rows for same code (e.g., multiple statDate for comparative periods), PK too coarse and payload_json may pack multiple rows; then as-of join grouping by code max(as_of) would select one snapshot, but payload has multiple periods. Need row identity. If there are multiple records per code per as_of (e.g., restatement versions or report type variants), PK should include statDate/pubDate or a source_row_id. Also if supplier returns "最新一期" only one. But if payload_json contains entire row, no issue. But if multiple rows, PK collapses and overwrites.

- `as_of` semantics: If as_of is trading day D, then for target date d that is not a trading day or not fetched, max(as_of)<=d returns last trading day. That's acceptable if D is trading day; if financial data can be published on non-trading days? Announcements after market? If target time includes intraday, need timestamp not date. If using date, same-day after close vs before open lookahead? Need point-in-time at daily frequency; define cutoff. If as_of date is date of observation at market close, then pubDate date only may not capture intraday. Need pubDate time or pubDateTime. Financial data usually announced date. But for backtest, if you use data at D close, you can use announcements on D? Need convention. Failure mode: same-day lookahead if pubDate date only and as_of D includes announcements after your decision time. Need store pubTime and cutoff.

- `pubDate` and `statDate` as columns but payload_json includes original row with same fields. Duplicate. Need ensure normalized fields extracted from payload are canonical and immutable. Need schema version.

- Data quality: units, duplicates, restatements, missing. Need coverage threshold: per code/report type/as_of, if missing payload or no row, do you fallback to older statDate? The proposed query `GROUP BY code HAVING max(as_of)` returns a row only if any as_of<=d; if no snapshot for code, missing. If sparse source, for codes not fetched until later, max(as_of)<=d may be empty even though publication existed before d but absent because no snapshot at that date. Need coverage. If you have full event table with pubDate, then query latest pubDate<=d. If only snapshots, need ensure snapshot coverage is dense enough or use pubDate events. The opinion says "建 PIT 表是必要 schema，但在稀疏源下不是充分真修 —— 还需要 as-of join + 无未来回退 + 覆盖阈值/缺失处理". The long table shape satisfies schema? It can store PIT snapshots. It does not by itself implement as-of join (query pattern), no future fallback, coverage thresholds/missing treatment. Need complement:
  - As-of join: create view/query function `latest_asof(table_name, code, d)` using `row_number() over(partition by code order by as_of desc)` or lateral join; but with sparse snapshots, better if source provides pubDate events. Use `pubDate <= d` and `statDate` max? Actually as-of join should pick latest published record as of d: `WHERE pubDate <= :d ORDER BY pubDate DESC, statDate DESC, ingest_seq DESC LIMIT 1`. If using snapshots, `WHERE as_of <= :d ORDER BY as_of DESC LIMIT 1`. Need no future: enforce `pubDate <= as_of` and `as_of <= d`; if using event table, `pubDate <= d`; never use `statDate <= d` as publication proxy. Also if restatements, include revision/version and tie-break.
  - Coverage threshold: For each (table_name, as_of or d, code) expected universe. Track `expected_codes` and `present_codes`, per report type. Define threshold e.g., coverage >= X% or per-code latest statDate age <= Y days; otherwise mark missing, don't forward-fill beyond max stale. For sparse source, missing treatment: explicit null/missing row, stale flag, `last_seen_as_of`, `is_stale`, `missing_reason`. Do not silently use older data. Backtest should carry missing as NaN or clear signal.
  - No future fallback: Ensure joins do not use `statDate` only or `pubDate` null. For financial reports, some fields are cumulative; need as-of row. If no report as of d, use previous available? That's "回退" to older report but no future. The opinion "无未来回退" maybe means no fallback to future? Wait Chinese "无未来回退" maybe "no future fallback" = don't回退到未来? Actually "无未来回退" could mean "no future information leakage" in fallback. It says "还需要 as-of join + 无未来回退 + 覆盖阈值/缺失处理". Maybe "无未来回退" means when missing, don't fall back to future data; or "no future leakage". Need mention both: enforce `pubDate <= d`; when missing, if you fill, fill backward only (last known <= d), not forward from future. But "回退" in Chinese often means fallback. "无未来回退" = no fallback to future. Yes.

- Table shape maybe not ideal because `as_of` in PK and payload snapshots duplicates. If source is event-like with pubDate, better shape: `pit_financial(table_name, code, statDate, pubDate, effective_from, effective_to, payload_json, source_version)` or bitemporal. But if only as-of API, snapshot table is okay as ingestion. Need separate raw/as-of snapshot vs compacted PIT. The shape with `as_of` as primary key and `payload_json` is a snapshot fact table. It can answer PIT if as_of coverage dense and query correct. But as a "final PIT table", I might prefer one row per publication version, not per as_of, to avoid duplicates and sparse holes. However supplier API returns as-of, not event. You can compact: for each code/table, compare payload to previous as_of; store only when changes, with `valid_from=as_of`, `valid_to=next_change`. Then query `WHERE valid_from <= d AND (valid_to > d OR valid_to IS NULL)`; but if source can change without snapshot, sparse still holes. If API is queried daily, compaction works. If sparse, you need pubDate. Proposed PK (table_name, as_of, code) cannot store multiple payload versions for same code/as_of if restatements published same day? rare. Need source_version.

- Payload JSON: failure modes: schema drift, JSON path dependency, no type enforcement, no column-level lineage, queries slow, cannot use columnstore? But for data lake okay. Need include `schema_version`, `payload_sha256`, `ingest_ts`, `source`, `api_version`, `report_type`, `currency`, `unit` maybe. If source changes columns, raw JSON preserves. But downstream needs parser/contract. If JSON changes type/name, ETL breaks. Need maintain canonical flattened view per report type, with schema registry and tests. Also storage bloat: daily snapshots of unchanged rows. Could partition by `table_name`, `as_of` (or month) and index `(code, as_of)`. But PK order not optimal. Need consider partition and index.

- Query `WHERE as_of <= :d GROUP BY code HAVING max(as_of)` is not exactly as-of join. It returns latest snapshot date per code <= d. But if multiple rows per code per as_of? PK prevents. If you need join to another table by code and d, use correlated subquery or window:
```
WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY table_name, code ORDER BY as_of DESC) rn
 FROM pit
 WHERE table_name=:t AND as_of<=:d
)
SELECT * FROM ranked WHERE rn=1
```
But with sparse, max(as_of) may be old. Also if as_of missing for some codes, no row. Need "coverage threshold" to decide if old is acceptable.

- If table contains all as_of snapshots, `max(as_of)` per code returns the latest snapshot, but if as_of not unique per code? PK ensures. But query `GROUP BY code HAVING max(as_of)` doesn't select payload from row with max? In MySQL only_full_group_by? Need join back. Better window. Also if code not in snapshot at latest as_of, max may be older; okay if backfill. But if code universe changes, coverage.

- "无未来回退": Ensure `pubDate <= as_of` and `as_of <= d`. If source returns as-of correct, okay. But if you backfill with later as_of containing earlier pubDate, query with as_of<=d excludes it even though pubDate<=d but as_of>d. Wait! Important. Suppose you only started collecting snapshots on 2024-01-01. For a target d=2023-06-30, no as_of<=d, so you have no data. But if you backfill by calling API with as_of=2024-01-01, you get latest as of 2024, but pubDate may be 2023-04. The row has as_of=2024-01-01 > d, so query as_of<=d excludes it. But the publication actually was available before d. If you want PIT for historical d, you need event table keyed by pubDate, not snapshot as_of. This is critical. Sparse source: if you only have snapshots from later dates, as_of<=d is too conservative and misses data that was published before d. Conversely, if you use max(as_of)<=d, you cannot backfill historical PIT from later snapshots because as_of is observation date, not publication date. But payload includes pubDate. If the API returns current latest as of D, and you call with D=2024, you get pubDate=2023. For a historical d=2023-06, if pubDate<=d, then the row was known by d? Not necessarily: pubDate is announcement date, so yes if pubDate<=d. But if there was a restatement after d, current payload may reflect restated values; pubDate of original? The API as-of D returns latest published as of D, not as-of d. For a later D, it may include restatements after d. If you only have that row with pubDate maybe restatement date > d, so excluded. But if it doesn't include original values, you can't reconstruct as-of d. If you have a row with pubDate=original and statDate, but values restated? The row's pubDate may be original? Supplier semantics? Need verify. If as-of D returns latest published version as of D, then for D later, it returns restated version with pubDate=restatement date. For historical d before restatement, you need earlier snapshot. So sparse snapshots cannot reconstruct PIT if restatements occur. This is a failure mode. The proposed table stores as_of snapshots, so if you didn't fetch at d, you miss the pre-restatement view. But if no restatements, pubDate original. Need mention.

- Thus shape is acceptable as **raw as-of snapshot log** if you actually capture every as_of date you need. It is not sufficient as a compact PIT source for arbitrary historical D if collection is sparse. To fix, either (1) ensure dense daily snapshots for all trading days and keep immutable; or (2) ingest a publication/version event stream with `pubDate`, `ingest_ts`, `valid_from/valid_to`, `revision_id`, and query latest `pubDate <= d`; or (3) if supplier provides historical as-of API, backfill as_of for each historical date (expensive) so snapshots dense. The opinion's "稀疏源" exactly: schema necessary but not sufficient. Need as-of join, no future fallback, coverage thresholds/missing handling. The long table with `as_of` snapshots can support as-of join if dense, but does not implement coverage thresholds. It doesn't store expected universe or missing flags. It doesn't enforce no future fallback. It doesn't have a canonical as-of join view/function. It doesn't handle sparse holes. Need add:
  - `ingest_run`/`coverage` table: `(table_name, as_of, expected_count, present_count, source_status, max_pubDate, min_statDate, null_count, error_count)`. Threshold per table: e.g., present/expected >= 99.5%, all codes? If below, mark as_of partial/unusable. For each code, store `last_seen_as_of`, `staleness_days`, `missing_reason`. Query returns `is_stale` if `last_seen_as_of < d - max_staleness` or no row. Do not silently use stale.
  - As-of join function/view:
```
SELECT p.*, (d - p.as_of) AS staleness
FROM (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY table_name, code ORDER BY as_of DESC) rn
 FROM pit
 WHERE table_name=:t AND as_of<=:d AND pubDate<=:d
) p
WHERE rn=1
AND p.as_of >= :d - :max_staleness
```
But if using snapshots, pubDate<=as_of automatically. For event table, `pubDate <= d`.
  - No future fallback: If no row within max staleness, return null/missing, not future. Also never use `statDate <= d` as availability. Tie-break by `pubDate DESC, statDate DESC, ingest_seq DESC`.
  - Coverage threshold: join to expected universe as of d; if coverage below threshold, mark all missing? Or per code? Need decide. For financial data, sparse by nature (only quarterly reports). "覆盖阈值" might mean per as_of snapshot coverage of codes (how many codes have data) not per code. If source is sparse, e.g., only companies with reports that day. But for a PIT table, you expect every code has some latest report. If missing, fallback to older. Need threshold of update coverage: if updated count today is low, maybe source failed. But financial reports are sparse by event. For daily snapshots, coverage of codes should be ~100% after initial backfill. If not, data missing.

Problem二：100x wrong values存量修复，选判别型还是近似型. Daily table 5 numeric columns, spikes at abs(x)=1.0 rows 67~137x neighboring 8 bins baseline, second generating process: original integer sentinel ±1 missed divided by 100. Code half fixed; only存量. Read-only measured net pollution ≈2,011,017 rows, distributed in 3 columns (another only 1 column ≈470K old estimate underestimated ~4x). Two options:
(a) 重取源：按(code,date) from source re-pull, source says 0.01 but DB 1.0 => confirmed contamination. Discriminative. Cost: write production DB.
(b) 邻格近似：divide all abs(x)=1.0 rows by 100. Cost: known误伤 true values in neighboring baseline (≈5.6K~9.8K rows), irreversible.

Recommend (a). Please judge: (a) my recommendation right? (b) third path e.g., first run (b) on temp DB, then use (a) results as differential audit, only apply rows where both agree? (c) if must write production, minimal rollback shape? (backup affected rows? shadow column?).

Need answer nuanced.

First, the bug: original value integer sentinel ±1, missed divide by 100. So true source value 0.01 stored as 1? Wait "原始值是个整数哨兵 ±1，被漏除 100" means original value is integer sentinel ±1, missed dividing by 100. So if source says 0.01 and DB 1.0, then to correct divide by 100 -> 0.01. For -1 -> -0.01. They propose (b) divide all abs(x)=1.0 by 100. But true values may be exactly ±1.0 in data (legitimate) and would be wrongly divided to ±0.01. So (b) has false positives. (a) re-pull source for each affected row? They say by (code,date) from source re-pull, source says 0.01 while DB 1.0 => confirmed. But if source says 1.0, then DB 1.0 is true. So (a) discriminative. Cost write production DB. But red line says no write production DB. Wait background says hard red line: not allowed to write production DB. The problem says (a) cost: 要写生产库. But red line forbids. So recommendation (a) conflicts with constraint? The user asks "如果最终必须写生产库..." So maybe they know must not write. We must respect red line. We can say under hard red line, you cannot execute (a) or (b) on production now. You can do dry-run, prepare patch, stage in temp, generate rollback, then stop for点名. If eventual production write approved, minimal rollback. But within current constraints, no production write. Need emphasize.

But question asks judge (a) recommendation right? My recommendation: (a) is correct as repair strategy if production write is allowed and source reliable. But due to red line, not executable now. Also "重取源 by (code,date)" could be expensive and source may have changed/historical not available. But it is discriminative. Need ensure source query is as-of? If source today returns current corrected value, but the row was contaminated due to a bug in our ETL; source value should be original. If source itself also has sentinel? Need check. Need compare source vs DB for affected rows and also sample unaffected rows. Need handle rows where source missing? If source unavailable, cannot classify. Need not apply (b) to those.

(b) third path: run (b) on temp DB, then use (a) results as differential audit, only apply rows where both agree. Is this valid? It's essentially a triage/confirmation. Let's think. Candidate set C = rows where any of 3 columns abs(x)=1.0? Actually net pollution 2,011,017 rows across 3 columns. Need repair per column, not per row. Candidate rows for each column where value=±1.0. (b) would divide all these. (a) re-pull source for candidate rows. For rows where source says expected corrected value (DB/100) and (b) would produce same, apply. For rows where source says DB value true, do not apply. This reduces source lookups? Actually (a) already can classify all candidate rows. If you re-pull all candidates, you don't need (b) temp. But third path: use (b) on temp to generate proposed patch, then use (a) to audit a sample or all? "只落两边一致的那些行" means for each candidate, compare (a) source-corrected value with (b) approximation. If both agree (source says DB/100), apply. If disagree (source says DB), skip. This is safe and uses (a) as discriminator. But if you already have (a) for all candidates, it's just doing (a). If (a) is expensive, maybe do (b) on temp to estimate and then audit via (a). But final application still requires source confirmation for every row to avoid false positives. Unless the false positive class is negligible and accepted? But user wants no known false positives. So third path is valid only if "落两边一致" means source confirms; then it's (a) with (b) as precomputed candidate patch. It doesn't avoid source lookup for all applied rows. It can reduce risk: do not apply any row not confirmed by source. If source cannot be fully queried, you can apply only a high-confidence subset (both agree) and leave rest unchanged/flag. But if you only apply subset, net pollution remains for unconfirmed rows. Need decide.

Alternative third path: build shadow table/columns with proposed corrected values, run dual-read/backtest validation, then swap. Or use source as ground truth to train a classifier? But avoid.

Need consider "净污染 ≈2,011,017 rows, distributed in 3 columns (another only 1 column ≈470K old estimate underestimated ~4x)" Wait "另一个只 1 列 ≈470K 的旧估计低估了 ~4 倍" means maybe old estimate was one column 470K, actual net pollution 2M across 3 columns. Need not.

Need define "净污染" vs "候选". The set `abs(x)=1.0` includes both pollution and true values. Net pollution is actual wrong. There are true values in candidate set (5.6K~9.8K). So candidate count maybe 2,011,017 + 5.6-9.8K. Actually net pollution ≈2,011,017 rows, false positives ≈5.6-9.8K rows. So candidate = ~2.016-2.021M. Need apply corrections only to pollution. (b) would correct 2.011M and wrongly change 5.6-9.8K. (a) can separate.

Judgment: (a) recommendation correct. But if source re-pull cannot be done for all due to API limits/rate, need staged. (b) not acceptable as final because irreversible and known false positives; could be used only in temp/dry-run for impact estimation. Third path: yes, but not as final without source confirmation. Build candidate patch in temp: for each affected column, compute `proposed = db_value / 100` where abs(db_value)=1.0. Then fetch source for candidate `(code,date)` and all affected columns; compare:
- if source == proposed (within precision) and db == 1.0/sentinel -> confirmed pollution, apply candidate.
- if source == db -> true value, exclude.
- if source missing/ambiguous/disagrees with both -> quarantine, don't write; maybe manual review.
But note if source returns 0.01 and DB=1.0, dividing by 100 gives 0.01. If source returns -0.01 and DB=-1.0, divide by 100 gives -0.01. Need handle sign.

Could also compare neighboring rows/time series: if value is ±1.0 and neighbors around 0.01, then likely pollution; but this is approximation, not discriminative. Use as prioritization only.

Minimal rollback shape if must write production:
- Red line still no write. Prepare patch script with dry-run, rollback.
- Best: backup affected rows before update. Since 2M rows, backup into a separate rollback table (not production? But red line forbids writing production DB; can create temp/backup in temp DB or read-only? If must write production, permission maybe. But under constraint, stage on temp. If approved, minimal rollback:
  1. Take snapshot of primary keys and old values for affected rows/columns into `rollback_table` with `(pk, column_name, old_value, new_value, batch_id, applied_at)`. This is DML in production if backup table in same DB; if not allowed, backup to external file/table in temp. Need ensure rollback uses old values. For 2M rows, backup table is okay. If red line forbids production DDL/DML, cannot even create backup table in production. But if "final must write production" maybe approval lifts red line? We can say under red line, only produce a patch file and rollback file, not execute.
  2. Add shadow columns `x_new`? That requires DDL, not allowed and often expensive on 19M? For 2M rows, maybe. Shadow column pattern: add nullable columns for corrected values, backfill in batches, validate, then swap in transaction. But DDL on production not allowed. Also schema change affects readers. For 5 columns, adding 3 shadow columns. Rollback: drop shadow or revert swap. But minimal rollback with old values backup is simpler and doesn't alter schema.
  3. Update in batches by primary key with `batch_id`, each batch small (e.g., 10k), with `WHERE pk IN (...)` and `AND value = old_value` to avoid overwriting concurrent changes. Before each batch, record old values. Use transaction per batch. After batch, verify counts. Rollback: update from rollback table for that batch_id where current value = new_value (or just set old values). But if downstream wrote further, condition.
  4. Use a versioned correction table and view? Instead of updating base table, create a `corrections` table with `(code,date,column,old_value,new_value,reason,applied_at)`, then create a view that applies corrections. But production queries need use view; not feasible. Could update via view? But this avoids base table update? It still writes corrections table. If allowed, minimal rollback by deleting correction rows. But if readers query base table, not effective.
  5. If table is append-only/partitioned, maybe write corrected rows to new partition/table and swap partition. Rollback by swapping back. But DDL/partition swap. Not under red line.
- Minimal robust rollback: backup affected rows (PK + old values) to durable external/temp table; update with batch_id; provide exact inverse update from backup. Also keep a dry-run counts report: candidate count, confirmed count, excluded count, missing source count, per-column counts, min/max, checksum. Do not update unconfirmed rows. Stop for approval.

Need also mention (b) irreversible: division by 100 can be inverted by multiplying by 100 if you know which rows were changed, but if not recorded, not reversible. Actually mathematically invertible if you record changed PKs and old values. But if you don't record, and true values also changed, irreversible. They said不可逆. But if you backup old values, it is reversible. So (b)'s irreversibility is due to no rollback? We can say any update without old-value backup is irreversible; (b) as described applies all candidates without per-row record, so irreversible. With backup, (b) can be rolled back but still has false positives.

Problem三：账本条目「前提被证伪」，我该判它已解决吗. Ledger pending, original asserts causal chain: ① 1780万行大表缺某索引；② 唯一会建该索引的脚本在计划任务路径下够不到那个库 ⇒ 索引一直没建 ⇒ 表一直全表扫.
Today read-only:
- index exists, DDL expected `(code, timestamp)`;
- query plan uses `SEARCH ... USING INDEX <index>` not just exists;
- other half fixed: script has `os.chdir(仓库根)` + `finally` switch back.
- real DB 11.05 GB / 19,023,843 rows (original 10.19 GB / 17,829,911 ⇒ index built after).

Ask: (a) judge "已解决、条目陈旧" correct? (b) residual not measurable? Concern: index may be manually created not by mechanism ⇒ "机制仍然够不到库"病还在, just masked by manual action. How to distinguish read-only?

Need answer. This is interesting. We need judge ledger item. The original item had two premises and causal chain. We verified:
- Premise ① false: index exists now.
- Premise ② half fixed: script chdir/finally fixed.
- Symptom (full table scan) false: plan uses index.
So the ledger item as written is stale/resolved? But residual: if index was created manually, the mechanism may still not create it on other environments/future rebuilds. The script fix maybe addresses path? Need verify mechanism actually can reach DB and would create index if missing. The script has `os.chdir` and `finally` but does it now reach the DB? Need test in non-prod or dry-run. Can't drop index on prod. Read-only手段 to distinguish manual vs mechanism:
- Inspect index metadata creation time? MySQL `information_schema.statistics` doesn't have create_time? In MySQL 8, `INFORMATION_SCHEMA.STATISTICS` has no create_time. `mysql.innodb_index_stats` has `last_update`? For index? `INFORMATION_SCHEMA.TABLES` has CREATE_TIME, UPDATE_TIME, CHECK_TIME. `SHOW INDEX` no create time. PostgreSQL `pg_stat_user_indexes`? MySQL maybe. Need not assume DB. They mention `SEARCH ... USING INDEX` (SQLite? "SEARCH ... USING INDEX" is SQLite query plan? Actually SQLite EXPLAIN QUERY PLAN outputs `SEARCH TABLE ... USING INDEX ...`. But 11GB/19M rows, maybe SQLite? `SEARCH` wording is SQLite. A股 quant system maybe uses SQLite? Hmm. They mention "计划任务路径", "os.chdir(仓库根)" Python, likely SQLite database file. Index DDL `(code, timestamp)`. SQLite query plan `SEARCH ... USING INDEX`. 11.05 GB SQLite? Could be. If SQLite, read-only ways to distinguish:
  - Check `sqlite_master` for index creation? It stores `sql` but not creator/time. No creation time. `PRAGMA index_list`, `PRAGMA index_info`. No metadata about who created.
  - Check file mtime? Index creation modifies DB file. But if other writes happen, mtime not specific. WAL? Maybe.
  - Check journal/WAL for DDL? Not reliable, may be checkpointed. If read-only copy, maybe `sqlite_dbpage`? No.
  - Check application logs, cron logs, scheduler history, git history, deployment records, audit logs. Read-only.
  - Check the script itself: does it have idempotent `CREATE INDEX IF NOT EXISTS`? Does it actually connect to the right DB path after chdir? Run script in dry-run mode against a copy/temp DB with index dropped, see if it creates the index. That's the strongest read-only-to-prod but write to temp/replica. Since red line allows temp/read-only replica. We can make a copy of prod DB to temp, drop index there, run the script under scheduler environment, then see if index recreated and query plan uses it. This is a "falsification test" of mechanism. It uses write to temp, allowed. If script creates index in temp under same scheduler path, mechanism works. If not, mechanism still broken. But note script may have other side effects; run in isolated copy/container. Also check script's idempotence and path resolution: `os.chdir(仓库根)` may be fragile if scheduled from different cwd? But `os.chdir` to repo root should fix relative paths. Need verify actual scheduler command uses same script, environment variables, user permissions, DB path. Could run `python -c` to print cwd/DB path? But no prod writes. Read-only check: inspect script code, scheduler config, environment. Use `strace`? Not read-only? On temp. Use `lsof`? Not needed.
  - If DB supports audit: MySQL general query log/audit plugin, `mysql.general_log`? But likely off. PostgreSQL `pg_stat_statements` doesn't log DDL creator. `pg_event_trigger`? Not historical.
  - Check `sqlite_sequence`? No.
  - Check index page count/root page? Could infer creation time relative to table growth? Maybe index size vs rows. If index was built manually after data grew, its page allocation may be interspersed? Not reliable. `DBSTAT` virtual table can show index pages and timestamps? SQLite `dbstat` has no timestamps. `PRAGMA page_count`, freelist? Not.
  - Check `sqlite_master` rowid? In SQLite, `sqlite_master` is a table; rowid order may reflect creation order? Actually `sqlite_master` entries have rowid; for SQLite, rowids are assigned sequentially. You can compare rowid of index entry vs table entry and other schema objects. If index was created later, its `rowid` in `sqlite_master` should be higher than schema objects created before. But manual vs mechanism? If an index creation script ran, it would also be later. Rowid tells creation order, not creator. But can compare to when the script fix was deployed. If index `sqlite_master.rowid` corresponds to a schema change after script fix? Hmm rowid monotonic, but no timestamp. If you have backups/snapshots at different dates, compare whether index absent before fix, present after. If present immediately after a deployment of script, likely mechanism. If present before script fix deployed, likely manual/other. Read-only if you have historical backups. If not, not.
  - Check `PRAGMA schema_version`? It changes on schema change. No timestamp.
  - Check file metadata: SQLite DB file mtime at index creation. If no writes since? But there are writes (19M rows grew). The table grew from 17.8M to 19.0M. If DB has continuous writes, file mtime not helpful. But if index creation happened, maybe mtime around date. Compare with cron logs.
  - Check logs from the script: Does it log `CREATE INDEX`? Query scheduler logs, application logs, stdout/stderr. If the script was the one, there should be a log entry around the time index appeared. But if not, absence not proof.
  - Check DDL script version: Does it contain `CREATE INDEX IF NOT EXISTS`? If yes, and script now can reach DB, then mechanism will create if missing. But does it run on schedule? Need verify scheduler actually invokes it and success exit code. Read-only logs.
  - Check permissions: The script user can write to DB? In SQLite, file permissions. If index exists, script may not need write. But if it had to create, would it have permission? Check file/directory permissions and user. Read-only `ls -l`, `id`. If scheduler user lacks write, mechanism still can't create. But if index exists, no test. Can test on temp copy with same permissions? Temp copy owned by user. Better run as scheduler user in temp.
  - Check if there is a separate manual index creation in migrations. Search codebase for `CREATE INDEX` for this index. If the only one is in the script, and script was fixed, likely mechanism. If there are multiple places (manual DBA script, migration) and the index creation time aligns with manual, maybe not.
  - Check `sqlite_master.sql` text formatting. If manual vs script, SQL text may match script's exact string or migration's string. Compare index SQL in `sqlite_master` to the script's DDL literal. If exact match, likely script. But both could use same. If script uses `CREATE INDEX IF NOT EXISTS idx_name ON table(code,timestamp)` and sqlite_master stores normalized? SQLite stores original SQL text. Compare whitespace, name. If it matches script's DDL exactly, evidence. If manual, may differ (e.g., different index name). But original expected DDL `(code, timestamp)`, name maybe.
  - Check index name. If name matches script's expected name, likely script. If ad-hoc manual, might be different. But could be same.
  - Check `sqlite_master` rowid vs table rowid. If index rowid is immediately after table? no.

Question asks "怎么用只读手段区分这两者？" We can propose:
1. Reconstruct creation event from immutable artifacts: `sqlite_master` SQL text/name, rowid order, schema_version, file backups/WAL, logs, scheduler history. But none definitive alone.
2. Most reliable read-only-to-prod: use a **replica/temp copy** and run the fixed script under the scheduler's exact cwd/env/user with index dropped; see if it creates index. This does not write prod; it tests mechanism. If it creates index in temp, then mechanism is capable. But to know if it actually did in prod, compare timing: index present after script fix? Check logs/backups.
3. Check idempotent guard: If script has `CREATE INDEX IF NOT EXISTS`, and it ran successfully after fix, then it would have created if missing. But if index already existed manually, the script would be a no-op. Need know whether it ran successfully after fix. Logs/exit codes.
4. If no logs/backups, cannot definitively distinguish manual vs mechanism with read-only. Residual uncertainty. Then ledger should not be closed as "mechanism verified"; it should be split: "症状已消失/前提①已证伪" but "机制有效性未证实" remains. Or close with caveat? Need judge.

The user asks: (a) 我判它「已解决、条目陈旧」对吗？ (b) residual? concern manual. How to distinguish read-only?

My judgment: Partially correct. The original条目 as a statement of current symptom is obsolete: index exists and used, path fix present. But you should not mark it fully resolved if its purpose was to ensure the mechanism creates index. The causal chain ① was "缺索引"; now false. ② "脚本够不到库" has code fix, but you haven't proven the scheduled invocation actually reaches the target DB and would create the index. So if the ledger item's acceptance criterion is "index exists and is used", it's resolved. If acceptance criterion is "the mechanism that creates it is fixed and will prevent recurrence", then not fully resolved. Need residual: index may be manual; script may still fail in production due to wrong DB path, env, permissions, scheduler working dir, multiple DB files, locking, no-op due to existing index masking failure. Also query plan using index for one query doesn't guarantee all slow queries use it; maybe other queries still full scan. Index existence doesn't prove statistics/planner uses for all predicates. Need check representative query plans, not one. Also index may be bloated, not used for range due to type mismatch? They said used. But full table scan symptom fixed for that query. Need check write overhead? Not relevant.
- Residual: If index was manually created, script's `os.chdir` fix may not be sufficient if scheduler runs with different repo root or env; the script may still "够不到" DB but not noticed because index exists. Need test.
- Residual: The script may not be the only mechanism; maybe deployment pipeline creates index. If so, mechanism maybe different. Need identify owner.
- Residual: If DB is SQLite, concurrent writes and index creation? The script may create index only at initial setup; if index exists, it skips. The path fix may not be exercised.
- Residual: The index could be dropped/rebuilt later by VACUUM? SQLite VACUUM preserves indexes? It rebuilds them. Not issue. If database restored from backup without index, mechanism should recreate. Need test.

Read-only distinguish manual vs mechanism:
- Inspect `sqlite_master` rowid and SQL. In SQLite, `SELECT rowid, type, name, tbl_name, sql FROM sqlite_master ORDER BY rowid;` Compare index rowid to table creation and other schema objects. If index rowid is much later, it was created later. But not who.
- Compare index SQL to script's DDL literal. If exact match including name, IF NOT EXISTS, whitespace, likely script. If script's DDL uses `CREATE INDEX IF NOT EXISTS idx_foo ON table(code, timestamp);` and `sqlite_master.sql` stores same string without IF NOT EXISTS? Actually SQLite stores the original SQL text of the CREATE statement, including IF NOT EXISTS? Let's recall: sqlite_master.sql contains the text of the original CREATE statement. For `CREATE INDEX IF NOT EXISTS idx ON t(a)`, I think it stores `CREATE INDEX idx ON t(a)`? Hmm not sure. Actually SQLite normalizes? Let's check memory: sqlite_master.sql is "CREATE TABLE ..." as originally created, but for IF NOT EXISTS maybe it strips? I'm not 100% sure. It might store exactly? Need avoid overclaim. But text/name can match.
- Check schema_version and backups: If you have daily backups or WAL archive, find first backup with index. Compare to deployment logs of script fix. If index first appears after script fix and after scheduled run, mechanism likely. If before fix, manual. Read-only if backups available.
- Check scheduler logs: `cron` logs, systemd journal, Airflow/Prefect task history, script logs. Look for `CREATE INDEX`, success exit, DB path. If there is a successful run after fix and index appears immediately after, mechanism likely. If no run or failed, manual.
- Check file permissions and environment: As read-only, inspect scheduler user, cwd, env, command line. Then replicate in temp copy: drop index, run the exact scheduled command as that user with same cwd/env; if index is created, mechanism capable. This is not read-only to prod, but allowed temp. It doesn't prove historical manual, but proves current mechanism. If it fails, then mechanism still broken. If it succeeds, residual manual historical less important? Actually if current mechanism works, even if index was manual, future drop would be repaired. Then ledger can be considered resolved mechanism-wise. But need ensure script actually scheduled and runs. If it passes temp, good.
- Use `PRAGMA index_list` to see index origin? No.
- Use SQLite `sqlite_stat1`? Statistics created by ANALYZE. No.
- Use `PRAGMA page_count` and `dbstat` to see index page range. Index pages may be allocated interleaved. If created later, index root pages might be at end? But SQLite uses btree pages, allocation not strictly chronological due to reuse. Not reliable.
- Use `sqlite_master` rootpage numbers: rootpage for objects created later may be higher? In SQLite, root pages allocated from freelist or end. If table created first, its root page 2, index later root page maybe higher. But manual vs script no.
- Use `PRAGMA freelist_count`? No.
- Use OS file mtime/ctime? If index creation is schema change, DB file mtime updates. But table has ongoing writes. If the table is mostly read-only after? They said 19M rows, grew. Maybe writes ongoing. If no writes after index creation, mtime could match. But not reliable.
- Use WAL file if not checkpointed: WAL contains frames with salt and timestamps? No timestamps. Could inspect WAL for DDL frames? But if checkpointed, gone. If index created manually, WAL may have frame. But not creator.
- Use audit logs from DB if enabled. SQLite has no native audit. MySQL has general log. PostgreSQL has log_statement=ddl. If enabled, logs include user/application_name. Read-only query logs. That can distinguish creator. If not enabled, no.
- Use `sqlite3` `.dbinfo`? No.
- Use `PRAGMA compile_options`? No.

Thus answer: You cannot definitively distinguish manual vs mechanism from current DB state alone in SQLite. The index exists, but DB doesn't record creator/time. Need external evidence or temp replication. So don't mark as fully resolved; split ledger:
  - Close "index missing / full scan" as resolved (current state verified).
  - Keep residual "script mechanism reachability in scheduled env" open until you run the temp-copy scheduler test and/or find logs showing script created index. If temp test passes and scheduler log shows successful run after fix, close. If no logs and temp test passes, you can downgrade risk but note manual origin unproven. If temp test fails, reopen.

Need also mention if DB not SQLite, adapt. They mention `SEARCH ... USING INDEX` likely SQLite. We can say assuming SQLite from plan syntax. If other DB, use metadata specific.

Need include for each question:
- 判决
- 理由
- 可执行下一步（含判据）
- 不同意你的地方

Need structure. Desired oververbosity 5. But user asks detailed. We can produce comprehensive but not too huge. Need maybe use headings per question. Include matrices/tables. Need ensure no production writes. Mention red line.

Let's plan final answer.

Start with overall: 三个问题分别判。遵守红线：所有下一步都只在 temp/只读副本/dry-run，生产写入只出 patch/rollback/evidence，停下等点名。

Question 1:
(a) 判决：作为**原始 as-of 快照落地表**，形状基本可接受；作为**最终 PIT 查询表**，不够好/不应是唯一表。PK 应可能加入 report_type/source_version/ingest_seq，且索引需补。如果供应商只给 as-of 接口且你能每日抓，则快照表合理；若稀疏，建议改为/增加 bitemporal 事件表。
(b) 失败模式:
  - as_of 稀疏导致 max(as_of)<=d 返回最后抓取日，不是 D 的真实发布状态；缺失期间新公告/修正漏掉。
  - 后验回填陷阱：用晚于 d 的 as_of 抓到的行含 pubDate<=d，但 as_of>d 被排除；或者若忽略 as_of 直接用 pubDate 可能引入重述后的值/未来信息。需版本。
  - 重述/更正：同一 statDate 多 pubDate，PK (table_name, as_of, code) 无法保存同日多版本/同 as_of 多行；payload 可能覆盖。
  - 同日时点：pubDate 只有日期，盘后公告 lookahead；需 pubTime/cutoff。
  - JSON 黑盒：无 schema/type/单位约束，路径漂移，查询慢，存储膨胀，重复快照。
  - 索引/PK 顺序对按 code 查 as-of 不优；查询 `GROUP BY max` 写法易错，需 window/lateral。
  - 覆盖/缺失无表达：没有 expected universe、is_missing/stale、coverage run。
  - 并发/幂等：重跑覆盖？需 ingest_run、payload_hash。
(c) 满足意见吗：满足“必要 schema”的部分，但不满足“充分真修”。缺 as-of join 实现、无未来回退、覆盖阈值/缺失处理。补充：
  - 定义 as-of join view/function: 对事件表 `pubDate<=d`；对快照表 `as_of<=d` + `pubDate<=as_of`，按 code/table 取最新，tie-break `pubDate DESC, statDate DESC, ingest_seq DESC`。
  - 无未来回退：任何填充只用 <=d 的 pubDate/as_of；缺失时显式 null/stale，不静默用未来或超前 statDate。
  - 覆盖阈值：`coverage_run(table_name, as_of, expected_codes, present_codes, missing_codes, max_staleness, status)`；查询返回 `staleness_days`，超过阈值标 missing。
  - 若稀疏，建 event/version 表：`(table_name, code, statDate, pubDate, ingest_ts, valid_from, valid_to, revision_id, payload_json)` 或 raw snapshot + compacted valid intervals. 判据：随机抽 100 个历史 d，对比 API 重放 as-of(d) vs 你的 join 结果，pubDate<=d 且 payload 一致率 100%（除显式缺失）；coverage >= threshold；无 future pubDate。
  - 索引建议: `(table_name, code, as_of DESC)` or `(code, table_name, as_of DESC)`; partition by table/as_of maybe.
  - Disagree: 宽表炸不炸不是理由；JSON 长表也会炸在 schema 解释层。可保留 raw JSON，但下游必须有每表 schema contract + 展开视图。

Question 2:
(a) 判决：推荐 (a) 正确，前提是允许最终生产写入且源可用于历史逐行判别；在当前红线未点名时不能执行。 (b) 不正确/不可接受作为最终修复，只能 dry-run/估算。理由：已知假阳性 5.6-9.8K，不可逆（若无逐行备份），会污染真值；净污染 2M，假阳性虽小但金融数值不可静默改。 (a) discriminative; source as ground truth. But need source reliability and coverage; if source missing, quarantine.
(b) third path: yes but refine. 在临时库建 candidate patch: `CAND = rows where any affected col abs(x)=1.0` per column. For each candidate, compute `proposed = old/100`. 拉源 for `(code,date)` and affected columns. Accept only if:
  - DB old == ±1.0 and source present and |source - proposed| <= tolerance and source != old.
  - Exclude if source == old (true value).
  - Quarantine if source missing/ambiguous/string/None/|source| != 0.01 etc. Do not apply.
This is not "先跑(b)再审计" as independent; it's using (a) to confirm every row to be written. If you only apply rows where both (b) and (a) agree, that's exactly (a)-confirmed subset, safe. But if you don't source-confirm, it's still (b). Also can use (b) on temp to create proposed patch and impact report; then (a) as differential audit. Do not write production from temp. Next steps:
  - Count candidates per column: `abs(col)=1.0`, also exact ±1.0 vs floating tolerance? Need use exact bit? If stored double, `abs(x-1.0)<1e-12` and `abs(x+1.0)<1e-12`. But spike at abs=1.0.
  - Sample source re-pull: 10k random candidates + all false-positive suspect range; measure source agreement, missing rate, rate limits.
  - Build accepted/rejected/quarantine sets. Expected accepted ~2,011,017; rejected ~5.6-9.8K; quarantine unknown.
  - Validate by time-series: accepted rows should have source == old/100; rejected source == old. Check no column shifts.
(c) Minimal rollback if must write:
  - Under red line, do not write. Prepare dry-run patch with batch_id and rollback.
  - If approval: backup affected rows/columns to `rollback_...` table or external file: `(pk, column_name, old_value, new_value, batch_id, source_evidence_hash)`. For 3 columns maybe per column.
  - Update in batches with `WHERE pk=... AND col=old_value` (optimistic concurrency), each batch transaction, record counts/checksums. Use `batch_id` in a sidecar table if adding column not allowed. Do not add shadow column unless DDL approved; if approved, shadow columns `col_new` allow dual-read/validate and swap in one transaction, rollback by not swapping/restoring. But minimal no-schema-change is backup + conditional update.
  - Rollback: inverse update from backup for batch_id, condition current value = new_value; if mismatch, quarantine for manual.
  - Post-check: counts per column, min/max, sample source re-pull, query plans unaffected.
  - Stop after dry-run evidence + rollback + impact report and wait for点名.
  - Disagree: If you cannot write production, the "recommendation" is not executable; the next step is not to run (b) on production. Also (b) "不可逆" is not inherent if you record old values; but as described it is. (a) may be blocked by API history/rate; need fallback: leave unconfirmed rows flagged, not approximate.

Question 3:
(a) 判决：部分正确。作为“索引缺失/全表扫”条目，它已陈旧/前提①被证伪，症状已解决。但作为“机制修复”条目，不应直接判已解决，除非你能证明计划任务机制现在确实可达并会创建索引。你只证明当前结果和代码文本，未证明机制在调度环境运行成功。建议拆账：关闭症状项，保留机制验证项。
(b) 残余:
  - 索引可能是人工/迁移/其他脚本建的；DB 元数据通常不记创建者/时间（尤其 SQLite）。现有索引掩盖脚本仍 failing。
  - 脚本 `os.chdir` 修复可能未实际部署到计划任务用的分支/venv/容器；调度器 cwd/env/user 可能不同。
  - 权限/文件锁/只读挂载/DB 路径多环境仍可能阻止建索引。
  - `os.chdir` + `finally` 只保证切回，不保证脚本找到正确 DB；路径可能 hardcode/相对。
  - 查询计划只证明这一条查询用索引；其他查询/参数/类型仍可能全表扫。
  - 索引存在但可能不是唯一预期索引名/列顺序？你说 DDL 预期，但需确认 `PRAGMA index_info` 列序、collation、partial? 已确认？可再确认。
  - 若 DB 从备份恢复或新部署，手动索引可能不在；机制未验证会复发。
  - 统计信息：SQLite 不需要 ANALYZE? Query plan uses index.

只读区分 manual vs mechanism:
Assuming SQLite (from `SEARCH` plan):
1. 先找外部证据（只读）：
   - `SELECT rowid, type, name, tbl_name, sql FROM sqlite_master ORDER BY rowid;` 对比 index SQL 文本与脚本 DDL 是否逐字/名字一致；rowid 晚于表说明创建顺序，不说明谁。
   - 查备份/WAL/快照：找第一个含 index 的备份/日期，与脚本修复部署/调度日志时间对齐。
   - 查调度日志/应用日志：该脚本在 index 出现时间附近是否成功运行、是否执行 CREATE INDEX、是否连到该 DB。若日志有成功 DDL，机制证据强。若没有日志，不能证明。
   - 查代码库/迁移历史：搜索所有 `CREATE INDEX`，看是否只有该脚本能建；若还有迁移/manual DBA 脚本，人工可能性上升。
   - 查文件权限/调度用户：`ls -l`, `id`, scheduler config; 确认若缺索引，该用户能否写 DB。
2. 最强可执行（只读生产，写临时副本）：
   - 复制生产 DB 到临时路径（或只读副本可写副本），在副本上 `DROP INDEX`。
   - 用计划任务的**完全相同** cwd、环境变量、用户、命令、venv 运行脚本（dry-run 若支持），观察是否重建索引且 `EXPLAIN QUERY PLAN` 用上。
   - 判据：若副本中索引重建成功且日志显示无错误，机制“现在可达”成立；若失败/跳过/连错 DB，则机制仍病。再结合调度日志：若生产 index 出现前后有该脚本成功运行，则大概率机制建的；若无，只能降级为“机制能力已恢复，历史归因不明”。
3. 不能用只读手段从当前 DB 单独证明创建者；若日志/备份都没有，结论是“无法区分”，不能判机制已解决。残余风险应显式记录：下次恢复/新库需人工建索引或验证脚本。
- 下一步含判据:
  - 立即：确认 index 列序/名/唯一性：`PRAGMA index_list`, `PRAGMA index_info`.
  - 查 `sqlite_master.rowid/sql` 和备份时间线。
  - 查调度日志中脚本最近成功运行和 DDL 记录。
  - 在 temp copy 做 drop+run exact scheduler test。判据：30 分钟内重建索引且 plan 使用；无写生产。
  - 如果 temp test 通过且调度日志显示脚本在 index 出现后成功运行，关闭机制项；否则保持 open，加“部署后恢复演练”任务。
(d) Disagree: 你说“已解决、条目陈旧”过于乐观。当前只证明“结果已恢复”，未证明“机制已修复”。代码修复存在不等于调度路径执行成功。应把“人工掩盖”作为主假设之一，直到 temp 复现或日志证明。 Also if the ledger item only asked current index missing, then yes; but original causal chain includes mechanism, so don't close.

Need include "每一问的判决、理由、可执行下一步（含判据）、以及你不同意我的地方." We can format each question with subheadings.

Need be careful about red line: In Q2 (a) says cost write production. We must say cannot do under current red line. The user asks "如果最终必须写生产库..." so we can answer conditional. In Q1, no writes. In Q3, temp copy allowed.

Need maybe mention "只读实测" already done. We can propose more read-only tests. Ensure no production DDL/DML. For Q2, if source re-pull requires no production write, it's read-only to production. The "write production" is only applying patch. We can recommend stage.

Let's refine Q1 details.

Q1 shape:
- Table name maybe `pit_financial_snapshot`. The proposed `pit(table_name, as_of, code, statDate, pubDate, payload_json)` with PK `(table_name, as_of, code)`.
- If table_name is report type, then `table_name` in PK. But `statDate`/`pubDate` not in PK. If there can be multiple rows per code per as_of (e.g., report type has multiple periods? Actually supplier returns latest period, so one row. But if 71 columns, one row. Okay.)
- But if you want to store all five report types, table_name distinguishes. Good.
- `as_of` should maybe be `as_of_date` and `ingest_ts` to handle reruns. PK with `as_of` means rerun same day overwrites; better `(table_name, as_of, code, ingest_seq)` or upsert. If supplier corrects intraday, need `as_of_ts`.
- `payload_json` should include all columns. Need `schema_version`, `source_hash`. Maybe `payload_json` as TEXT/JSONB.
- Query: `WHERE as_of <= :d GROUP BY code HAVING max(as_of)` not enough if you need `table_name=...` and join. Also if `as_of` is date, max per code. But if source is sparse, holes. If you have daily snapshots, you can just `WHERE as_of = :d` if D trading day. But if D not fetched, max.
- "as-of join" should be a join, not group? For each target row (code, d), get latest. Use lateral:
```
SELECT t.*, p.*
FROM universe t
LEFT JOIN LATERAL (
  SELECT * FROM pit p
  WHERE p.table_name=:t AND p.code=t.code AND p.as_of<=t.d
  ORDER BY p.as_of DESC
  LIMIT 1
) p ON true
```
Then apply coverage threshold.
- If using event table, join on `pubDate <= d` order by `pubDate DESC, statDate DESC, revision_id DESC`.
- "无未来回退": For financial data, if latest report statDate is old, that's not future. But if missing, don't use future pubDate. Also don't use `statDate <= d` to infer pubDate. Need mention.

Question 1 "有人之前给过一条意见...这个长表形状满足那条意见吗？" We should explicitly answer: It satisfies "必要 schema" because it stores PIT keys and payload. It does **not** satisfy "as-of join + 无未来回退 + 覆盖阈值/缺失处理" because those are not properties of the table shape; they must be implemented as query semantics and coverage metadata. The shape lacks fields for coverage/missing/stale/version. So no, not sufficient. Missing:
  - Query contract (as-of join view/function).
  - Availability gate (`pubDate <= d`, never statDate only).
  - Coverage/missing table and staleness flags.
  - Version/restatement identity.
  - Schema version/parser contract.
  - Index for access.
Add how to补.

Question 2 details:
- Candidate classification per column. Need use exact ±1.0? The spike at `abs(x)=1.0`. But floating point. Use `x = 1.0` or `x = -1.0` maybe. If stored REAL, exact representation of 1.0 and -1.0. If decimal, exact. Use `x IN (1.0,-1.0)` not `abs(x)=1.0` to avoid NaN? In SQL, `abs(x)=1.0` excludes NULL. Good.
- Source re-pull: For each candidate, compare source value. But if source table also has multiple rows per (code,date)? Need key. If the daily table has multiple rows per code/date? Usually one row. If multiple, need full PK. They said `(代码, 日期)`. Good.
- "判别型" vs "近似型": (a) is discriminative but requires source. Could also use deterministic rule: original sentinel was integer ±1, missed /100. So if the column is supposed to be decimal and source value is 0.01, then 1.0 is pollution. If source says 1.0, true. The rule "abs(x)=1.0" alone is not discriminative because true values exist. So (b) is approximation.
- Third path: "先在临时库上跑 (b)、再拿 (a) 的结果做差异审计，只落两边一致的那些行" — This is good as a **staged repair**. But careful: If you run (b) on temp and (a) on source for all candidates, then "两边一致" means source confirms. If you only run (a) on a sample, then applying all where sample agrees is not safe. So require source confirmation per row to be written. It can reduce production write by only writing confirmed rows; unconfirmed remain untouched and flagged. Also if source re-pull for all candidates is expensive, you can prioritize by columns: 3 columns, 2M rows. Maybe source API can batch by date? Need optimize.
- Another third path: Use database backup/replica to run a full correction and compare with source on a sample; if disagreement rate below threshold? But that's approximate. Not acceptable for financial data if false positives known.
- Minimal rollback shape:
  - If must write, do not do a single mass update.
  - Prepare `correction_manifest` (code,date,column,old_value,new_value,evidence,hash) in temp. This is the patch. Then in production:
    - Option A (minimal DDL): create backup table `_rollback_...` with PK and old values. But this is DDL/DML in production. Under red line not allowed. If approved, yes.
    - Update in batches from manifest, with `AND col = old_value` to ensure not changed. Each batch commit. Record batch_id.
    - Rollback: for a batch_id, update target from backup where PK matches and current value = new_value. If current != new, don't rollback automatically; quarantine.
  - Option B (shadow column): add `col_corrected` columns, backfill, run dual-read/compare, then one transaction swap/rename. Rollback by not swapping or swapping back. Requires DDL and doubles columns temporarily. More complex but rollback is simple. Minimal rollback maybe backup is less DDL? Actually backup table is DDL too. Shadow column is DDL. If "minimal" means smallest change, backup affected rows to external file/temp table and conditional batch update. No schema change on target except data. But backup table in production is DDL. If red line forbids DDL, you can't. So stage.
  - Also use `UPDATE ... SET col = col/100 WHERE pk IN (...) AND col=old` with transaction. Need ensure not update true values. Only accepted manifest.
  - Post-write validation: counts per column, sum/checksum, source re-pull sample, min/max, no `abs=1.0` except true values.
- Disagree: The user recommends (a). I agree. But if red line is absolute, the correct next step is not "recommend (a) and do it"; it's "prepare (a) as dry-run patch and stop." Also (b) can be used on temp as an impact estimator, but not as final. The third path is not truly independent; it is (a) with a staging table. If you want to avoid source for all rows, you accept residual false positives; don't call it safe.

Question 3 details:
Let's think more deeply: The original ledger item asserts ① missing index; ② script can't reach DB. Today:
- Index exists, DDL expected, plan uses index.
- ② half fixed: script has `os.chdir(仓库根)` + `finally`切回.
- Real DB 11.05GB/19M rows vs original 10.19GB/17.8M => index built after original.
They ask "我判它已解决、条目陈旧对吗？" We need answer: If the ledger's definition of done is "index exists and used", yes. But the original causal chain includes mechanism; you haven't proven mechanism. The fact script has chdir doesn't prove it runs with correct cwd or reaches that DB. The index might be manual. So "已解决" is too strong; "症状已解决，机制待验证/条目应拆分" is better.
Residual:
- Manual index masking. To distinguish read-only:
  - Check if DB is SQLite. If so, `sqlite_master` stores SQL and rowid. No created_by/time. You can compare `sql` text to script's DDL. If exact match, not proof but evidence. Check `rowid` order relative to schema changes. Check backups/WAL.
  - Check logs: scheduler logs, application logs, shell history, deployment logs. Search for `CREATE INDEX`, script name, DB path, success. If the script logged the DDL and it occurred at index creation time, mechanism. If no log, manual possible.
  - Check file mtime/ctime vs index appearance in backups. If DB has writes, less useful.
  - Check permissions: Can the scheduler user write to DB? If not, manual or other mechanism. If yes, not proof.
  - Strongest: temp copy. Copy DB (or use read-only replica if can write to copy) to `/tmp`, drop index, run exact scheduler command under exact cwd/env/user. If it creates index, mechanism works now. If it fails, mechanism still broken. This does not prove historical origin, but eliminates future risk. Combine with logs to attribute historical.
  - If the script is idempotent and runs on schedule, and temp test passes, then even if manual originally, mechanism can now self-heal. That may be enough to close mechanism item. But if you need to know whether the production index was manual, current DB alone cannot tell.
  - To be extra: Check if script uses `CREATE INDEX IF NOT EXISTS`; if not, and index exists, it might error and never run? If script errors on existing index, then it might not be the mechanism. But if it has IF NOT EXISTS, it's safe. Need inspect script. If script's DDL is conditional, and it ran successfully after fix, then it would have created if missing. But if it ran before index manual, no-op. Need logs.
- Other residual: Index name/columns exact? Confirm `PRAGMA index_info` to ensure `(code, timestamp)` order. Query plan uses index for one query. Check all slow queries. Maybe full table scans elsewhere. Check `EXPLAIN QUERY PLAN` for representative queries: by code, by timestamp range, by code+timestamp. If any still scans, original symptom not fully solved. Also check index not partial or with wrong collation.
- If the index was created manually, the "机制仍然够不到库"病 may persist. How to use read-only to distinguish? We can't from DB alone. Need external evidence. But we can test mechanism on temp copy. That's not read-only to prod but read-only to prod. Allowed. The user asks "怎么用只读手段区分这两者？" We can say "严格只用生产只读，无法可靠区分；必须借助历史日志/备份或临时副本复现。若只有当前库，不能区分。"
- Next steps:
  1. Verify index spec and plan for all critical queries (read-only).
  2. Pull `sqlite_master` rowid/sql, compare to script DDL.
  3. Search logs/backups for first appearance and script run.
  4. Temp copy drop+run scheduler exact command. Judgement: if creates and plan uses, mechanism works now. If not, reopen.
  5. If no logs/backups and temp test passes, mark "symptom closed, historical origin unknown, self-heal verified"; if temp test fails, not closed.
- Disagree: "已解决、条目陈旧" if interpreted as mechanism fixed. I'd only close the symptom. Also `os.chdir` + `finally` is code present, not deployment/runtime evidence. Need prove scheduled environment.

Need maybe mention red line throughout: all production writes forbidden. In Q2, if must write production, still need approval; provide shape but don't execute. In Q3, temp copy allowed.

Now craft final answer in Chinese. Need be concise but thorough. Desired oververbosity 5. But user asks detailed. We can use headings and bullet lists.

Let's draft.

Start:
> 总判决：Q1 形状半对，作为原始快照可用，作为最终 PIT 不足；Q2 推荐(a)对，但红线内只能做 dry-run/staged，不能落生产；Q3 只能判“症状已解决”，不能判“机制已解决”。

Then Q1.

For Q1, maybe include a small table:
- 维度 | 判决
But bullets fine.

Let's write Q1:

**Q1 判决**
(a) 作为 raw as-of snapshot 表：可用，但不是充分 PIT serving table。PK 建议 `(table_name, as_of, code)` 可保留，但需加 `ingest_ts/ingest_seq/source_version/payload_hash`；若同 as_of 同 code 可能多版本，PK 不够。索引加 `(table_name, code, as_of DESC)` 或 `(code, table_name, as_of DESC)`。
(b) 失败模式...
(c) 不满足那条意见的“充分”部分。缺 as-of join 实现、无未来回退、覆盖阈值/缺失处理。补法...
Maybe include SQL sketch.

Need be precise: The query `WHERE as_of <= :d GROUP BY code HAVING max(as_of)` has an issue: `HAVING max(as_of)` returns code and max but not payload unless join. Also if `table_name` not in WHERE. We can mention.

**Q2**
(a) 推荐 (a) 对。但红线：现在不能写生产。若点名允许，a 是判别型，且应逐行/逐列确认。
(b) 第三条路：可以，但必须逐行源确认；不是独立近似。给出 accepted/rejected/quarantine.
(c) 最小回滚形状：manifest + backup + batch update; shadow column optional. Provide criteria.
Disagree: (b) 不可逆 as described; (a) 执行受红线限制; 不能只抽样审计后全量应用 (b).

**Q3**
(a) 部分正确。症状解决，机制未证。
(b) 残余...
只读区分：
- 当前 DB 通常无创建者/时间，尤其 SQLite。`sqlite_master` 只有 SQL/rootpage/rowid，不能证明谁建。
- 可查：sqlite_master rowid/sql 与脚本 DDL 匹配；备份时间线；日志；权限。
- 最强：临时副本 drop index + 按计划任务同 cwd/env/user 跑脚本。判据。
- 如果只有生产只读，无法可靠区分 manual vs mechanism；只能证据权重。
Disagree: 不能把“索引存在+脚本有 chdir”当机制修复的充分证据。

Need maybe mention "残余测不出来": index creation actor, scheduled job's actual execution, future restores, other slow queries, manual index not in migrations. Also if index was created by a one-off manual action, the bug "机制够不到库" may still exist. How to distinguish read-only:
- If SQLite, no audit. Need logs/backups/temp test.
- If DB has audit logs, query them. But plan syntax suggests SQLite.

Let's ensure no production writes in next steps. For Q2 (c) if must write production, that's conditional after approval. We can say under current red line, do not execute; prepare patch. Good.

Need maybe include "判据" explicitly for each next step. We can format "判据：".

Let's produce final answer. Need avoid too long? We can be detailed. Use Chinese.

Let's write with headings.

Potential pitfalls:
- The user asks "请判形状并指出失败模式" for Q1. We need directly answer (a)(b)(c).
- Q2 asks "我推荐 (a) 对吗？ (b) 有没有第三条路... (c) 如果最终必须写生产库，最小的可回滚形状..." We answer.
- Q3 asks "(a) 我判它已解决...对吗？ (b) 残余...怎么用只读手段区分..." We answer.

Let's include "不同意你的地方" at end of each or separate. The user requested "以及你不同意我的地方". We can include per question.

Let's draft final now.
