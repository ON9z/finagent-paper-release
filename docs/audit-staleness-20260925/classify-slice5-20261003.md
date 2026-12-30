# 未收口分类 · 分片 5（2026-10-03）

> 口径见 `classify-criteria-20261003.md`（分片开工前冻结）。
> 本片 26 条；只读分片；`一手` = 今日直连生产库 read-only 复核过被指对象。

| id | class | 判据一句话 | 置信 |
|---|---|---|---|
| #207 | CLOSEABLE | 「编时刻」一类做法的修法已落地（`date` 与写入**同一次 Bash 调用**）+ 工具层已有闸（`scripts/anchor_handoff.py:134` 拒 `HH:Mx`/`HH:xx`），格内实测「立案日至今 0 处犯规」⇒ 自查项发现已处置 | 转述 |
| #208 | OPEN | 治「引用过期测量」一类做法，判据是**手工** `git rev-list --count <测量HEAD>..HEAD`=0（无工具闸）；格内逐字「本行不因此关闭」 | 转述 |
| #209 | CLOSEABLE | 违反「文本进 shell ⇒ 先 Write 到 .py」的修法已落地（条件写对的脚本+普查 81 文件仅 1 处），同类已被既有 pre-commit 闸 `test_no_control_bytes_in_tracked_text` 当场拦过 | 转述 |
| #210 | OPEN | 「机制优化」缺总目标判据；本行自测三条做完判据 **0/3 成立**（MECH 31 vs TASK 18，机制自我服务率未降） | 转述 |
| #211 | OPEN | 注入量 ≈135KB 已落地第一层摘要（54,985→18,288 B）；但顾问要的「按片重分」只给 `slices.json`、`--slice` 一步子命令**未做** | 转述 |
| #170 | OPEN | `docs/factor-resurrection-registry.json` 键集/`_note` 语义未定（「种子」=冻结起点 还是 应覆盖全景），属待裁的设计问题 | 转述 |
| K1 | OPEN | `docs/knowledge-gf-quant-sources.md` 读序表 S1–S6 六篇**正文**未逐篇读完（S5/S6 被反爬挡住，须换正当替代源） | 转述 |
| K2 | OPEN | 对照表已出，但本行点名的唯一例外 `sector`（`src/agent/factor_library.py:44` 用 `stocks.industry_sw_l1` **当前快照、无历史 PIT**）处置未定 | 转述 |
| K3 | OPEN | 「滚动优选+众数投票」长样本下增量缩到 +1.82pp、四道闸全不过、PBO 算不出 ⇒ 判据「过 PBO/置换闸」不满足 | 转述 |
| C8 | OPEN | 6 张 `observation_*` 表缺 09-15/09-16 行；卡在「账本 §26.B『已批准』算不算授权」边界问题 ⇒ 待用户 | 转述 |
| W59 | OPEN | `composite_definer.conditions_of` 闸已建但**恒 False**（`CAPACITY_MIN_AMOUNT` 被 `falsified-registry` C13 判错、成本层按 C14 不可用），待重估 | 转述 |
| W9 | CLOSEABLE | `news_articles.is_analyzed` 已核完（一手复现：≥09-11 全 0 = 1569 行、≤09-10 全 1 = 1739 行）；处方=**DROP**（归 `#160`），本行自身无待办 | 一手 |
| W10 | OPEN | `git clean -X` 会删 `.env`（dry-run 334 项）；替代机制（tracked 空壳+`.env.local`）已建，但「移出仓库/存密码管理器」处置归用户 | 转述 |
| W29 | REBUILD | `stock_daily_qfq` **仍静默缺行**（一手：09-29=5959 · 09-30=5961 vs 同日 `stock_daily` 7082/7080）；写者 `scripts/backfill_qfq_daily.py` 按 `ORDER BY code` 中途停 | 一手 |
| W26 | OPEN | 两处残留仍开（运行时哪条 `_post` 腿在 400 · ServerChan 400 的机制）；用户「飞书/Server酱不用管」经本行明记**不构成**收口 | 转述 |
| W38 | OPEN | 「表格行硬换行切断」主项已修+加闸（`tests/test_ledger_cell_counts.py`），但 (a) `总账 L2752-2755` 外溢块**归属锚点未定** | 转述 |
| W41 | OPEN | `A54` 子项 E-1「Step 3.5 口径」(a) LLM名单进池/(b) 旁路加权 二选一 —— 待用户点名（改选股⇒必须上报） | 转述 |
| W42 | OPEN | `A54` 子项 E-2：`#352` 的 29 条字段「取哪几条」—— 待用户点名 | 转述 |
| W45 | OPEN | 「16:25 无 daemon 线程」机制已查明（盘后 `_post_market_active()` 豁免重启），但正面判据**只在交易日可验** ⇒ 到期 2026-10-08 | 转述 |
| W48 | OPEN | `news_sentiments.entities_json` 历史 **1823 行非法 JSON** 未回改（一手：3309 行 / 1486 合法）；回改=写生产库⇒归用户 | 一手 |
| W50 | OPEN | `attrs['source']/['adjust']` 只写不读、且 `stock_daily` 无落点列；写者名单被新发现拉长，需**按新名单重做**穷举 | 转述 |
| W52 | OPEN | 「有界重试→终态 failed」机制**仍未运行**（一手：149 单全 cancelled/filled、`retry_count` 全 0）；⚠前提已变：`retry_count` 列**现已存在**，与格内 09-25「10 库全无」相反 | 一手 |
| W57 | OPEN | `docs/audit-staleness-20260925/P3-CENSUS.json` 的 93 条未核族定位 + 48 条已证伪族改判 + 61 条三分法，判据①②③**均未做** | 转述 |
| W62 | OPEN | 「凭感觉写时刻」的裁决已落（不建闸），但做完判据（脚本面 `generated_at` 字段 + 读面量一次）**未达成** | 转述 |
| W64 | OPEN | 记忆目录 76 个 `.bak-*` **单调累积**，靠 `scripts/lessons_gate.py:109` 精确 glob 挡着；移出命名空间归用户点名 | 转述 |
| W72 | OPEN | `llm-distill` 四条预测：P2 未执行，P1/P3/P4 卡在 `ollama` 不在跑；要跑得二选一（起 ollama / 带花钱的 `--live`）归用户 | 转述 |

## 疑似新立项（账本无独立行）

- **`scripts/memory_index_ruler.py`（SOURCES 行，:`36` 附近）的注释断言「两份 `MEMORY.md` + `MEMORY-INDEX-B.md` **每会话自动加载**的索引」**。一手读到该行；而 #211 的 2026-10-02 订正实测「只有 `MEMORY.md` 真注入，`INDEX-B` 不是」⇒ 这是**同一句错前提的第二份副本**（除 #211 格内引文外，无独立账本行）。建议立项：改注释 + 检查依赖该前提的读取方。—— 置信：注释文本**一手** / 「INDEX-B 不注入」**转述**（来自 #211）。
- ⚠ **另一条是「记录与现实不符」，非新缺陷，故不单列**：W52 格内 09-25 实测「`pending_orders.retry_count` 10 个库全无」，我今日 read-only 查 `<EXCLUDED_DATA_ROOT>/database/market_data.db` 该列**已存在**（16 列含 `retry_count`）⇒ 该断言已过期或本有误，需重判 W52（可能是「列后来被建」⇒ 迁移其实跑过）。

本片 26 条：REBUILD 1 / OPEN 22 / CLOSEABLE 3
