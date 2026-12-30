# 分片报告：factor-audit

> 队：session-36378bd5
> 描述：Audit factor domain status
> 分身文件：`agent-afactor-audit-48ff0ef227785f4a.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

All items measured. Here are the requested sections.

---

## 补答：A10 那处更正，责任在谁 —— 原文对勘

**两边都错，但错法不同。** 我逐字引两处原文：

**① 总账 A10 行**（`docs/backlog-master-20260917.md:157`，逐字）：
```
| **A10** | **`_row_of` 无 survived 分支** —— 存活候选会被写成 `rejected@gen:unknown`
（**已实测可达**：`factor_generator.py:489` 两支都调 `_audit`）| 用户裁决 | ⏳ **待裁**
（推荐 **B 响亮失败**；页 `docs/decision-row-of-survived.md`）|
```
⇒ 总账的错误是 **「混捆 + 证据误挂」**：它把 `_row_of`（在 `migrate_357_bridge.py`）与 `factor_generator.py:489` 塞进**同一个括号**当「可达性证据」。它**没有明说** `_row_of` 在那个文件里，但那个括号的语法作用就是给前半句提供出处 ⇒ 读者必然读成同一个文件。**且该证据本身也不成立**（见下）。

**② 你的 brief** 逐字：
> ⭐ **`A10` 的 `_row_of` 无 survived 分支**：现在还是这样吗？**读 `src/agent/factor_generator.py` 的 `_row_of` / `_audit`**（总账说 `:489` 两支都调 `_audit`）⇒ **现测那两行的行号与逻辑**。

⇒ brief 的错误是 **「把混捆升格成明确断言」**：总账只是把两者并列，brief 直接指令去 `factor_generator.py` 读 `_row_of`。**这一句会把人钉在错文件上**（我若不换通路复核，就会在 27KB 的文件里找一个不存在的函数）。

**归属判定**：源头在总账（混捆），**加重在你的 brief（明确文件归属）**。判据：`grep -rn "_row_of" --include=*.py .` → 全仓仅 `scripts/migrate_357_bridge.py:92,142`（[我实测]）。

**③ 顺带纠总账那句证据本身**：「`factor_generator.py:489` 两支都调 `_audit`」**实测为假**：
- `:489` 现测 = 落在 `future_function` 拒绝块里的 `self._audit(rec)`，**不是「两支」**；
- survived 分支实测在 `:519`（`rec["status"]="survived"` + `:521 _save_survived`），rejected 分支在其后；**两支在 `:527` 汇合后只调一次 `_audit(rec)`**；
- 且 `_audit` 本体实测 = `factor_generator.py:370-372`，**只做 `f.write(json.dumps(rec))`，不读也不改 `status`** ⇒ 「存活候选被写成 rejected」的机制**根本不在 `_audit` 里**，在 `_row_of` 的 `f"rejected@gen:{stage}"` 字面量。
- **风险**：照总账这句去修的人，会去改 `factor_generator.py` 的 `_audit`（**改错文件、且改不动**），放过真正该改的 `migrate_357_bridge.py:92`。

---

## §2（续）—— 未收口且可立即做（R3）

⚠ 先把话说明白：**你列的那 8 项里，只有 A28 属 R3；其余 7 项我已逐一核过，都不是 R3**。逐条给判据，⛔ 我不为凑数造动作。

### ✅ R3-1 **A28 —— 可关闭**（我上一轮已经把它唯一的未定分叉关了）
- 分叉「或日志被 23:50 的 `LogArchive` 归档」**实测不可能**：`archive_logs.py:15` 正则逐字 `^web_server\.stdout\.(\d{4}-\d{2}-\d{2})\.log$`，只匹配 web_server stdout；`backfill_10yr.log`（`run_backfill_10yr.bat:5` 声明）不匹配该模式。
- A28 自己的状态列**就写着「可逆无需点头」**，而正文写「处置不依赖它」⇒ **动作 = 把状态列改成 ✅ 关闭（前提已核实：从未跑过 + 不可能被归档）+ 删掉那个分叉句**。
- **代价**：一行。**判据**：改后 `backlog_status.py` 未收口数 **-1**；且 `grep "LogArchive 归档" 总账` 应为 0。

### ✅ R3-2 **N2 决策页的行号整体漂了 48~65 行**（新发现，我实测）
`docs/decision-coverage-floor-20260919.md` 是**用户要读来做决定的那一页**，它引的 4 个行号**现在指向完全不相干的内容**：

| 页面写的 | 现在那一行实际是 | 目标内容实际在 |
|---|---|---|
| `:89` 「`COVERAGE_SPARSE_MIN = 0.05` 的唯一入口」 | `# reverify_split_0.7._caliber_key() 自述…`（注释） | **`:137`** |
| `:939` | `"""多闸门单判决…`（`_verdict` docstring） | **`:1004`** |
| `:945-952` | 闸门清单第 4/6 条 | **`:1010-1017`** |
| `:947` 「0.03 后备值应同步复核」 | 闸门清单第 6 条 | **`:1012`** |

