# Lane A · 第三轮（2026-10-31）—— FN-10 / FN-4 / FN-1·FN-2 / FN-8 / 总账

> 本文件是**新文件**（⛔ 未改 `negverdict-fn-audit-20261031.md`；引用它一律写「见其 §N」）。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9），全部命令带 `-X utf8`。
> 硬约束遵守：⛔ 未写生产库（只 `mode=ro` 读）· ⛔ 未 commit · ⛔ 未碰期货 · ⛔ 未读 `DEEPSEEK_API_KEY` 值 · ⛔ 未起 GPU/回测 · ⛔ 未改运行中脚本 · ⛔ 未写记忆目录。

## 0. 时间线（每个子任务落笔时刻，实测）

| 时刻 | 子任务 | 读数 |
|---|---|---|
| 15:22:32 | 读 40 条 dead note（只读库） | 40 行，逐条打印 |
| 15:22:59 | 三张表 schema | `factor_registry` 5 列（无 horizon）；`factor_interventions` 72 行，7 列（事件日志） |
| 15:23:10 | `backlog_status.py --open` | rc=0 · 581 / 378 已收口 / 71 未收口 / 132 第三态 |
| 15:23:17 | `backlog_open_composition.py` | rc=0 · 83 open = 42 等你 / 31 等条件 / 10 说不清（候选集） |
| 15:24:40 | FN-10 可回填性探针（首跑） | **rc=1**：我自己的机械复核太窄（`turnover_zscore` 无「三档」字样）⇒ 改判据后复跑 rc=0（见 §1.2 的透明记录） |
| 15:25:06 | FN-10 守卫喂靶 | rc=0 · `ALL_FIXTURES_AS_EXPECTED`（8 个夹具） |
| 15:27:04 / 15:27:30 | 账本 A31 / 17 追加 | 各 rc=0，六闸 `31 passed` rc=0（两次） |

---

## 1. FN-10 —— 30~32 张「死刑判决书」没有 horizon：迁移方案 + 预注册（⛔ 零 DB 写）

### 1.1 结论（先给可数的）

- 表里**没有** horizon 列（`PRAGMA table_info(factor_registry)` → `factor/state/since/note/updated_at`）`[实测]`。
- 40 条 dead note **逐条读**（不是正则猜）后：**8 条可从文本无歧义恢复**（全部是**多值** h5/h10/h20）、**9 条只能恢复「判了 3 档」但恢复不了具体档**、**23 条文本里完全没有 horizon 信息** `[实测]`。
- ⚠ 这直接改写了「见 negverdict §13」的 4/30 口径：它的 note 通路口径是「明写『逐 horizon／FAIL×N／三 horizon』」⇒ 4；**它漏掉了 `h5/10/20` + 数值 这种写法** ⇒ 现值是 8 条可全恢复 + 9 条半恢复。**两种口径都对，但⛔ 不可相减**（一个量词是「明写 horizon 字样」，另一个是「能恢复 h 数值」）。

### 1.2 可回填性实测（逐条，可复跑）

脚本：`logs/tmp/_fn10_backfill_probe_20261031.py`（只读 `mode=ro`；退出码 0=断言全过）。

```
[entry] dead_rows=40 R_coded=8 P_coded=9
[result] R(可无歧义恢复)=8  P(只能恢复档数)=9  N(文本无信息)=23
[names][R] analyst_rating,bm_lf,bm_ttm,ev_ebit_lyr,rating_upgrade,ret,revenue_growth,sp_ttm
[names][P] close_pos,pcf_ncf,ps_ttm,rel_ret,ret_vol,sector_ret,turnover_avg,turnover_zscore,vol_ratio
[names][N] block_inst_net,block_premium,fpit_*13,holder_change,moneyflow_surge,net_margin,pb,pe_ttm,profit_growth,roa,roe
[hyp] 有 horizon_days 的 dead=6 {"holder_change":[20],"moneyflow_surge":[10],"rating_upgrade":[10],"rel_ret":[5],"ret_vol":[10],"turnover_zscore":[3,10]}
[union] 文本 ∪ hypothesis（把 hypothesis 当判决 horizon，⚠ 推断）= 19 可恢复；仍无信息 = 21
rc=0 (python311 3.11.9 -X utf8)
```

