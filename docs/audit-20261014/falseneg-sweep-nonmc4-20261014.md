# 假阴性补扫 —— 【非 MC-4 / 非因子域】的记忆层否定结论（2026-10-14）

> 任务：对未被 MC-4/factor 扫描覆盖的「负/批评记忆」逐件做指令①复查 ——
> 「它是不是漏了某个维度/因素 ⇒ 本应成立却判败？」
> **硬约束**：只读（库 `mode=ro`）· ⛔ 不改 src/闸/账本 · ⛔ 不写生产库 · ⛔ 期货不做。

---

## 0. 结论（一句话）

**本批 0 条新假阴性**（「本应活却被判死」）；**且该域的主要部分【早已被覆盖】** ——
`docs/audit-20261011/falseneg-audit-20261011.md` §33/§36/§38–§49 已用【文件名负判决名册】做过同一件事，
§49 结论 = **机械闭合 · 0 新假阴性**；§60–§63 / §69–§76 又补了快照后正文层。
本批的**唯一增量** = 把口径从「文件名」换成「全文标记」后，证明**候选集从 26 膨胀到 140，其中 ~121 条根本不是否定判决**
（准则 29：候选集 ≠ 计数），剩 ~19 条判决型逐条读判 ⇒ **全部已核·非假阴性**，发现 **1 条口径过强（同 §46(3) 族，⛔ 不是假阴性）**。

---

## 1. 重叠报告（准则：先查已有覆盖 ⇒ 命中即报告）

| 既有覆盖 | 位置 | 它做了什么 | 与本批的关系 |
|---|---|---|---|
| §33 域闭合 | `falseneg-audit-20261011.md:1055-1084` | 枚举记忆域 500 件（标题命中否定标记 **168**），triage 出唯一成体系的非 MC-4 否定审计线 = `overfalsification-review` | ⭐ **就是本批要做的域** |
| §36 D1–D6 | `:1122-1149` | 该工程 6 个坐实缺陷逐个查代码落地 | 同上 |
| §38–§47 名册批次 | `:1188-1659` | 9+4+5+4+5+3 条**非因子/因子域**负判决逐条过四问闸（含 `crocodile-zero-buy-rootcause`/`daban-buy-end`/`st-gate-dead`/`event-driven-dead`/`llm-event-reader-dead`/`grid-structural-rejection`/`ml-no-alpha-conclusion` 等**非因子**项） | ⭐ **非 MC-4 否定判决已抽过** |
| §42 名册普查 | `:1412-1450` | 负判决候选（名含 `dead/falsif/-no-/zero/fail/never`）**34 条** × audit 引用痕迹 | 用**文件名**口径 |
| §49 机械闭合 | `:1703-1728` | 机械复跑名册 ⇒ **名册口径闭合 · 0 新假阴性** | ⭐ **该口径已闭合** |
| §45 总账 | `:1536-1566` | 「假阴性【密度】低，真问题是**覆盖机制自己骗自己**」 | 与本批同结论 |

⇒ **结论：本批要求的域，其【否定判决】子集已被 §38–§49 系统性覆盖并闭合。**

---

## 2. 分母（一手，非抽样）

- 记忆库 `~/.claude/projects/C--Users-<USER>/memory/*.md` = **515** 件。
- 全文含标记 `推翻|翻转|证伪|订正|被否|判败|虚假|伪|FAIL|失败` = **346** 件（复用 lead 的粗口径约 333，差值来自 `-i`/`伪` 匹配面）。
- 再去掉全文含 `MC-4|蒸馏|distill|mc4|factor|因子` 的 **267** 件 ⇒ **候选 140 件**（≈ lead 的 133）。
- 其中被任一 falseneg/audit 件**具名引用**过的 = **18** ⇒ **未具名 122**。

---

## 3. 逐条判（判决型 ~19 条：**全部已核·非假阴性**）

口径：`已核·非假阴性·判据 = X`。判据一律是**读该记忆自己的 `description`/首节 + 其 in-cell 订正块**（准则 19）。