- **动作**：把那 4 处行号改成 `:137` / `:1004` / `:1010-1017` / `:1012`。
- **代价**：4 个数字。**判据**：改后逐个 `sed -n "${ln}p"` 应命中 `COVERAGE_SPARSE_MIN` / `narrow_note` / `0.03 <= cov`。
- ⚠ **这条比你列的任何一条都更该先做**：它是**呈交用户裁决的门面**，行号错 ⇒ 用户按页去核会看到不相干的代码，**大概率判成「这页是编的」**。

### ✅ R3-3 **A16 状态列 + desync 检测器的单向盲区**（我上一轮已报，此处只补判据）
- A16 状态列**已被正文挤走**（`backlog_status.py` 打出 `[OUTCOME_NO_COU]`，抓的是正文里的词）⇒ 与 **A63** 同族**结构损坏**。
- `scripts/backlog_status.py:147 _body_done_ids` 的状态判据实测**只抓「状态列说『开』」**；A16 是「🚧 部分完成」而正文「✅✅ 已修」⇒ **整类隐形**（总账自报不一致 3 条 `#109/#111/#113`，**A16 是它看不见的第 4 条**，准则 18 单向守卫）。
- **动作**：① 修 A16 那行的表格结构 + 状态列改已收口；② `_body_done_ids` 判据从「`开`」放宽到「非终态」（`开|部分完成|进行中`）。
- **判据（准则 10，双向）**：拿 A16 当**已知坏样本**喂改后的检测器 ⇒ **必须红**；拿 `#109` 复核不得转绿。

### ✅ R3-4 **总账 `docs/_digest/` 指针陈旧 16 处**（我上一轮已报，判据补全）
- `grep -c "docs/_digest/" docs/backlog-master-20260917.md` = **16**；实际路径 = `~/.claude/projects/C--Users-<USER>/digest-20260923/`（**18 个文件全在**，我逐个 `ls` 验过 6 份关键报告）。
- **动作**：总账加一行路径说明。**代价**：一行。**判据**：`grep -c` 后 16 处均能顺着说明找到实体文件。

---

### ⛔ 你列的其余 7 项——**逐条给「为什么不是 R3」**（附实测）

| 项 | 为什么不是 R3 | 实测 |
|---|---|---|
| **A13** | 补 4 个因子进 `FACTORS` = **改全局多重检验口径**（`DSR_N_TRIALS`），且 `docs/decisions-pending-20260919.md:115` 已裁「**做**，但必须单独立项」⇒ **要你点头才动**。⚠ 我实测：`len(FACTORS)=44`、`DSR_N_TRIALS=44`、`tests/test_dsr_trial_count.py` **10 passed** ⇒ 「改它会漂移」现在**有闸拦**，但**补因子本身**仍是裁决 | `import` 实测 + `pytest -q` |
| **A9** | 两个候选方案都是**口径选择**（合并 or 统一），无技术优劣之分 ⇒ 纯裁决。两个标签**各 0 行**（实测），**不修也不出错**（无下游区分） | SQL COUNT = 0 |
| **A10** | 同上：推荐「B 响亮失败」vs「A」，是**行为选择**（失败 vs 静默）。⚠ 我实测**该路径 0 次实现**（jsonl 11 行全 rejected，DB `rejected@gen:unknown` = 0 行）⇒ **不修也不会出错**，所以更不能自行动手 | `generation_audit.jsonl` 实读 + SQL COUNT |
| **A60 / A61** | 状态列逐字 `⏳ 待裁：A 还是 B` / `⏳ 待裁：①…②…③…④` ⇒ 本身就是裁决项 | 总账 `:232` / `:233` |
| **A62** | 状态列 `⏳ 待办（低优先）`，但正文写明 ④ 那条（`FILLED` 336 笔 vs `fill_price` 129 笔 ⇒ **207 笔「已成交」无成交价**）**值得单独立项** ⇒ 「立项」是裁决。⚠ **但 ④ 那条我认同它是真缺陷**：与 A16「`status:"ok"` 而 0 条」**同族**（状态说填了，数据没有） | 总账 A62 正文逐字 |
| **N2** | 是否把 `COVERAGE_SPARSE_MIN` 5%→3% ⇒ 裁决（影响恰好 1 个对象：`smart_analyst high h=5`） | `docs/decision-coverage-floor-20260919.md` 存在（15852 B） |
| **A57** | 是否按 ⑤ 把 v5 判决改三值 + 单位改观测数 ⇒ 裁决；⚠ 且正文自标「**MinTRL 的输入端循环仍未解**」 | 总账 `:191` |