⭐ **8 条可恢复的全部是多值**（`5,10,20`）⇒ 任何**单值** `judged_horizon` 列都装不下它们；粒度必须至少是「逗号列表 / JSON」或「每 (因子,h) 一行」。

⚠ **透明记录（我自己的量具错）**：首跑 rc=1，因为 P 类的机械复核只认「三档／FAIL×3」等字样，而 `turnover_zscore` 的 note 用「三个 t 值」表达了三档。我改的是**复核式**（接受「≥3 个斜杠分隔数值」），**分类结果未改**，且改由发生在**看到 P=9 之前**的同一轮内。

`[未核]`：`factor_hypotheses.horizon_days` 是**提案期**填的，**不等于**判决时用的 horizon（本仓没有把两者对过的记录）。把它当「可恢复」是**推断**，不是文本事实。

### 1.3 三个落点（+ 一个我建议替代的）—— 代价与风险

| 方案 | 代价 | 风险（关键的一条） | 本轮 |
|---|---|---|---|
| **甲** `factor_registry` 加 `judged_horizon` + `horizon_source` | 1 次 DDL + 40 行 UPDATE + 改 `register()/report()` | ⚠ **一次性资产**：`register()` 不写这一列的话，**下一次新 dead 行仍然是 NULL** ⇒ 列会当场腐烂 | ⛔ 未做（写库需点名） |
| **甲′** `factor_interventions` 加列（lead 的原措辞） | DDL + 40 行 UPDATE | ⛔ **不建议**：该表是**事件日志**（72 行，每行 = 一次状态变更，`state_from/state_to/who/why/created_at`）⇒ 给 40 个「判决」补行等于**伪造历史事件**；且 11 个 `untested` 行根本没有可挂的干预行 ⇒ 「加一列再回填」在结构上不成立 | ⛔ 不做 |
| **乙** sidecar 文件（一次性的 40 行名单） | 0 DB 写 | ⚠ **不在自动通路上** ⇒ 没有查询会撞见它；会腐烂（本仓原话：一条不在自动通路上的规矩＝不存在） | ⛔ 未做（需你点名要不要） |
| **丙** 证据文本 **正则抽取**（读时推导，不存） | 0 DB 写 | ⚠ 实测只能正确恢复 **8/40**，9 条半恢复、23 条空；且 note 会被 `annotate` 改写；⚠ 还有「断言 vs 引用」问题（note 可能**引用**旧结论） | ⛔ 不做（可作回填的**推导工具**，不可当存储） |
| **丁（建议目标）** 新表 `factor_judgments(factor, horizon, verdict, source, created_at)`，append-only | 新表 + 回填（8 条多行 + 9 条 partial 行）+ 消费者接线 | ⚠ 成本最高；但它是唯一**把「事实的最小单位 (因子,h)」写进结构**的方案；且与 `factor_interventions` 同族、不伪造历史 | ⛔ 需你点名 |

**我的推荐**：如果你只批一件 —— 批 **丁的最小版**：先建表 + 只回填**有来源的 8+9 条**，23 条留空（空 = 显式未知）；**甲 单独不要做**（会腐烂的一次性列）。

### 1.4 预注册（阈值与允许值在看到任何写库结果之前固定；⛔ 只有 `stop_when`）

