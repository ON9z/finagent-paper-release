# VERIFY-NEWS-CHAIN —— `news_articles` 下游连锁核验（独立分片，2026-09-25）

范围：`backfill_money_standalone.py` 的 `is_analyzed` 修复（commit `47f82bf`）是否引入连锁后果。
⛔ 全程只读（`mode=ro` 连接 + grep + Read），未写任何被跟踪文件。

---

## §0 一句话判

**修复本身是安全的（无连锁触发）——但它「修好」的那条通路，是唯一不写这张表的通路；
而真正在写这张表的通路（`DailyPipeline.fetch_and_analyze_news`）自己有一个同族未修缺陷。**
三点判据：

1. ⭐ **`is_analyzed` 在全仓（含 JS/HTML/JSON/日志）零读取者** ⇒ 你让新行真的写进去，
   **没有任何「待分析队列」会被启动**，「新行被处理」= 否（读过代码，证据见 §1-Q2）。
   ⇒ 所以不是「半个修复」。
2. ⛔ 但**前提句「原来一行都没写进去」只对 `backfill_money_standalone.py` 这一段成立**：
   `news_articles` 现在 **2,711 行**，全部由 **`src/data/pipeline.py:993` 的 SQLAlchemy core insert**
   （`DailyPipeline.fetch_and_analyze_news`，跑在 `web_server` 的日程里）写入，最新一行
   `publish_time=2026-09-24 18:40` ⇒ **这张表不是「被喂不到」的饿表**。
3. ⛔ **`is_analyzed` 这个列今天是坏的，而且坏在另一条写者上** ——
   `src/data/pipeline.py:1037` 的 `article.is_analyzed = True` 打在一个**从未 `session.add()` 的
   游离 ORM 对象**上（同函数只 `add_all(sentiment_batch)` / `add(policy)`），**永远不到库**；
   而真正落库的 dict（`pipeline.py:988-992`）**硬编码 `"is_analyzed": False`**。
   ⇒ 实证：`≤2026-09-10` 的新行**全为 1**，`≥2026-09-11` 的新行**全为 0**（972 行），
   与 `pipeline.py:984` 自述的「09-11 批量落库重构」**日期严丝合缝**。
   ⇒ **你补的 `0` 是「按声明语义正确、按活库现状无效」的值**（见 §2-③）。

---

## §1 命令与原始输出

### Q1 谁读 `news_articles`（三位置：定义 / 别名 / 消费者）

通路 A（列名精确）：`grep -rn "is_analyzed" --include=*.py --include=*.sql --include=*.bat .`
→ 仅 5 个符号位点：`models.py:395` / `pipeline.py:978,991,1037` / `repositories.py:360` / `backfill_money_standalone.py:68`。
通路 B（**全类型、无 `--include`、无 `head`**）：`grep -ri "is_analyzed" . | grep -v '^./.git/' | grep -v __pycache__`
→ 追加命中只有 `.md` 文档、`logs/*.txt`、`web_server.stdout.2026-09-21.log`、以及二进制 `data/market_data.db`。
⇒ **两条互相独立的通路同为「零读取者」** ⇒ Q2 = 否（不是「我没找到」）。