---

## §3 需用户裁决（一句话 + 选项）

| 项 | 要裁什么 | 选项 | 成本/影响 |
|---|---|---|---|
| **A9** | `factor_hypotheses.status` 里 schema 失败的标签口径 | ① **并存**：写入侧 `@res:schema`（我方知道）、迁移侧 `@legacy`（我方推断）— team-lead 推荐；② **统一为 `@res:schema`**，`@legacy` 只留真·未知 | 纯标签。**实测两标签各 0 行**，下游无区分 ⇒ **改与不改都不出错** |
| **A10** | `_row_of` 遇到 `status="survived"` 时怎么办 | **A** 补 survived 分支（新增第 5 个标签）；**B** 响亮失败（`raise`，team-lead 推荐）；**C** 维持现状写 `rejected@gen:unknown` | ⚠ **实测 0 次实现**（无存活候选走到过）⇒ 这是**给未来装的闸**。推荐 B 的理由：现状会把「通过」写成「拒绝」，**静默且方向相反** |
| **A13** | 竞赛池 4 因子（`v_bm_ttm`/`sp_ratio_ttm`/`ev_to_ebitda_lyr`/`book_to_market_ratio_lf`）补不补进 `FACTORS` | **补**（`decisions-pending-20260919.md:115` 已倾向「做」，须单独立项）/ **不补** | 补 ⇒ `44→48`，须同步 `DSR_N_TRIALS`（现 **44**，有 test 锁）；收益 = 本地对竞赛池从**零覆盖**变成有覆盖。⚠ **命名要一并定**：总账写 `v_bm_ttm…`，证据文档实测写 `sp_ratio_ttm…`，**两套名字在代码里都搜不到** |
| **N2** | `COVERAGE_SPARSE_MIN` 5% → 3% | **降到 3%** / **维持 5%** | 只影响 **1 个对象**（`smart_analyst high h=5`，实测覆盖 3.0818%，离 3% 差 0.082pp）⇒ `FAIL`→`NARROW`。⚠ 机制已在（`:1012` 告警），**不降也看得见**，只是仍判 FAIL |
| **A57** | v5 判决是否改**三值** + 单位改**观测数** | 改 / 不改 | 现状「不显著 ⇒ 拒绝」是二值；本项目自己的预注册脚本判的是「**未定**」（`prereg_flow_chase_correction.py` 逐字「只记录不判定」）⇒ **改 = 与自己的预注册对齐**。⚠ 附带未解：MinTRL 输入端循环 |
| **A60** | 知识窗门禁口径 | **A**（+「空窗期只约束 LLM 因子」）/ **B** | 门禁要的 `C_upper` 已钉住 = **2026-09-10** |
| **A61** | D5 执行层 4 项 | ① `P_max` 改成本项目量级 **or** 标注「在现资金量级下不约束」② η 用上界 + 标「不可点识别」③ D5 产出改三值 ④ `paper_broker.py:81` 与 D5 差 100 倍是否对齐 | ⚠ ④ 有前置：正文自曝 `paper_broker._get_impact_cost` **可能是死代码** ⇒ **先确认它跑不跑** |
| **A62** | ④ 是否单独立项（`FILLED` 336 vs `fill_price` 129 ⇒ 207 笔无成交价） | 立 / 不立 | 低优先，但**与 A16 同族**（状态说填了、数据没有） |
| **⏰ PandaAI 算力** | 今天这 **10 点**要不要花 | 花 / 不花 | ⚠ **到期 2026-09-24 23:59:59**（今天）。队列**已有 5 条候选**（`config/panda_hypothesis_queue.jsonl`，09-24 12:13 写入）。脚本 `panda_credit_daily.py` **默认只巡检不花钱**（`--spend` 才花）⇒ **不点头 = 今天作废**。且 cron `e09d2707`（20:43）**默认调用不带 `--spend`** |