**值的语法**（预注册）：`unrecorded` | `partial:<n>` | 逗号分隔整数（`5,10,20`）。
**可填 concrete 的唯一三种来源**：① note 文本给了完整数值集；② `factor_hypotheses.horizon_days` 且该 hypothesis 的 `status` 证明它就是产生该判决的那次运行；③ 证据文档的 `file:line` 明确写出 h。**其余一律 `unrecorded`（⛔ 用「默认口径 = h5」这种跨件推断填数）**。

**判据（守卫 G，见 §1.5 的现场）**
- G1：每个 dead 行非空且语法合法；
- G2：非 `unrecorded` 必须有可解析来源（`note` 回读校验数字逐个出现 / `partial` 校验档数线索 / `path:line` 校验文件与行存在且含 horizon 线索）；
- G3：覆盖闭合（concrete+partial+unrecorded == dead 行数）；
- G4（**过松方向的闸**）：迁移期 `concrete ≥ 8` 且 `concrete+partial ≥ 17` —— 否则「全部填 unrecorded」会让 G1–G3 全绿；
- G5：dead 行数 = 0 时报红（「没跑」≠「通过」）。

**stop_when（只此三条）**
1. 若 8 个夹具「已知坏必红 / 正确迁移必绿」全部符合 **且** 在一份**数据库副本**上 G1–G5 全绿 ⇒ **停**（这时才允许向你要写库授权）；
2. 若副本上的计数与基线（8 / 9 / 23 / 40）**不一致且没有新增来源行** ⇒ **停**并报告，⛔ 不许调阈值迁就；
3. 若你**不批**任何写库 ⇒ 停在「丙（推导工具）+ 本文档的显式未知清单」，⛔ 不把 sidecar 说成已解决。
⛔ **不写 `done_when`**：这是「把未知显式化」的优化类任务，没有「完成」，只有停止。

### 1.5 守卫喂靶现场（已知坏样本必须红 —— 贴的是那次运行）

脚本：`logs/tmp/_fn10_guard_demo_20261031.py`（全程 `:memory:` SQLite；生产库只 `mode=ro` 取 40 条 note 当夹具素材）。

```
[entry] copied dead notes from prod(ro) = 40
[OK] F0 空表                          red=True  checks=['G5']
[OK] F1 现状：judged_horizon 全 NULL   red=True  checks=['G1','G3','G4'] n_fails=43
[OK] F2 过松：40 行全填 unrecorded     red=True  checks=['G4'] n_fails=2
[OK] F3 正确迁移：8 concrete + 9 partial + 23 unrecorded  red=False checks=[] n_fails=0
[OK] F4 猜数：ret 填 60（note 里没有 60）  red=True checks=['G2']
[OK] F5 假来源：bm_lf → nope.md:1（文件不存在） red=True checks=['G2']
[OK] F6 非法值：bm_ttm='five'          red=True  checks=['G1','G3','G4']
[OK] F7 无来源：close_pos partial:3 但 source 空  red=True checks=['G2']
[verdict] ALL_FIXTURES_AS_EXPECTED
rc=0 (python311 3.11.9 -X utf8)
```

⭐ 关键：**F2 是「放松方向」的对照** —— 把 40 行全填 `unrecorded` 会让 G1/G2/G3 全绿，只有 G4 红。没有 G4 的话，这条守卫**每一秒都看起来在工作**。

### 1.6 本节怎么算我错

1. 若 `factor_hypotheses.horizon_days` 真的**就是**判决 horizon（有对账表/同一 trial 的 `metrics` 里带 h）⇒ 我的「19 可恢复 / 21 无信息」低估，应改为 40 中 19 可恢复（仍不是全部）。
2. 若 8 条「h5/10/20」的 note 是**二手引用**（例如从别处抄的模板）而不是那次判决的实际档位 ⇒ R=8 会高估。我**没有**逐条去证据文档对 8 条的 h 列表，只做了文本一致性核对 ⇒ 这半边标 `[未核]`。
3. 若 G4 的两条地板（8 / 17）在**未来**合法变动（例如某因子复活）⇒ 它会假红。它是**迁移期**判据，⛔ 不能当常驻断言；常驻的只能是 G1/G2/G3/G5。
4. 若把本节读成「30 个因子被判错了」⇒ 红线。本节只说「30+ 张判决书在 h 维度不可复核」，⛔ 没说它们错。