| 记忆 | 它否定了什么 | 已核·非假阴性 · 判据 |
|---|---|---|
| `finagent-grid-backtester` | 网格 α / 「ETF 未回补 2016」 | **自带两条 in-cell 订正**：`⚠ 2026-10-02 订正`（熊市 α 量级 9~24pp 是「虚设 50% 敞口」造成）+ `⚠ 2026-09-29 订正`（ETF 现已覆盖 2016-01-04 起，251,975 行）· **判决不变** |
| `finagent-crocodile-execution-quality` | 执行质量/滑点 | **自带 in-cell 订正**：`⚠08-30 纠正: 账面 +1.73% 系幽灵单伪造，真实 −28%` |
| `finagent-concept-board-chameleon` | 「全量硬拉不可行」 | **自带 in-cell 订正**：`「全量硬拉不可行」被修正: …需容忍 ~11h 节流慢爬即可跑完`；且 375/375 已收口 |
| `finagent-sentiment-extreme` | 亢奋顶反向（做空） | 自陈边界：`事后选阈值+n=20 小样本=in-sample 优化, 不可直接当结论`；「不输」定位明确 |
| `finagent-cb-low-price-bond-floor` | 转债双低「不投全量」 | 三个 confound **逐个拆完**（重叠窗口 t 18.98→4.33 · 凸性 · 债底封底）；真墙（历史溢价率）**逐字具名** |
| `finagent-learning-architecture` | 「记录系统 ≠ 学习系统」 | 分阶段（阶段0 已落地）+ 逐条列断线；结论有落地对照 |
| `finagent-revenue-source-map` | L3 结构套利「全被四堵墙挡住」 | 四墙**逐项机制化**（数据墙/账户墙/规模墙/牌照墙）；余项（futures 传感器 + ETF 采集）**保留在跑** |
| `finagent-regime-dependence-verdict` | 「A 股无 robust 高稳」 | 量化：`0/96 组合同时达 回撤<15% 且 年化≥8%` + 铁律 + 判据（结构性 vs regime 顺风） |
| `finagent-four-charges-resolution` | 四指控重审 | ③已修（止损死区）；④**逐字标「诚实负面, 不接」**（t=−1.61 不显著）并注明「宽度唯一 edge 在极端」 |
| `finagent-execution-rule-backtester` | 「卖点延迟」杠杆 | **自证伪**：`[B] 卖点延迟 = 脆弱(证伪)… top5 卖单=92% 的钱, 中位≈0` ⇒ 主动放弃 |
| `finagent-portfolio-mix-sim` | 混合组合被纯防御支配 | 反面尺度翻转已做（top50 = 行业动量 β 非选股 α）+ 诚实标注（decile 代理对 analyst 不利仍成立） |
| `finagent-spof-critique-20260829` | 外部「单点故障」批评 | 4 缺陷 3 个已修 + 1 个**查为死代码**（`_safe_mode_reductions_done` 只增不读）；真闸门已持久化 |
| `finagent-ml-critique-verified-20260829` | ML 架构批评 | 4/5 引用为真 + **纠偏批评漏了本仓历史**（GBDT 已试败）；已落地唯一新动作 |
| `finagent-breadth-panic-fix` | 「3 日宽度崩塌」 | **自证伪**：`3日崩塌<-0.25: 610 事件, 后 20 日≈基线 → 证伪`；只留 up_ratio<0.15 边际 |
| `finagent-observability-gap` | 「查不出 bug」根因=只查存活性 | 四黑区逐条列 + 证据链（`pre_gate_signals` 建表当天掉 4 个 bug）；**是发现非判决** |
| `finagent-chase-filter-live-audit` | 「6 道闸 0 触发」 | 推翻两轮「断言非测量」；给出 PIT 双向表 + 修正代码注释 3→58 |
| `finagent-stale-tables-0919` | 三张停更表 | 三张**性质各异**逐张定性；③ northbound 是**伪缺口**（主动纠「缺口」） |
| `finagent-tick-path-unbounded-network` | tick 无界网络 | 四处已修 + **逐字标「不能据此说 tick 路径干净」**（自设边界） |
| `finagent-anticrawl` | Firecrawl 等不适合 | 是**工具选型结论**（reference），非对象判决；正解方向自带 |

⇒ **19/19 = 已核·非假阴性。** 与 §45「假阴性密度低」同向。

---