---

## §4 live 状态实测

### 4.1 `factor_registry` 表 —— COUNT（⛔ 不是读文档）
`<EXCLUDED_DATA_ROOT>/database/market_data.db` · `sqlite3.connect('file:...?mode=ro', uri=True)` · **2026-09-24 15:2x** [我实测]

| 列 | 结果 |
|---|---|
| **总行数** | **46** |
| **状态列名** | ⚠ **`state`**，不是 `status`（我按 `status` 查报 `no such column: status`） |
| **`state` 分布** | **`dead` 28 · `untested` 11 · `observing` 5 · `wired` 2 · `live` 0** |
| **`updated_at`** | ⚠ **全表 = `2026-09-20T00:16:19`**（`MIN`=`MAX`）⇒ **单次批量写、已冻结 4 天** |
| **表注释枚举** | `sqlite_master` 逐字 `-- live/observing/wired/dead` ⇒ ⚠ **`untested` 不在注释里**（代码 `factor_registry.py:56` 有，09-19 新增）⇒ 注释与代码不同步 |

### 4.2 `factor_graveyard` —— 挡多少条 + BUY/SELL 对称性
[我实测] `SELECT gate, COUNT(*) FROM gate_rejections GROUP BY gate`（同库，只读）

| gate | 条数 |
|---|---|
| **`factor_graveyard`** | **3,084** |
| `t1_no_position` | 378 |
| `chase_tail_filter` | 80 |
| `ST` | 21 |
| `board_lot` | 9 |
| `chase_filter` | 3 |
| `t1_qty` | 1 |
| `min_trade_value_shrink` | 1 |
| `circuit_breaker` | 1 |
| **全表** | **3,578** |

- 按 `reason` 拆：`已证伪因子[anomaly]` **2035** + `[momentum]` **993** + `[chart_math]` **56** = **3084** ✔（自洽）
- **BUY/SELL 仍不对称 —— 是【设计】，不是缺陷**：`src/agent/factor_graveyard.py:12-13` 逐字「**只挡 `direction == "BUY"`。SELL(降敞口)**永远放行** —— 卖不需要 edge, 符合「不输」**」。`block_dead_buys()` 在 `:74`，`DEAD_BUY_SOURCES` 在 `:44`（6 个源：momentum / anomaly / chart_math / ml_minute / ml_daily / ml_model）。
- ⚠ `FACTOR_GRAVEYARD_RECORD_ONLY = False`（`factor_graveyard.py:38`）⇒ **已真挡，非 observe-only**
- ⚠ **记忆里的「2899 条」已过时** → 现 **3084**（+185）

### 4.3 `FACTORS` 里各 `direction` —— ⚠ **零对象：`FACTORS` 里【没有】`direction` 键**
[我实测] 遍历 44 个条目：键集合**齐一**，全部 = `('available_since','compute','description','inputs','params','unit')` —— **无 `direction`**。所以「FACTORS 里各 direction」在本仓**不存在这个对象**（⛔ 不是「全是 high」，也不是「0 个」）。

**真·单一事实源 = `src/agent/factor_library.py:1041 FACTOR_DIRECTION`**（`:1067` 的 `factor_direction()` docstring 逐字「因子规范方向(**单一事实源**)」）：

| 量 | 实测值 |
|---|---|
| `len(FACTORS)` | **44** |
| `len(FACTOR_DIRECTION)` | **44** ✔ 齐 |
| **`high`** | **28** |
| **`low`** | **16** |
| `check_direction_complete()`（缺登记） | **0 个 → `[]`** ✔ |
| `factor_direction()` 兜底后分布 | 同上（28/16）⇒ **无因子靠兜底** |