---

## 2. FN-4 —— 16 个被沙箱机械杀的因子名：只读复核 + 排队（⛔ 未起跑）

### 2.1 结论

- 16/16 **都不是「因子无 alpha」** —— 它们死在 `sandbox_runtime`（沙箱没跑完）`[实测，来自 generation_audit.jsonl 75 行/57 名]`。
- **没有一条需要新 GPU 臂**：沙箱子进程是纯 Python/pandas（`src/agent/factor_generator.py:101-137` 的 `_RUNNER`，已 `read_parquet` + `compute` + 扰动重算，无 torch/CUDA）`[实测，读码]`。真正的门是**内存与 120s 超时**（`TIMEOUT_S=120`，`:39`）。
- 成本下限：**每名 1 次沙箱重跑（≤120 s）+ 1 次标准回测**；3 名需要单次 4.35–4.68 GiB 的分配。**本轮 ⛔ 不起跑**（R1 在跑 + 内存受限）。

### 2.2 逐名表（16 名 / 17 行；`reject_stage` 与 `reject_reason` 逐字读自 audit）

| # | 因子名 | 被杀环节（子因） | 不新建 GPU 臂的路 | 成本 |
|---:|---|---|---|---|
| 1 | `analyst_target_revision_20` | sandbox_runtime · pyarrow `table_to_blocks` | 改读路径后重跑同一份已存代码 | 1 沙箱 + 1 回测 |
| 2 | `cash_roe` | sandbox_runtime · `Dataset.to_table` | 同上 | 同上 |
| 3 | `earnings_acceleration` | sandbox_runtime · 超时 >120s | 分块/列裁剪后重跑 | 1 沙箱（可能需 >120s） |
| 4 | `fundamental_acceleration` | sandbox_runtime · `Dataset.to_table` | 改读路径 | 同上 |
| 5 | `high_52w_proximity` | sandbox_runtime · `Dataset.to_table` | 改读路径 | 同上 |
| 6 | `institutional_block_accumulation` | sandbox_runtime · 超时 | 分块/列裁剪 | 1 沙箱 |
| 7 | `intraday_info_ratio_20` | sandbox_runtime · `table_to_blocks` | 改读路径 | 同上 |
| 8 | `net_cash_to_market_cap` | sandbox_runtime · `table_to_blocks` | 改读路径 | 同上 |
| 9 | `net_debt_to_equity` | sandbox_runtime · 超时 | 分块/列裁剪 | 1 沙箱 |
| 10 | `ocf_yield` | sandbox_runtime · pandas apply · **内存 4.35 GiB** | 分块/降 dtype | 1 沙箱（需 4.35 GiB 峰值） |
| 11 | `operating_leverage_surprise` | sandbox_runtime · `table_to_blocks` | 改读路径 | 1 沙箱 |
| 12 | `overnight_momentum` | sandbox_runtime · `Dataset.to_table`（10-21）+ 超时（10-29） | 改读路径 + 分块 | 1 沙箱 |
| 13 | `profit_elasticity` | sandbox_runtime · **内存 4.35 GiB** | 分块/降 dtype | 1 沙箱（4.35 GiB） |
| 14 | `super_large_persistence` | sandbox_runtime · `Dataset.to_table` | 改读路径 | 1 沙箱 |
| 15 | `target_price_revision_momentum` | sandbox_runtime · **内存 4.68/4.35 GiB** | 分块/降 dtype | 1 沙箱（4.68 GiB） |
| 16 | `vol_price_corr` | sandbox_runtime · `Dataset.to_table` | 改读路径 | 1 沙箱 |