| # | 符号 | 文件:行 | 读/写 | 进学习/决策/交易路径？ |
|---|---|---|---|---|
| 1 | `NewsArticle.is_analyzed`（列定义） | `src/data/storage/models.py:395` | 定义 | — |
| 2 | `backfill_money_standalone.main` 裸 INSERT | `backfill_money_standalone.py:67` | **写** | ❌ 不进（无人跑，见 Q5） |
| 3 | `DailyPipeline.fetch_and_analyze_news` core insert | `src/data/pipeline.py:993`（dict 在 `:988-992`） | **写** | ⚠ **间接进**（喂 4/5/6） |
| 4 | `DailyPipeline.fetch_and_analyze_news` 游离对象赋值 | `src/data/pipeline.py:1037` | 写（**无效**） | — |
| 5 | `NewsRepo.mark_analyzed` | `src/data/storage/repositories.py:356` | 写 | ❌ **零调用者**（`grep -rn "mark_analyzed"` 只回定义处） |
| 6 | `_build_weekly_news_summary` | `src/agent/memory.py:1529` | **读**（`SELECT COUNT(*) ... WHERE publish_time>=?`） | ✅ **进**（周报文本 → LLM 上下文）**但只 COUNT，不看 `is_analyzed`** |
| 7 | `NewsRepo.get_recent` | `src/data/storage/repositories.py:333` | **读**（按 `publish_time`） | ✅ 进（被 8/9 消费） |
| 8 | `compute_sentiment_from_db` | `src/analysis/sentiment.py:130` | 读 | ✅ **进**：`news_score` → `compute_composite_sentiment` → `orchestrator._stage_analyze`（`src/agent/orchestrator.py:805`）→ THINK 阶段 |
| 9 | `get_recent_news` / `search_news` | `src/agent/tools/news_query.py:57,70` | 读 | ✅ 进（LLM 工具面） |
| 10 | 仪表盘/CLI 最新 30 条 | `src/web_server.py:2950` / `src/cli/app.py:263` | 读（`ORDER BY id DESC LIMIT 30`） | ⚠ 展示面 |
| 11 | `NewsRepo.search` | `src/data/storage/repositories.py:363` | 读（title/content LIKE） | 同上（工具面） |
| 12 | `NewsRepo.add_article` | `src/data/storage/repositories.py:344` | 写 | ❌ 零调用者 |

**别名位置（⛔ 只 grep 表名会漏的部分）**：`__tablename__="news_articles"`（`models.py:379`）·
ORM 类 `NewsArticle`（全部命中如上）· 关系 `NewsArticle.sentiment`（`models.py:398`）·
`NewsSentiment.article_id`（`models.py:413`）。所有 ORM 别名命中都落在上表 12 行内。

**新闻 → 交易的真实通路存在，但⛔不经过本表**（这条最容易被误判，逐条核过）：
- `NewsEventGate.collect_intraday_events`（`src/agent/news_event_gate.py:56`）**现场抓** sina/eastmoney_fast
  （`:67`），**不读 `news_articles`**；该文件内唯一的 `sqlite3.connect`（`:229`）在 `_map_event_to_stocks`，只查股票活跃度。