显式 `low` 的 16 个：`accrual_proxy, analyst_rating, asset_growth, debt_to_asset, equity_growth, gap, holder_change, idio_skewness, idio_vol, max_ret_20, pb, pcf_ncf, pe_ttm, ps_ttm, size, turnover_zscore`

⚠ **交叉核对**（另一套 keyspace，别混）：`factor_hypotheses.direction`（落库侧，来源 = `migrate_357_bridge.py:92 _row_of` 的 `DIRECTION_INFER.get(name,"high")` 推断）实测 = **`high` 12 / `low` 5 / NULL 0**（合计 17 = 该表总行数 ✔）。⚠ 该表方向**是推断的**，脚本头 `:35-36` 逐字「direction 从 rationale 语义**推断**（…**非实测**）」⇒ **两张表的方向不是同一口径**（`FACTOR_DIRECTION` = 人工登记；`DIRECTION_INFER` = 从文案猜）。

### 4.4 `docs/factor-environment-map.json` —— mtime + 消费者 [我实测]

| 项 | 实测值 |
|---|---|
| **mtime** | **2026-09-11 15:31:06.616119** ⇒ 距今 **13.0 天**（⛔ 总账/你的 brief 写「8 天」，已过时） |
| **size** | 178,931 B |
| **生产者** | `src/agent/factor_env_map.py:38 JSON_PATH = "docs/factor-environment-map.json"`；`:39` 同时产 `.md`（`docs/factor-environment-map.md`，mtime **09-11 20:23**） |
| **唯一曾被执行的入口** | `scripts/_run_envmap_detached.bat:3` → `-m src.agent.factor_env_map run`；其日志 `scripts/_envmap_run.log` mtime = **09-11 15:31**（与 JSON 同刻）⇒ **只跑过一次，之后再没跑** |
| **消费者 = 0** | ✅ **坐实**：① `panel` 子命令（`:524 elif cmd == "panel"`，注释 `:18` 自称「面板回归(读 JSON 缓存)」）**全仓零调用方**（`grep` 只命中它自己的 docstring + 那个分支）；② `src/agent/scheduler.py` / `src/web_server.py` **零命中**；③ `src/agent/shift_audit.py:61,63` 只是把它列为**枚举项**（泄露审计的消费方清单），**不读数据** |
| ⇒ 判定 | N5 **成立且加重**（8 天 → **13 天**），且「元模式第 3 次复发」的定性我认同 |

---

## §5 未核清单（「未核」+ 卡点）

1. **[未核]** 各 **h=60 因子各自的实际 `n`**。我用 **n=2554**（唯一可得的实测观测，来自 `scripts/_combo_pbo.json` 的 dt_inst_net h=20）**外推**到 h=60。卡点：要拿每个因子的 `excess_net` 长度必须**跑回测**（重且写缓存），我未跑 ⇒ **泄漏的机制 [我实测]，每个实例的 n [我推断]**。
2. **[未核]** `smart_analyst high h=5` **此刻**的覆盖率是否仍是 **3.0818%**。卡点：未跑回测；该数字是 `docs/decision-coverage-floor-20260919.md` 引的 **09-16/17 落盘**值。
3. **[未核]** A57 / A58 / A60 / A61 / A62 正文**结论本身**。我只确认了它们引用的 6 份报告**文件实体存在**（`digest-20260923/`，逐个 `ls -la` 验过），**未逐条复核其论断**。
4. **[未核]** PandaAI **平台侧** 56 因子的当前状态（脚本头自称「56 个因子已全部跑过（均 08-31）」）。卡点：需调 `pandaai-cli`（**涉用户账号凭据**，我按只读约束未调）；只读本地 `logs/panda_credit_daily.log` + `config/panda_hypothesis_queue.jsonl`。
5. **[未核]** `~/.claude/settings.json` 的 SessionStart 钩子（N6）。超出分片范围。
6. **[未核]** `.git/index` 出现在我的 `grep -rln factor_graveyard .` 命中里（二进制文件命中）—— 未追究，**不影响任何结论**。
7. **[未核]** `docs/backlog-master-20260917.md` 工作树有未提交修改（`git status` 显示 **M**），我读的是**工作树版本**；**未**与 HEAD 版本 diff ⇒ 我引的行号（如 `:157` A10）**以工作树为准**。