**分母说明**：10 名出现过 pyarrow 读路径错误；4 名超时（`overnight_momentum` **两种都出现过**）；3 名内存。⇒ 10+4+3 = 17 行，名字去重 16。`[实测]`

**共同前提**：`df.parquet` 实测 **1,023 MB**；`_RUNNER` 先整表 `read_parquet`、再 `df.copy()` 做扰动 ⇒ 基础占用就是 ~2×1 GB，LLM 代码再来一个 (52 × 11,234,363) float64 = 4.35 GiB 就爆。`[实测文件大小 + 逐字 reject_reason]`

### 2.3 排队表（⛔ 本轮一条都不起跑）

| 优先级 | 批次 | 内容 | 前置 |
|---:|---|---|---|
| P1 | 读路径修复 | 改 runner 的 parquet 读取（列裁剪/`pq.read_table` 替代 dataset 路径） | 需先证明「同一份 `df.parquet` 上用旧路径复现、用新路径通过」（喂靶） |
| P2 | 10 名重跑 | pyarrow 组的 10 名 | P1 + R1 结束（内存窗口） |
| P3 | 4 名超时 | 分块/列裁剪 | P1 |
| P4 | 3 名内存 | 降 dtype/分块，峰值 ≤ 可用内存 | R1 结束 + 内存 ≥ 6 GB |

### 2.4 本节怎么算我错

1. 若沙箱的 `pd.read_parquet` 失败不是**读路径**而是**那个 parquet 文件本身损坏/超大** ⇒ 「改读路径」救不了，得改 `_write_parquet` 的分片。我**没有**在同一个文件上复现过 —— 这半边 `[未核]`。
2. 若 16 名里有名字**同时**被静态闸（future/schema）杀过、只是 audit 最后一行记的是 sandbox_runtime ⇒ 我的「只被沙箱杀」会高估。审计件 §4 FN-4 说 20 名中 16 名「只被沙箱杀过」，我**没有**重算这个「只」。
3. 若把「沙箱通过」当成「有 alpha」⇒ 错。沙箱通过只到 `validate_contract`/`futurecheck`，**alpha 判决要另跑回测**（本表成本列已把回测算进去）。

---

## 3. FN-1 / FN-2 —— 选样尺子错：新判据预注册（**设计，⛔ 不跑回测**）

### 3.1 病根（读码，转述自审计件 §4 并指向源码）

- `src/agent/factor_backtester.py:1658-1660`：`rk = g["f"].rank(pct=True, method="first")` ⇒ 并列时按**行序**破平；而 `:584` 的 SQL 是 `ORDER BY code,date` ⇒ 行序 = **代码序**。
- 后果（审计件 §4 实测，转述）：`rating_upgrade` 每日 `f=0` 占比 96.6%–99.8%；`analyst_rating` 底十分位 100% 取最小值、篮子 = 代码最小的 ~450 只。
- `:821-822` `fillna(0)` 是**已声明语义**（「无事件=0」），但它让「覆盖闸量非 NaN 占比」（`:1654-1657`）**量不到事件稀疏性**。

### 3.2 新判据（双向：过紧与过松都红）

**S1 选样有效性（过松方向：不许在退化选样上出判决）**
- 对每个 (date, factor)：`D = 当日宇宙内 distinct 的值数 / 非空行数`；同时算**被选中一档的众数值占比** `M`。
- 预注册阈值：`D < 0.10`（连续因子）或 `M > 0.50` ⇒ 该日选样**无效**；若无效日占比 > 20% ⇒ 该因子的 verdict 记 **UNJUDGED**（⛔ 不是 dead）。

**S2 顺序不变性（过松的第二种形状：破平依赖代码序）**
- 把当日 `code` 用固定种子**置换**（或在同一数据上倒序），重算选择集；要求**选中的值集合逐元素相同**。
- 若不同 ⇒ 破平实现不合格（`method="first"` 会红）⇒ 该因子记 UNJUDGED，直到破平改成 `hash(code,date)` 的确定性函数。