## 4. 唯一候选 —— **口径过强**（⛔ 不是「本应活却被判死」）

**对象**：`memory/finagent-5-strategies-data-triage.md`（09-04）逐字：
> ①②③ = **schema 墙（数据不存在，回补救不了）**；④⑤ = depth 墙

- **漏掉的维度**：把【本地表空】这一**代理量**（准则 16）升格成【数据不存在】这一**源级断言** ——
  ⛔ 未按其**同项目自己的规矩**（`finagent-concept-board-chameleon` 的「**源空间穷举**后负面结论才闭合」）枚举源空间。
- **反证（一手）**：同域记忆 `finagent-cb-low-price-bond-floor`（**09-03，早一天**）已用**新浪** `bond_zh_hs_cov_daily`（127s/只）
  实测了 30 只转债 ⇒ ①的【低价半】**源存在**，本地 `bonds/bond_daily` 只是空表。
- **判据（可复跑）**：
```
python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print([ (t,c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]) for t in ['bonds','bond_daily','stock_daily','index_daily']])"
# 实测 ⇒ bonds 0 · bond_daily 0 · stock_daily 12,791,198 · index_daily 53,920
```
- **阳性对照（准则 10）**：`stock_daily`/`index_daily` 在同一连接、同一语句下**非空** ⇒ 仪器没坏，
  「0」是**真空**而非「表名错/连接坏/字段错」⇒ 该 0 有实物（同 §37 的「0 ≠ 空满足」做法）。
- **⚠ 但它【不是假阴性】**：①双低需【低溢价半】，而低溢价的历史源**确有墙**（cb 记忆逐字「免费接口只给当前快照」）
  ⇒ 判「双低策略不可做」**成立**；过强的只是**措辞/域**（「数据不存在」）。⇒ 归类 = **口径过强**，与 §46(3)
  `industry-prosperity-dead`（把 1 对推广成「域」）**同族**。
- ⚠ **未核**：③期权「无任何期权表」是否也有可得源 —— 我**没测** A 股 ETF 期权历史源，⛔ 不据其下结论（准则 08）。

---

## 5. 判不了 / 未做（准则 08，⛔ 不把「判不了」写成结论）

| 项 | 状态 | 缺什么 |
|---|---|---|
| `work-style-*` **55 条** | ⛔ **未按指令①判** | 它们是【行为准则】非【对象判决】；指令①的「漏维度」问法对准则 = 「该准则是否从单一事故过度概括」= **另一个任务**。⚠ **口径歧义点，请 lead 裁**（lead 原话把「批评教训」列入指令①，但本任务消息只写「否定/订正结论」） |
| `env-* / reference` **7 条** | ⛔ 未核现状 | 是环境事实（如 `env-google-blocked-cn`）非判决；**可能过期**——但「过期」≠「假阴性」 |
| `finagent-*` 的 **bug-fix/landing 记录 ~50 条** | ⛔ 非本类 | 标记词（`失败/订正/伪`）出现在「修 bug 根因」语境，⛔ 不是对某对象的否定判决（准则 29） |
| `finagent-tqsdk-untapped-apis` / `tqsdk-source` | ⛔ 未逐条读 | 属「未用端点」类（与已裁决的 `mairui-unused-endpoints` 同族） |

---

## 6. 判据（整节可复跑）

```
cd ~/.claude/projects/C--Users-<USER>/memory/
ls -1 *.md | wc -l                                                       # 515
grep -ilE "推翻|翻转|证伪|订正|被否|判败|虚假|伪|FAIL|失败" *.md | wc -l   # 346
grep -ilE "MC-4|蒸馏|distill|mc4|factor|因子" *.md | wc -l                # 267
# 差集（内容级反筛）= 140 候选；其中被 falseneg-*/falseneg-audit 具名引用 = 18 ⇒ 未具名 122
# 判决型 ~19 条的读判依据 = 各记忆自己的 description + in-cell ⚠订正 块（见 §3 表）
```

⚠ 边界（准则 08/29）：本节域 = **名字或全文含标记词**的记忆。
⛔ 它判不了「一个**全文不含任何标记词**的否定判决记忆」—— 那种只能靠**权威源枚举**（如 §58 的 DB `factor_registry`）。