---

## §6 我认为总账或你判错的地方（全部附实测）

| # | 谁 | 错在哪 | 实测 |
|---|---|---|---|
| 1 | **你（brief）** | 「读 `src/agent/factor_generator.py` 的 `_row_of`」——**明确文件归属错** | 全仓 `_row_of` 仅 `migrate_357_bridge.py:92,142` |
| 2 | 总账 A10 | 把 `_row_of` 与 `factor_generator.py:489` **混捆当可达性证据**；且该证据**本身为假**（`:489` 不是「两支」；两支在 `:527` 汇合；`_audit` 不改 status） | 见开头「补答」段 |
| 3 | 总账 A13 + 你 | 「33 项里只有 size」⇒ 实测 **44** | `import` 实测 |
| 4 | 总账 N5 + 你 | 「停更 **8** 天」⇒ 实测 **13.0 天** | `os.stat` |
| 5 | 你的 brief | 「记忆说 **50 算力 09-25 01:31** 到期」⇒ 实测 **10** 点 / **09-24 23:59:59** | `logs/panda_credit_daily.log` 唯一那行 |
| 6 | 你的 brief | 「`factor_registry` 表**各状态（live/wired/untested/rejected）**各多少」—— ⚠ 枚举里 **`rejected` 不是 `factor_registry` 的态**（它的态是 `live/observing/wired/dead/untested`）；`rejected*` 是 **`factor_hypotheses`** 的态。⚠ 且列名是 **`state`** | 两表 schema 实测 |
| 7 | 你的 brief | 「`docs/factor-environment-map.json` **零消费者**」—— ✅ **这条你对了**，我独立复核**坐实**（panel 子命令零调用方） | 见 §4.4 |
| 8 | **[我推断]** | `CronList` 返回 `No scheduled jobs` **不能**推出「panda cron 没挂」——它注册在**用户级** store（我 grep 到 `id=e09d2707, cron="43 20 * * *", recurring=true`），项目级 store 文件**不存在** | 用户级 `~/.claude/scheduled_tasks.json` grep |
| 9 | **[我实测]** | `docs/_digest/` **在盘上不存在**，但 **⛔ 别读成「报告丢了」**：18 个文件在 `~/.claude/projects/C--Users-<USER>/digest-20260923/`；总账 **16 处**指针仍写旧路径 | 5 条通路复核 |
| 10 | **[我推断]** | 总账 A10 的 `survived` 语义**同名两义**（总账未提）：`factor_generator.py:519` = 「回测 PASS/NARROW（自动）」；`factor_researcher.py:659` 逐字 = 「**survived = 人审通过**(枚举正式名)」⇒ 这使 A10「缺分支」**升格为「跨 keyspace 同名两义」** | 两处源码逐字 |

---

### 分桶小计（本次补报后）

| 桶 | 条数 | 明细 |
|---|---|---|
| 已收口 / 前提不成立 | **4** | A28 分叉 · A9「均 0 行」 · A55「h=20 泄漏」 · A16 状态列 |
| **未收口且可立即做（R3）** | **4** | A55（传 `embargo=h`） · N5 · A16 状态列 + desync 检测器 · 总账 `_digest` 16 处指针 · **➕ N2 决策页 4 处行号漂移** |
| 需用户裁决 | **8 + 1** | A9 · A10 · A13 · N2 · A57 · A60 · A61 · A62 · **⏰PandaAI 算力（今日 23:59:59）** |
| 已失效但状态列未收口 | **5** | A55 · A13 · N5 · A16 · A28（分叉） |

**报「0 / 不存在」的四类点名**：`rejected@res:schema`/`@legacy`/`@gen:unknown` **各 0 行** = **测过没有** · jsonl survived 0/11 = **零对象** · `factor_env_map panel` 调用方 0 = **零对象** · `factor_registry.live` 0/46 = **零对象**（预留态）· `FACTORS[*]["direction"]` = **零对象（键不存在）** · `docs/_digest/` 不存在 = **测过没有**（判定为「已搬走」）· `run_backfill_10yr.bat` 从未跑 = **测过没有**。