**S3 事件因子稀疏性（防止 S1/S2 把事件因子误判成「无效」）**
- 对「无事件=0」的因子：另报 `事件日占比` 与 `日均事件数`；当日事件数 < 50 或事件日占比 < 1% ⇒ 走**事件研究**口径（纯净集 + 日期对齐），⛔ 不走横截面十分位。

**双向的负控（必须同时满足）**
- 已知坏：`method="first"` + 并列因子 ⇒ S2 必须红（这是把它喂进去的夹具）。
- 已知好：**唯一值合成因子** + 代码置换 ⇒ S1/S2 必须绿。若它红 ⇒ 闸**过紧**，同样不合格。

### 3.3 stop_when（⛔ 不写 `done_when`）

1. 两个夹具（坏必红 / 好必绿）在**同一份数据**上跑出预期，且把结果贴出来 ⇒ 停（这时判据才算成立）；
2. 若实现 S2 需要重建 5.4 GB 面板而当前内存不够 ⇒ **停**并报告「需要一次内存窗口」，⛔ 不许用抽样冒充全量；
3. 若 `rating_upgrade` / `analyst_rating` 在新尺子下落到 **UNJUDGED** ⇒ **停**（⛔ 不自动重跑回测；重跑要有单独授权与预注册）。

### 3.4 本节怎么算我错

1. 若 `method="first"` 的并列破平在 pandas 里其实按**原 index 顺序**（而面板 index 不是代码序）⇒ S2 的「置换 code」不触发 ⇒ 我会误判为绿。**必须先证明 index == code 序**（`reset_index` 后核对）。
2. 若把 `D < 0.10` 当成通用阈值 ⇒ 对**离散二元因子**（如事件=0/1）它恒红，会把整类事件因子打成 UNJUDGED；所以 S3 与 S1 的**适用域**必须先分类（这是本设计里最容易出错的一处，标 `[未核]` 直到分类器落地）。
3. 若把「UNJUDGED」读成「因子活」⇒ 红线；它只表示**这次判决不作数**。

---

## 4. FN-8 —— `falsified-registry` 表头 vs 正文：复算订正

### 4.1 复算（自己数，⛔ 不转述）

- 命令：`python311 -X utf8` 内联脚本，按 `## 1/2/3` 栏内表格行首 `A/B/C + 数字` 计数，rc=0。
- 读数：A 栏**物理 41 行**，其中 `A34` 已被划改为 `~~A34~~ → **C18**` ⇒ **活条目 40**；B 栏 **27**；C 栏 **18**（含 C18）；合计 **40+27+18 = 85** = 表头总数。
- ⇒ **错的是表头**（旧值 41/27/17），正文 40/27/18 是对的。

### 4.2 改处（before / after）

```
- > **入库条目**: **85 条** —— A 真死 41 · B 有条件活 27 · C 证据不足 17
+ > **入库条目**: **85 条** —— A 真死 40 · B 有条件活 27 · C 证据不足 18
+ > **2026-10-31 复算订正**: 原值 A41/B27/C17 → 新值 A40/B27/C18。怎么数的: ...（见文件）
```

⚠ 事实说明：**数字那一行在本次会话开始前就已经在工作区被改过**（未提交，`git status` = `M docs/falsified-registry.md`；`git diff` 里可见 41/27/17 → 40/27/18）。本轮**新加的是那行出处**（「2026-10-31 复算订正」），并且我**重新数了一遍**确认 40/27/18 正确。`[实测]`

### 4.3 本节怎么算我错