- `policy_position.get_policy_multiplier`（`src/data/policy_position.py:181`）**现场抓**（`:81`），落 `observation_policy_events`。
- 重放引擎 `src/replay/`：`reconcile.py:6` 自述「**stub 掉**实时资金流/控盘/黑名单/**新闻**」⇒ 新闻不在重放决策里。

### Q2 `is_analyzed=0` 的消费者 ⇒ **否**

```
$ grep -ri "is_analyzed" .            # 全类型、无 head、无 --include
→ 读取点（非写入、非定义、非文档）：0 处
```
唯一的 SQL 读取（`memory.py:1529`）逐字：`"SELECT COUNT(*) FROM news_articles WHERE publish_time>=?"`
⇒ **不看该列**。且 `src/cli/news_commands.py` 的 `news analyze` 子命令是**空壳**——
它自己逐字写着「This would normally query the DB for **unanalyzed** articles」，然后只打印
「Use finagent news scrape to get fresh articles」⇒ **那个「待分析队列」从来没被实现过**。

⇒ **你让新行写进去，不会让任何东西开始处理它们**（是/否 = **否**，读过代码）。

### Q3 值 `0` 对不对

`models.py:395` 声明逐字：`is_analyzed: Mapped[int] = mapped_column(Integer, default=0, comment="Whether sentiment analysis is done")`
`repositories.py:356-360` 逐字：`def mark_analyzed(...): """Mark an article as analyzed."""` → `article.is_analyzed = 1`
`pipeline.py:991` 逐字（新行落库 dict）：`"is_analyzed": False`

⇒ **书面约定 = `0`=未分析 / `1`=已分析，`0` 是「新采集新闻」的正确值**（按声明语义）。
⚠ **但活库实证这个约定已经不成立**（见下）。

### Q4 行数与分布（`mode=ro`）

```
total 2711
is_analyzed dist [(0, 972), (1, 1739)]      # NULL = 0
news_sentiments count 2711 ；orphan 0 ；is_analyzed=1 但无 sentiment 行 = 0   # 严格 1:1
analyzed=0 但**有** sentiment 行 = 972      # ⚠ 关键
crawl_time IS NULL = 2711 / 2711            # 全部未填（与 docs/replay-engine.md:64 一致）
last rows: id 2711 'sina' publish_time 2026-09-24 18:33:07 is_analyzed=0
distinct source: sina, eastmoney
```

**⇒ 若全表 `is_analyzed=0` ⇒ 从来没人标过 —— 事实不是这样**：是 **972=0 / 1739=1 的混合**，
且 **972 行「标 0 却已有情感分析结果」** ⇒ **该列不代表「待分析」**。
按日切分把根因钉死了：

```
2026-09-02..2026-09-10 : 全部 is_analyzed=1
2026-09-11..2026-09-24 : 全部 is_analyzed=0   （972 行；09-10 另有 1 行 0）
```
与 `pipeline.py:984` 注释自述的「09-11 实锤 → 改批量落库」**同日分界**。
⇒ 这不是「新行还没轮到分析」，是 **09-11 起该列再未被写入过**。

### Q5 谁在跑这个脚本 —— **未找到入口**（≥2 条通路）

- **通路 A（全任务枚举，非只看名字）**：
  `powershell -NoProfile -Command "Get-ScheduledTask | ForEach-Object { \$_.TaskName+' :: '+\$_.State+' :: '+((\$_.Actions|%{\$_.Execute+' '+\$_.Arguments}) -join ' | ') }"`
  → 42 个任务全量输出中，**没有任何任务的 Action 指向 `backfill_task.bat`**。
  名字相近的 `FinAgent_BackfillIdle` 跑的是 **`backfill_idle.py`**（`register_backfill_idle_task.ps1:14`），不是它。
- **通路 B（全仓搜调用者，无 `head` 截断）**：
  `grep -rn "backfill_task" . | grep -v '\.git/'`
  → 命中全是**文档/技能/日志**（`.claude/skills/data-pipeline.md:95,122`、`docs/backlog-master-*.md`、
  `docs/evidence-20260919-stale-tables.md:221`、`logs/*`），**零个启动器**；
  `watchdog.bat / auto_run.bat / evening_collect.bat / weekend_task.bat / backup_task.bat` 内 **grep "backfill" 只回 1 行注释**（`evening_collect.bat:9`，与它无关）。
- **旁证（非判据，作为时序线索）**：`backfill_log.txt` mtime = **2026-08-13 12:00:02**，`tail` 末尾停在
  「Scraping complete after_dedup=60」，**没有 `=== Done ===` 行** ⇒ 自 08-13 起没再落过一行日志。

⇒ **结论 = 「未找到入口」**（未写成「不存在」；两条通路均已走完、均无命中）。
⚠ 而其自身 docstring 声称「Run daily at 08:30 via Windows Task Scheduler」——
**这句与实测冲突**，与 backlog `#120`「名实不符」同源（且 backlog `#120` 至今「开」）。

### Q6 一句话判

**修复安全（无连锁、不是半个修复）**，理由 = Q2 零消费者 + 该脚本无人跑。
但**它修的不是「这张表的数据通路」，而是「唯一不写这张表的写者」**；
把 `is_analyzed` 真正弄坏的是 `src/data/pipeline.py:1037`（游离对象赋值），**未修**。
⇒ **最小改法（两选一，都不在你的修复范围内）**：
① 在 `pipeline.py:1016` `article.id = article_id` **之前**把该对象 `self.news_repo.session.add(article)`
   （或直接在 `:988-992` 的 dict 里于分析后 `UPDATE ... SET is_analyzed=1`）；
② 或者——鉴于**零消费者**——**把这个列降级为「未维护、勿依赖」并写进记忆**，
   避免下一个人再花一轮去「修 `is_analyzed`」。

---

## §2 四处核查

### ① 工件自身声明的规矩（**读在动手之前**）

`backfill_money_standalone.py` 文件头 docstring **逐字**（`:1-3`）：
```
"""Standalone backfill: Eastmoney northbound + Sina margin/dragontiger.
Run daily at 08:30 via Windows Task Scheduler or manually.
"""
```
⚠ 两处自述与实测不符，**但我没有据此下「缺陷」断言**（`#120` 已登记）：
(a) 「Run daily at 08:30 via Windows Task Scheduler」= **未落地**（§1-Q5）；
(b) 名字/首行只说 northbound + margin/dragontiger，实际还做 **news** 与 **market_data**（`#120` 的「名实不符」）。

`NewsArticle` 建表处自身注释（`src/data/storage/models.py:395`）：`comment="Whether sentiment analysis is done"`。
`NewsSentiment` 同族（`models.py:421`）：`analyzed_at ... comment="Analysis time"` —— **全表 2,711 行该列也未核**（未核清单）。

### ② 设计文档

- **账本 `#160`（`docs/backlog-master-20260917.md:2745`）逐字**（节选，与本次修复相关部分）：
  「**新闻/消息学习链路价值评估（用户 09-18 定调）** —— 用户原话：『消息具有实时性、真实性，还有其谜一样的分析报告，
  **FinAgent 从中学习价值偏低，基本都是污染**，还不如直接丢给互联网的 LLM』…(c) 结论倾向
  『**降级为只读参考，不喂学习层**』——但**须先证伪「无价值」**」。
  ⇒ **与本修复不冲突**：`#160` 管的是「要不要让新闻进学习层」，本修复管的是「裸 INSERT 少点名一列」。
  ⛔ 但**它给本次定了一个方向性约束**：在 `#160` 未裁决前，**不该为新闻新增任何「喂学习层」的接线**——
  而本次修复只是让数据落库、未接线，**符合该约束**。
- `docs/handoff-20260925/DIGEST/S05.md:101` 逐字：「`news_articles` 的**唯一消费者** = `src/agent/memory.py:1529`
  一句 `SELECT COUNT(*) ... WHERE publish_time>=?` [实测]」⇒ **我独立复核成立**（§1-Q1 通路 A/B），
  且补一条：那个 COUNT 是**按 `publish_time` 过滤、不看 `is_analyzed`**。
- `docs/replay-engine.md:59,64` 逐字：「新闻 | `market_data.db.news_articles` | ❌ 当前最弱一环」·
  「**`crawl_time` 列存在但全 NULL**」⇒ 与实测一致（2,711/2,711 NULL）。
- `docs/db-inventory.md:41,834-847`：记 `news_articles` **2,224 行 / 11 列 / `is_analyzed` NOT NULL ✓**
  ⇒ **快照已腐烂**（现 2,711 行）——属「旧快照冒充当前值」那一族，非缺陷。
- `docs/handoff-20260925/DIGEST/CENSUS-SCHEMA-DRIFT.md:133,138-141,188`：P1 记录与双向夹逼证据，
  与 `47f82bf` 的 diff **一致**；`:214` 自述覆盖边界「37 张活表无任何声明…由 to_sql/ORM 建」。

### ③ 记忆库

`grep -rln "news_articles\|is_analyzed\|新闻" ~/.claude/projects/C--Users-<USER>/memory/` → 25 个文件；
逐条 grep `news_articles|is_analyzed` 后**只有 1 个文件真命中**：

- `finagent-macro-gold-blindspot.md:15`：「**察觉 = 新闻层抓到**: news_articles(sina) 09-11 晚 23 条命中…」
  ⇒ 这只是「当时的新闻有这些内容」的证据，**不构成读取者**。
- `finagent-news-event-gate.md`：新闻→交易**确实有通路**，但逐字是
  「**盘中实时新闻采**…新增 `src/agent/news_event_gate.py` 的 `NewsEventGate`…每 180s **采**一次实时新闻」
  ⇒ **现场抓取，不经 `news_articles`**（我已在 §1-Q1 核过该文件无表读取）。
- `finagent-news-position-fork.md`：`policy_position.get_policy_multiplier` 也是**现场刮**新浪+东财快讯，
  `record-only`，**不读本表**。
- ⚠ 记忆索引只列了部分文件（`MEMORY-FULL-INDEX.md` + 本项目未列入索引的多数）⇒ 我用的是
  `grep -rln` 直扫目录（未依赖索引），符合「先 ls 出该域文件名再信 grep」。

### ④ 引用

本文所有引用均为 **`符号名（文件:行）`**；行号只作附注。已按「引用需符号名」要求逐条核到源码。

---

## §3 未核清单（⛔ 不得读成「通过」）

1. **`news_sentiments.analyzed_at` 是否被填** —— 未量（2,711 行该列分布未查）。
2. **`is_analyzed=1` 的 1,739 行里，`2026-09-02..09-10` 的 209 行出自哪条代码路径** ——
   我只用**日期分界**证明了「09-11 起不再写 1」，**没有**逐行追到当时的旧版代码（旧版已被 `47f82bf` 之前的历史覆盖，我未做 `git show` 溯源）。
3. **`pipeline.py:1037` 游离对象的结论，是「读码 + 日期分界」双重证据，但未做运行期实证**
   （即：没有在真库上跑一次 `fetch_and_analyze_news` 观察该行是否真的不落库）。
   此处若要求「实测」，需一次写生产库的运行 ⇒ **超出只读授权，未做**。
4. **`docs/handoff-20260925/DIGEST/CENSUS-SCHEMA-DRIFT.md:225` 那条 `PRAGMA table_info` 命令** —— 我没有复跑原文，我用的是 `sqlite_master` 的 `CREATE TABLE` 全文（更强，含 NOT NULL）。
5. **是否有非本仓（外部）进程读该库该列** —— 未核（不在本仓可核范围）。
6. **`web_server` 进程内的 `TradingScheduler` 是否另有新闻相关日程** —— 我只核了 `NewsEventGate` 不读表；
   scheduler 侧未逐条审计。

---

## §4 我认为你判断错的地方

1. ⛔ **「`news_articles` 只有 1 个生产 INSERT 点」被证伪**（`CENSUS-SCHEMA-DRIFT.md:177` 的「通路 A/B 同为 1」）。
   **第二条写者就在 `src/data/pipeline.py:993`**（SQLAlchemy core insert，ORM 生成 SQL ⇒ 正则/AST 两类探针
   结构上都够不着它，这也是该普查自述的覆盖边界 `:214`）。
   **硬证据**（不是我推的）：`web_server.stdout.2026-09-21.log` 里逐字有那条 ORM 发出的
   `INSERT INTO news_articles (source, title, content, summary, url, publish_time, category, tags_json, is_analyzed) VALUES (...) ON CONFLICT (source, url) DO NOTHING`
   —— 9 列、**点名 `is_analyzed` 且值为 `False`**。
   ⇒ **后果**：若按「唯一写者 = backfill」推进，会得出「新闻表无人写」的错误结论（实际 2,711 行、最新 09-24）。
2. ⛔ **「补 `is_analyzed=0` 就算修好了这个列」不成立** —— `0` 只是「不违约」，
   活库该列**自 09-11 起对所有新行恒为 `0`**（972 行已分析却标 0）。
   ⇒ 我把口径改为：这是**让写入不再被静默丢弃**的修复（**成立、安全**），
   **不是**「让 `is_analyzed` 恢复语义」的修复（**不成立**）。
3. ⚠ **修复引入的唯一真实「行为变化」不是队列，是三处计数/展示面**（此前不存在这些行故无从体现）：
   `_build_weekly_news_summary`（`memory.py:1529`）的「新闻N条」会**开始把未分析行计入**；
   `get_recent_news`/`search_news`（`news_query.py:57,70`）会向 LLM 返回 `sentiment_score=None`、
   `content=NULL`、`category` 恒 `"market"` 的行；仪表盘最新 30 条会出现它们。
   ⛔ **但因为该脚本「未找到入口」（§1-Q5），今天这三处变化都是 0 效应** ——
   一旦有人补上 08:30 的计划任务，上述三处才会开始变化。
   ⚠ 另：新行会**首次打破**「article↔sentiment 严格 1:1」这个当前 100% 成立的不变量
   （2,711/2,711、orphan 0）——我核过两个消费者都有 `if a.sentiment` 守卫
   （`sentiment.py:135`、`news_query.py:72`）⇒ **不会崩**，但该不变量会静默失效。
4. ✅ **你说对的地方**（不是全盘否定）：`cursor.rowcount` 作判据、
   `OR IGNORE` 遇 NOT NULL 静默跳过、`stored>0` 才打 ✅ —— 我在 `scripts/_verify_news_insert_p1.py`
   的双向夹逼里复核过，逻辑成立；该脚本用 `mode=ro` 取活库 DDL 建内存 fixture 也是本仓正确姿势。