1. 若 `A34` 的划改行**仍应计入 A 栏**（因为编号保留）⇒ A=41 才是对的。我的判据是「活条目 = 未被划改且未被移走的行」，与「编号总数」不是一个量；本表表头写的是「A 真死」⇒ 活条目口径。
2. 若 C18 是**新增**条目而不是 A34 的移入 ⇒ C 的 18 可能重复计数。我读到的 C18 行首写着「（原 **A34**）」且 A34 行被划掉 ⇒ 是移入，不是新增；但**没有**逐字核对两行的证据文本是否完全同一。

---

## 5. 总账（第三轮）—— 候选集 + 我做了什么 + 需要你点头的

### 5.1 入口读数（⛔ 不用旧快照）

- `backlog_status.py --open`（python311，rc=0）：**581 项 / 已收口 378 / 未收口 71 / 无状态格 132**。
- `backlog_open_composition.py`（rc=0）：**83 open = 42 等你 / 31 等条件 / 10 说不清**（⚠ 候选集，非义务计数）。
- `check_pending.py`（rc=0）：🚧 节 **29 条 = 18/9/2**；**全账本「等你」43 条** —— ⚠ 与 42 是**两个域**（🚧 节 vs 全账本），⛔ 不相减。

### 5.2 我做了什么（不需要用户点头、且本轮约束允许的）

| 项 | 动作 | 读数 / rc |
|---|---|---|
| 账本 `A31`（记忆孤儿） | append 复量：**两个分母都报** —— `MEMORY.md` 单口径 668 文件 / 219 链接 / **孤儿 449**；`MEMORY.md ∪ FULL-INDEX` 口径 **孤儿 1**（`finagent-split-0.7-reverify`） | append rc=0；六闸 `31 passed` rc=0 |
| 账本 `17`（`pre_gate_signals` 哨兵） | append 复量 + **发现闸门被绕过**：字面判据（末个有数据日 10-29 = 701 ≥ 40）判 ✅；但 **2026-10-30 是交易日**（`stock_daily_qfq` 5,985 行、`daily_briefings` 3 条），而 `pre_gate_signals` **整日 0 行**（10-15..10-29 每交易日 118–701 行） | append rc=0；六闸 `31 passed` rc=0；`backlog_status` 前后同为 581/378/71/132 |

⚠ 两条都**只 append，未改首标记**（工具自己打印 `done=False (旧 done=False)`）。`[实测]`

### 5.3 需要你点头的（每条一句可复制的话）

⚠ 先说三个前提：① 片表是**旧人口**（`check_pending` 自报「片里 27 条已终态」「2 条不在任何片：`17`, `A137`」）⇒ 「一次点头裁一片」**裁之前要先刷新片**；② 本轮硬约束下，下面**没有一条**能由我自己执行；③ 我**没有**替你点任何一条。

| 片（一次点头裁一片） | 条数 | 可复制的一句 |
|---|---:|---|
| 批准修复会静默失败、死闸或危险副作用的机制缺陷 | 18 | `批准「机制缺陷」这一片按已列判据逐项落地守卫与修复，并接受相应阻断/告警。` |
| 批准回改、回填或重跑已实测的存量数据污染与不一致 | 12 | `批准「存量数据污染」这一片按已列判据回改/回填/重跑，并建立一致性校验。` |
| 批准把已存在但未接线或未启用的功能接入生产 | 3 | `批准「未接线功能」这一片逐项接线启用并纳入总账。` |
| 批准采纳核验与外部学习结论并落地研究方向 | 12 | `批准「外部学习结论」这一片按清单落地研究方向。` |
| 批准修复运行期失败、空响应与异常终态 | 7 | `批准「运行期失败」这一片修复并补跑受影响任务。` |
| 批准清理孤儿、未消费与未收口遗留项 | 4 | `批准「孤儿/未消费」这一片按清单清理与补齐收口。` |
| 批准给定待定口径、字段、阈值、采购与流程决定 | 5 | `批准「待定口径」这一片逐项给我一个明确选择/数值/采购决定。` |
| 批准执行已授权的运维、同步与数据路修复 | 7 | `批准「运维/数据路」这一片按前置顺序执行。` |

**片外的 2 条（必须单独点名）**
- `17` —— 本轮已把「10-30 整日缺行」写进格；要你点头的是**判据补法**：`批准把 pre_gate_signals 判据改成「最新交易日存在且 ≥40 行」，并据此排查 10-30 缺行原因。`
- `A137` —— 本 lane 的载体（否定结论逐项复核）；`批准 A137 继续按「两批」推进，并把本轮 FN 交付计入第一批的进度。`

**另有 4 条我建议优先裁（不在本轮能力内，且都在等你）**
- `A134` 退市收益回填 —— `批准 A134 等外部退市收益源，不在此前动回测。`
- `95`（1 行 7 项）—— `批准把 95 拆成 7 条独立跟踪（未收口计数 1→7，我接受分母变化）。`
- `U4` / `W45` —— `批准把 U4 与 W45 按「设计如此」收口，并在格里写明依据。`
- **写库授权**：`批准对 factor_registry 的 40 行做 FN-10 的 horizon 回填（8 concrete + 9 partial + 23 unrecorded），或批准只建 factor_judgments 新表。`（⛔ 不批就不做）

### 5.4 本轮**没做**的（照实列）

- ⛔ 没有改任何状态格、没有收口任何条目（`backlog_status` 前后逐字相同）。
- ⛔ 没有写 `<EXCLUDED_DATA_ROOT>/database/*.db`（所有库操作 `mode=ro`）。
- ⛔ 没有起任何沙箱/回测/训练；没有碰 R1 PID 4996、收尾链 PID 17888。
- ⛔ 没有改记忆目录；没有删任何记忆文件。

### 5.5 本节怎么算我错

1. 若「42 等你」里其实有**能自解**的条目（我只是没逐条读 42 个格子）⇒ 我把它写成「需要点头」是**把懒惰写成授权需求**。可让我复核的反例输入：任何一条 42 里的 id，其格内自带「做完判据且已满足」。
2. 若 `check_pending` 的「43」与 composition 的「42」不是两个域而是**同一域的两个版本**（脚本版本不同步）⇒ 5.1 的「不相减」说法要收回，改成「有一个脚本的域定义过期」。
3. 若片表的「27 条已终态」意味着片数量已经**不能代表当前等待项** ⇒ 上表的片名/条数会误导你一次裁掉已收口的东西。⚠ 这正是我**没有**直接改 `slices.json` 的原因（`check_pending` 自己的处方是增量挂、⛔ 不重聚类）。

---

## 6. 附：本轮全部命令与 rc（复跑清单）

| # | 命令（解释器 = Python311 3.11.9） | rc |
|---:|---|---:|
| 1 | `python -X utf8 scripts/backlog_status.py --open` | 0 |
| 2 | `python -X utf8 scripts/backlog_open_composition.py` | 0 |
| 3 | `python -X utf8 scripts/check_pending.py` | 0 |
| 4 | `python -X utf8 logs/tmp/_fn10_backfill_probe_20261031.py`（首跑） | **1**（我的复核式太窄） |
| 5 | 同上（改复核式后） | 0 |
| 6 | `python -X utf8 logs/tmp/_fn10_guard_demo_20261031.py` | 0 · `ALL_FIXTURES_AS_EXPECTED` |
| 7 | `python -X utf8 scripts/_ledger_edit.py append --row "| **A31**" ...` | 0 |
| 8 | `python -m pytest -q`（六道账本闸） | 0 · `31 passed` |
| 9 | `python -X utf8 scripts/_ledger_edit.py append --row "| 17 " ...` | 0 |
| 10 | `python -m pytest -q`（六道账本闸） | 0 · `31 passed` |
| 11 | `python -X utf8 scripts/backlog_status.py --open`（改后） | 0 · 581/378/71/132（未变） |

⚠ 全部解释器均为 `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9）。
