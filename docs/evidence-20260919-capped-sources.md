# 限额源(mairui) 与 限时源(天勤/tqsdk) 未用端点压榨取证

> **生成时刻**: 2026-09-19 12:50:24 (+08)
> **执行者**: `capped-sources` 分身
> **红线遵守**: 全程**只读**(未写库、未 git 写、未动交易路径);**未打印任何 licence/token/密码**(只报键名+长度);
> 长跑回补**只出方案与命令, 未启动**。唯一写入: 本文件 + 4 个探针脚本 `scripts/_probe_*`。
> **探针调用账** (mairui 配额, 逐次带时刻 —— 规矩「报 N 次必附时刻」):
> `12:10:56` 3 次(端点形状) · `12:11:26` 3 次(形状+存盘+历史深度) · `12:14:21` 1 次(600000 长历史)
> · `12:49:54` 4 次(dtgc 单位体检) · `12:50:11` 2 次(zbgc 池规模) = **13 次/500 上限**。
> tqsdk 侧 3 轮探针共 4 次会话, 调用数已计入文末。

---

## 0. 摘要 —— 先说三件会改变结论的事

| # | 事实 | 影响 |
|---|---|---|
| **①** | **在我探针期间(12:25:18), 另一路分身已把 `limitup_pool_mairui` 从 1,281 天补到 1,615 天**（`collected_at` 分组实证: 09-19 该批 334 天 / 22,452 行） | 我原定的「P0 = 补 348 天缺口」**已被执行掉 334 天**, 只剩 **14 天**(2025-05-23→2025-06-12)。本文件的优先级据此重排。 |
| **②** | **「涨停股并集 10,132」是我算错的**（mairui `dm` 带 `sh/sz` 前缀、THS `code` 不带 → 两种格式做集合并集必然虚增近一倍）。去前缀后 **真值 = 5,522** | 竞价端点回补成本从 20.3 天修正为 **11.0 天配额**。见 §1.5 脚注。 |
| **③** | `hsstock/lup/auction/{code}` 的字段语义**部分证实、部分未定** —— `ov`(=开盘集合竞价成交量)与 `bp`(=竞价量/前一日全天量)经 **THS 双源逐位吻合**坐实; `cv`/`fv` **判不了** | 该端点净增量收窄为 **`ov` 一个字段**(`bp` 可由 `ov` 推出) ⇒ 价值从「高」下调到「中, 待立项」。见 §1.4 与 §6.1。 |

---

## 1. 端点 × 价值 × 优先级（每条注明「服务哪个被误杀的因子」）

误杀因子取自 `docs/falsified-registry.md` B 栏 / C 栏, 逐条给编号。

### 1.1 `hslt/ztgc/{date}` —— **已完成, 只剩 14 天**

| 项 | 实测值（2026-09-19 12:50:24） |
|---|---|
| 库内 | `limitup_pool_mairui` **100,350 行 / 1,615 交易日 / 2020-01-02 → 2026-09-18** |
| 字段填充 | `zj`(封单资金) 100% · `zbc`(炸板次数) 100% · `fbt`/`lbt` 100% · `lbc`(连板) 100% |
| 剩缺 | **14 个交易日: 2025-05-23 → 2025-06-12**（连续块） |
| 采集成本 | **14 次调用**（幂等跳过已采） |

**服务对象**
- **C7「炸板次数 break_count 样本墙」**：东财 `limitup_pool_daily` 实测只有 **20 个交易日**（1,217 行 / 2026-08-24→09-18）⇒ C7 原判「不能回测 6 年」**现在可解**。`zbc>0`(封住但打开过) 已有 **47,785 行**；`zbgc`(打开且未封回) 见 §1.3 → 两者合起来是 6 年完整炸板宇宙。
- **B22 打板收益区间 [+0.80%, +5.67%] 视排板能力** / **C6 排板成交率 0 可量化**：`zj` 是「封单厚度」原始量，是 C6 数据墙（东财只留 1 月）的唯一 6 年历史补丁。
- **B2 连板高度 t=+16.78（打板口径）**：`lbc`/`tj` 提供 2020+ 连板序列。

> **诚实标注（「不要为了用配额而用」的自己人检查）**：`grep -rln "limitup_pool_mairui"` 全仓命中 9 个文件, 其中 **8 个是 docs/**（capability-map / data-source-map / db-inventory / decisions-pending / stale-tables / mairui-scheduling-plan / verify-round3）+ `scripts/data_source_registry.py`(登记非调用)。**Python 消费方 = 0**。
> ⇒ 补齐这 14 天是**把数据集补完整**, 不是**立刻产生价值**; 消费者仍是待立项的「打板/排板成交率回测」。仍然值得做: 成本 14 次调用、幂等、且缺口落在 2025-2026（split=0.7 后的 **test 段**）。

### 1.2 `hslt/dtgc/{date}` —— **未用, 含全新维度「跌停封单资金」** ★

| 项 | 实测值 |
|---|---|
| 历史 | **2020-01-02 起**（实测该日 n=1 只: 新宁物流）; 桶深与 ztgc 同族 |
| 字段 | `dm mc p zf cje lt zsz pe hs lbc lbt zj fba zbc` |
| **`zj` = 跌停封单资金** | **全项目无第二个源**（东财/THS/tushare 都没有跌停封单额） |
| 采集成本 | 1,629 交易日 × 1 次 = **1,629 次 ≈ 3.3 天配额** |

**单位/量级体检（不靠猜, 用 zj/lt 比值判，单只票的封单不可能远超其流通市值）**

| 采样日 | n | zj/lt 中位 | zj/lt 最大 |
|---|---|---|---|
| 2020-06-02 | 8 | 0.003 | 0.269 |
| 2021-01-05 | 16 | 0.004 | 0.169 |
| 2023-01-04 | 6 | 0.019 | 0.058 |
| 2025-01-03 | 81 | 0.004 | 0.092 |
| **2020-01-02** | 1 | **8.78** ← 异常 | 8.78 |

⇒ 结论: **2020-2026 数据量级正常, 2020-01-02 是孤例异常日**（zj=297.8亿 / lt=33.9亿 = 878% 流通市值, 物理不可能）。未逐日普查, 用前须按 `zj/lt>1` 过滤。

**服务对象**
- **B6 恐慌反弹成立（买恐慌 > 空亢奋）**：现用口径是「跌停 z>2」这个**价格**代理（跌停后 20 日 +1.33% = 4×基线, n=67）。`dtgc.zj` 给的是**跌停封单厚度**= 恐慌盘深度的**独立条件化变量**（现有口径完全没有）。这是把一个 B 栏活信号从「单变量」升级为「可条件化」的直接材料。
- **B21 反向规避信号家族** 的跌停侧补全。

### 1.3 `hslt/zbgc/{date}` —— **未用, 炸板池（无封单资金）** ★

| 项 | 实测值 |
|---|---|
| 历史 | **2020-01-02 起**（实测 n=22）; 另测 2020-06-02 n=29 · 2023-01-04 n=18 · 2026-09-16 n=11 |
| 字段 | `dm mc p ztp(涨停价) zf cje lt zsz hs zs tj fbt zbc` —— **无 `zj`**、**无 `mc`→有** |
| 关键区分 | ztgc 收的是「**收盘封住**」的票（其中 `zbc>0` = 中途打开过）; zbgc 收的是「**打开且收盘没封回**」的票 → **两个总体互斥, 不冗余** |
| 采集成本 | 1,629 次 ≈ **3.3 天配额** |

**服务对象**
- **C7 炸板次数样本墙**（与 §1.1 的 `zbc` 配对, 构成 6 年炸板宇宙）
- **B21 炸板 +0.39% / 连板炸板 +1.54%（断板反包=抄底）** —— 该结论目前建立在**约 1 个月**的东财样本上; zbgc 给 6 年直接检验。

### 1.4 `hsstock/lup/auction/{code}` —— **未用, 唯一可得的「竞价」历史**（价值中, 待立项）

**实测形状**（2 次调用: 000993 / 600000）

| 股票 | n | 起点 | 末点 |
|---|---|---|---|
| 000993 | 2,954 | 2014-07-08 | 2026-09-18 |
| 600000 | 2,967 | 2014-07-08 | 2026-09-18 |

⇒ **每股 1 次调用 = 该股全历史**（不是按日期翻页）, 成本模型已证实可外推。
⇒ 输入代码 = **纯 6 位无后缀**（`000993`/`600000` 直接可用; 注意与 K 线端点带后缀的铁律相反）。
⇒ 字段 `t / ov / cv / fv / bp`;**零值 310 天全部落在 2014-07-08 → 2018-08-27** ⇒ **2018-08 之前不可用**。

**字段语义 —— 双源逐位比对（决定性证据, 零配额成本）**

与本地已有 `observation_auction`（THS 源, 2026-09-10→09-18, 全市场 34,100 行）对齐:

| 日期 | mairui `ov` | THS `auction_volume` | 一致 |
|---|---|---|---|
| 2026-09-10 | 26060 | 26060.05 | ✅ |
| 2026-09-11 | 57777 | 57776.99 | ✅ |
| 2026-09-14 | 56415 | 56415.00 | ✅ |
| 2026-09-15 | 53546 | 53545.62 | ✅ |
| 2026-09-16 | 51791 | 51791.00 | ✅ |
| 2026-09-17 | 55090 | 55090.16 | ✅ |

| 日期 | mairui `bp` | THS `auction_yesterday_ratio_pct` | 一致 |
|---|---|---|---|
| 2026-09-10 | 8.954465 | 8.9545 | ✅ |
| 2026-09-11 | 10.410589 | 10.4106 | ✅ |
| 2026-09-14 | 11.767565 | 11.7676 | ✅ |
| 2026-09-16 | 3.867488 | 3.8675 | ✅ |
| 2026-09-17 | 5.528416 | 5.5284 | ✅ |

⇒ **`ov` = 开盘集合竞价成交量(手); `bp` = `ov`/前一日全天成交量×100(%)**。独立复核: 09-16 `bp`=3.8675, 09-15 全天量 1,339,138 手 → 51791/1339138×100 = **3.867%** ✅（我最初误用「当日」量做分母, 得不出恒等式; 换成「前一日」即精确成立 —— 留此警示）。
⇒ **`cv` / `fv` 未定**（见 §6.1）。THS 侧无对应列可比; 相关性扫描只给到「cv 与日成交量 corr 0.72」这种弱证据, 不够定字段名。

**净增量诚实核算**: 5 个字段里, `bp` 可由 `ov` 推得, `cv`/`fv` 语义未知 ⇒ **真正确定的净增量 = `ov` 一个字段**（竞价成交量）。
它是不是新的? 我查了最接近的替代: `minute_bars`（16,343,670 行 / 7,233 只 / 2016-04-13 起）**首根是 09:30**, 且 09:30 那根 = 竞价成交 + 开盘首分钟,**两者不可分**。
实测 000993 @ 2026-09-18: minute_bars 09:30 = 7,030,408 股, mairui `ov` = 38,606 手 = 3,860,600 股 ⇒ 差 3,169,808 股（首分钟） ⇒ **不可由 minute_bars 反推**。⇒ `ov` 确为独立增量, 但只是**单字段**。

**服务对象**: B2/B3/B22/B23/C6 的「一字板识别 + 开盘需求量」代理（`fbt=092500` 已能标一字板, `ov` 加的是**厚薄**）。
**采集成本**: 涨停股并集 **5,522** 只 × 1 次 = **5,522 次 ≈ 11.0 天配额**（mnemonic: 全 universe 7,207 → 14.4 天）。

> **建议: 不排 P0/P1。** 理由不是「没价值」, 是**净增量只有一个字段且消费方未立项**（现无任何表/回测读竞价量）。这正是任务书要求的「不要为了用配额而用」。**待「打板/连板回测」立项并把 `ov` 写成明确输入时再排** —— mairui 无到期压力（与天勤不同）, 不必抢。

### 1.5 明确**不排**的端点（附否决理由）

| 端点 | 否决理由 |
|---|---|
| `hsstock/history/transaction/{date}/{code}`（资金流, 2014 起） | **全冗余**。本地 `money_flow_daily` 已 **11,333,498 行 / 2,599 交易日 / 2016-01-04→2026-09-18**, 含 `main_net / super_large / large / medium / small`。且资金流族 **A1 已整族判死**、**B18** 只需「净流出规避」而该列已有。⇒ **0 配额**。 |
| `factor/{momentum,valuation,quality,...}` | **A31** 已闭合「免费公开单因子搜索空间」; 且 A2/A3/A8 把价值/质量/成长三族全判死。⇒ **0 配额**（除非出现一个**现有源算不出**的因子名, 届时再单点验）。 |
| `hsstock/real/five` · `hsrl/zbjy` · `orderflow` | 记忆 `finagent-mairui-source` 已定案: 五档=实时快照无历史; 逐笔仅 2026-08-13 起; orderflow 是**成交流**（涨停封死股全 0）。**分钟级封单存量 = 硬墙**, 本次**未发现任何新证据推翻**。 |
| `hslt/cxgc`（创新高） · `hslt/qsgc`（强势股） | **未探**（省配额）。**无明确消费者**: 动量/轮动维度已由 **A25**（四级粒度穷举全死: 申万L1 −0.101% / L2 −0.106% / 行业内 −1.253% / 地域 −0.036%）、**A10-A13**（量价技术因子 21/21 FAIL）覆盖。⇒ 除非有人指名要, 不排。**若**未来要重测 C1 的「概念/板块维度保留」, `cxgc` 可作备选。 |

---

## 2. mairui 配额分配方案（500 次/天, 实证硬顶）

**硬事实**（记忆 `finagent-mairui-source`, 09-16 精确实证）: 采满 500 次后**第 501 次精确 429**;
响应头 `429 + 无 Retry-After + 无 X-RateLimit-* + Server: openresty`
⇒ **429 = 当日配额耗尽封禁, 不是瞬时限流** ⇒ **停到次日**, 绝不重试。
（旁证: 库内 `collected_at` 分组显示 09-15 用了 500 天额度、09-16 用了 499 —— 与 500 天花板吻合。）

| 阶段 | 内容 | 天配额 | 天数 | 依据 |
|---|---|---|---|---|
| **D1（今天, 余 ~153）** | ① 补齐 ztgc 剩 14 天 ② 机动（建 dtgc/zbgc 采集器时的 3-5 次冒烟） | 14 + ~5 | — | §1.1; 今日已用 ≈347(他路 334 + 我 13) |
| **D2–D7** | `dtgc` 1,629 + `zbgc` 1,629 = **3,258** | 500/天 | **6.5 天** | §1.2 §1.3; 各 2020-01-02 起 |
| **D8 起（待立项）** | `lup/auction` 涨停股并集 5,522（若扩到全 universe 7,207） | 500/天 | 11.0（14.4）天 | §1.4; **须先有消费方** |
| **永不排** | `transaction` · `factor/*` · `cxgc`/`qsgc` · 五档/逐笔/orderflow | 0 | — | §1.5 |

**总额度核算**: 全做完（不含 auction）= 14 + 3,258 = 3,272 次 ≈ **6.6 天**; 含 auction = 8,794 次 ≈ **17.6 天**。
**重要**: mairui **无到期**, 所以**没有「抢」的紧迫性** —— 与天勤形成对照, 配额该省则省。

**调度（仍缺, 见 §7 D1）**: 记忆 `finagent-mairui-source` 的 session cron 已随会话死;
设计文档 `docs/mairui-scheduling-plan.md`(09-17) 给的**方案 A(挂 `src/agent/scheduler.py` 事件 `mairui_ztgc` @18:40 + 进 `_TRADING_DAY_EVENTS`)** **至今未落地**（`scheduler.py` 引用数 = **0**）。
⇒ 建议按该方案实施（它已论证「挂 scheduler 优于 schtasks」: 内置交易日判断 / `_last_status` 可观测 / 幂等）。
另: 采集器**无 PID 锁** —— 今天 12:25 已实际发生「他路回补 + 我的探针」**并发**（不同端点故未冲突, 但同端点会重复烧配额）⇒ 建议补 `_mairui.lock`。

---

## 3. 天勤 / tqsdk —— 到期前（**2026-09-28**, 剩 **9 天**）剩余可抢清单

**存量基线**（实测）: `futures_daily` **88 品种 / 175,116 行**（2016-01-05→2026-09-16）; `futures_minute` **24 品种 / 19,976,355 行**（2016-01-04→2026-09-16）。

### 3.1 ★ P0 — 分钟线补齐（**已被 futures-cup 分身发现, 我补精确范围**）

`scripts/_pull_all_futures_minute.log` **mtime = 2026-09-17 15:28:15**, 距 09-19 12:50 已 **45.4 小时未推进** ⇒ 进程**已死**（用「日志 mtime 是否推进」判活, 非 tasklist —— 记忆 `env-tasklist-unreliable`）。
（发现权归属: `docs/evidence-20260919-futures-cup.md` ③(c)/T3 **先于我**报出; 下面是我补的精确定量。）

**我补的定量（`futures_daily` 88 品种 − `futures_minute` 24 品种）**:

- **64 个品种从未拉过分钟线**: 郑商所 26（AP CF CJ CY FG JR LR MA OI PF PK PL PM PR PX RI RM RS SA SF SH SM SR UR WH ZC）+ 大商所/上期所/广期所 38（a ad ao b bb bc br bu bz c cs eb ec eg fb fu jd l lc lg lh lu m nr op p pg pp ps pt rr ru si sp ss v wr y）
- **9 个品种拉了半截**: IC IF IH IM T TF TL TS（`MAX(ts)=2026-09-15 < END=2026-09-16`）+ **TA（只到 2018-12-28, 被砍断）**
- **脚本判据是对的, 不是静默跳过**: `scripts/pull_all_futures_minute.py:151-165` `incomplete_symbols()` 用 `HAVING MAX(substr(ts,1,10)) < END` 判定,**不是**「有没有行」⇒ 半截品种**会被续拉**。缺口纯粹是「进程没了」, **重启即可, 无需改代码**。
- 时间账: 实测 ~4.5 min/品种（日志 13:44→15:28 完成 12 个全量品种）⇒ 73 个品种 ≈ **5.5 小时**。9 天内绰绰有余。

**服务对象**: 期货日内时序因子（项目内**尚无人消费** —— `futures_minute` 消费者待立项, 记忆 `finagent-tqsdk-minute-line-feasibility` 自承「可能无人消费」）; 但**过期不可补**是硬约束, 且期货赛（10-08 开赛）要求直接交易。

### 3.2 ★ P1 — `query_symbol_ranking` 会员持仓排名（**全新域, 他路未覆盖**）

**实测（3 次调用, 12:15:38 / 12:48:15 / 12:49:09）**

| 项 | 实测值 |
|---|---|
| 可用性 | **可用**, 需**具体合约**（`SHFE.rb2405` ✅; `<EMAIL>` → **HTTP 422**） |
| 返回 | 20 会员/日 × `broker / volume / volume_change / volume_ranking / long_oi / long_change / long_ranking / short_oi / short_change / short_ranking`（**一张表含成交量+多头+空头三榜**, 传 `ranking_type` 只影响排序） |
| **历史起点** | **≈ 2020-08**（`SHFE.rb1905`@2019-03-01 → **0 行**; `SHFE.rb2005`@2020-03-02 → 0 行; `SHFE.rb2009`@2020-07-01 → **0 行**; `SHFE.rb2010`@2020-08-03 → **20 行**; 2021-03/2023-03/2025-03 均 20 行） |
| 时间粒度 | `days` = 交易日数; 单日回补 = `days=1, start_dt=<date>`（实测 20 行/日） |

**为什么值得抢**: 这是**期货侧的席位披露通道** —— 中国期货市场每交易日公布 top20 会员的成交量/持买单量/持卖单量。项目在股票侧已确认「**机构 alpha = 龙虎榜通道特有**」（A21 大宗交易域证伪时的机制对照）, 而**期货侧从未有过任何席位数据**。
**诚实标注**: A19/B15 在股票侧发现**席位拥挤是负向的**（hot_north t=−5.49）⇒ 期货侧**未被检验**, 价值未知。但它是**限时源独有、过期即无**的原始材料, 抢下来成本低（每个合约 1 次调用）。
**成本**: 合约总数 5,516（`query_quotes(ins_class="FUTURE")` 实测）; 若只抢主连历史合约（88 品种 × ~5-10 个活跃合约/年 × 6 年 ≈ 数千）→ **半天到一天**。

### 3.3 P2 — 具体合约日线 → 期限结构 / 展期收益（carry）

**实测**: `get_kline_data_series("SHFE.cu1603", 86400, 2016-01-04, 2016-06-30)` → **47 行** ✅（首轮探针此调用 `TqTimeoutError`, 次轮单发成功 ⇒ 是并发/限频导致的偶发超时, **非不可用**）。
**用途**: 主连是简单拼接（未复权, 换月跳空）⇒ **期限结构/展期收益率必须用具体合约**。这正是 futures-cup 分身 ⑤「思路 B — 用换月跳空反推展期收益（carry）」所缺的原料。
**`query_his_cont_quotes` 不够用**: 实测 `n=5` 只回**近 n 天**（默认 200）的主连→主力合约映射 ⇒ **不能靠它重建历史**, 得用具体合约日线自建（按 OI 最大定主力）。
**成本**: 5,516 合约 × 1 次 ≈ **3–8 小时**（cu1603 实测亚秒级）。

### 3.4 P2 — `query_edb_data` 宏观指标（**可用, 但他路未覆盖**）

**实测（12:48:15）**: `ids=[1], 2024-01-01→2024-03-01` → **8 行, columns=['1']** ✅; `ids=[1000001]` → 「包含不存在的指标 id」⇒ **接口活着, 需要正确 id**。
**id 来源**: `https://edb.shinnytech.com`（docstring 明写）。⚠ 我用 wigolo 抓该站**超时 1800s 未返回**, 未取到 id 清单。
**服务对象**: 记忆 `finagent-macro-gold-blindspot`（「缺海外宏观/贵金属传感器; 09-11 CPI 金价崩无动作」）。若 EDB 含海外宏观/贵金属序列, 这是**唯一能在到期前拿到历史宏观的窗口**。

### 3.5 P3 — 期权（面最大, 消费者最不明）

**实测（12:15:38）**: `query_quotes(ins_class="OPTION")` = **222,706 张**; `query_options(underlying_symbol="SHFE.rb2405")` = **54 张** ✅; `query_option_greeks(symbol, v, r)` 存在（可给希腊字母/隐含波动率, 但**是当前值不是历史**）。
**未验证**: 期权 K 线历史深度（首轮 `get_kline_data_series` 对具体期权未测）。
**诚实结论**: 面大但**消费方未立项**（项目的波动率/避险传感器只有宏观层 `overseas_macro`, 无期权）。⇒ **不排**, 除非用户指定要「期权隐含波动率传感器」。

### 3.6 其它已探明

- `query_symbol_settlement(每日结算价)`: 与 ranking 同病 —— 需**具体合约**（`<EMAIL>` → 422）。辅助项, 可搭 3.3 一起拉。
- `query_quotes` 全类别实测: FUTURE 5,516 · **OPTION 222,706** · INDEX 500 · STOCK 5,566 · FUND 2,546 · COMBINE 18,849。

---

## 4. 命令与判据（可直接复制; 长跑项**未启动**, 需授权）

### 4.1 mairui

```bash
# ① 补齐 ztgc 剩 14 天（幂等续跑, 已有采集器, 直接可用）
python -m src.data.market.limitup_pool_mairui --limit 400
# 判据: 跑完 SELECT COUNT(DISTINCT trade_date) FROM limitup_pool_mairui 应为 1629
#       （= SELECT COUNT(DISTINCT date) FROM index_daily WHERE date>='2020-01-01'）

# ② 本轮探针（可复现, 已用 13 次配额）
python scripts/_probe_mairui_unused_endpoints.py shape   # 3 次: auction 全历史 + dtgc/zbgc 深度
python scripts/_probe_mairui_unused_endpoints.py xlong   # 1 次: 验证「1 股 1 次 = 全历史」可外推
python scripts/_probe_mairui_pool_units.py               # 2 次: zbgc 池规模/量级体检

# ③ dtgc / zbgc 采集器 —— **尚不存在, 需新建**
#    照 src/data/market/limitup_pool_mairui.py 范式:
#      端点 https://api.mairuiapi.com/hslt/{dtgc|zbgc}/{yyyy-MM-dd}/{lic}
#      表 limitup_pool_dtgc / limitup_pool_zbgc, PK(trade_date, dm)
#      dm 带 sh/sz 前缀 → 落库前**必须归一**(去前缀), 否则与 stock_daily.code join 不上
#      ⚠ lbt 时间格式跨年在变(2020-01-02 = "10:22:15" 带冒号; 2026-09-16 = "094945" 不带) → 解析要兼容
#      1s 节流 + 每批 ≤400 + 429 即停
```

### 4.2 tqsdk

```bash
# ① 分钟线续拉 —— **必须脱离会话**（记忆 finagent-bg-task-kill-gotcha:
#    后台 bash 任务会被 harness 守卫杀, 非 OOM。这就是 09-17 15:28 断掉的原因）
powershell -Command "Start-Process -WindowStyle Hidden -FilePath 'C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe' -ArgumentList '-u','scripts/pull_all_futures_minute.py' -WorkingDirectory 'C:/Users/<USER>\finagent' -RedirectStandardOutput 'scripts\_min_run3.out.log' -RedirectStandardError 'scripts\_min_run3.err.log'"
# 判据(mtime 法, 不信 tasklist): watch scripts/_pull_all_futures_minute.log 的 mtime 是否在推进
# 完成判据: SELECT COUNT(DISTINCT symbol) FROM futures_minute  → 88
#           SELECT symbol FROM futures_minute GROUP BY symbol HAVING MAX(substr(ts,1,10))<'2026-09-18' → 空

# ② 本轮探针（可复现）
python scripts/_probe_tqsdk_remaining.py       # 全能力普查
python scripts/_probe_tqsdk_remaining2.py      # ranking 深度 + 具体合约K线 + EDB
python scripts/_probe_tqsdk_ranking_pin.py     # ranking 历史起点定位
```

### 4.3 判据汇总表

| 问题 | 判据 | 现状 |
|---|---|---|
| mairui ztgc 是否补完 | `COUNT(DISTINCT trade_date)` = 1,629 | **1,615**（剩 14） |
| dtgc 是否可信 | `zj/lt` 中位 ≈0.003-0.019 | ✅（唯 2020-01-02 异常） |
| auction 是否 1 股 1 次全历史 | 两只不同股票 n 均 ≈2,950+ 且起点同为 2014-07-08 | ✅ |
| tqsdk 分钟线是否补齐 | 88 品种 且 每品种 `MAX(ts) ≥ END` | **24 品种**, 73 个待拉 |
| tqsdk ranking 历史起点 | `SHFE.rb2009`@2020-07-01=0 行 vs `rb2010`@2020-08-03=20 行 | ✅ ≈2020-08 |
| tqsdk 是否仍可写 | 源已落库部分**不受到期影响**; 增量断于 09-28 | — |

---

## 5. 反爬 / 破封参数（**与东财系不同, 别照抄 fund_holdings 那套**）

| 源 | 墙的性质 | 正确手段 | **不要**做什么 |
|---|---|---|---|
| **mairui** (`api.mairuiapi.com`, openresty WAF) | **每日配额**（500/天, 实证第 501 次 429, **无 Retry-After**） | ①每批 ≤400 留余量 ②1s 节流 ③**429 即停到次日** ④幂等续跑（PK 去重） ⑤**建议补 PID 锁**（今日已发生并发） | ❌ 指数退避重试 ❌ 抖动延迟 ❌ 换 UA/代理 —— **对配额型封禁无用**, 只会继续烧上限 |
| **东财系** (fund_holdings 等) | **每秒钟率**（WAF ~1 req/s, 5min≥300 触发） | 抖动 1.2~2.5s（压到 ~0.5 req/s）+ 指数退避 3 次 + 封禁信号上抛 + PID 锁 | ❌ 固定 0.7s |
| **tqsdk** | 会话级限频（无公开配额数字） | ①块间 `sleep(1)` ②每块失败重试 2 次（间隔 3s）③**分年分块** ④长跑必须 `DETACHED`+日志 ⑤**并发探针会互相触发 `TqTimeoutError`**（我首轮 6 个连续调用全超时, 隔 30 min 单发全成功） | ❌ 一次拉 10 年 ❌ 在会话内起后台任务 |

> **口径提醒（记忆 `finagent-unit-scale-hardgate`）**: mairui 端点单位**不统一** —— `ztgc`/`dtgc` 的 `zj/cje/lt/zsz` 是**元**, `lup/auction` 的 `ov` 是**手**。**改单位前先做恒等式验**（本文件 §1.4 就是这么把 `bp` 从「判不了」做到「精确成立」的: 先怀疑分母）。

---

## 6. 判不了的 —— 明确说出来（**不凑数**）

### 6.1 mairui 字段语义
1. **`lup/auction` 的 `cv` / `fv` 语义未定**。两源比对只能对上 `ov`/`bp`; THS `observation_auction` 的其余列（`auction_amount`/`auction_unmatched`/`auction_turnover_pct`/`auction_volume_ratio`）**与 `cv`/`fv` 逐位都不吻合**（例: 09-11 `fv`=427 vs `auction_unmatched`=261674; `cv`=1008 vs `auction_amount`=80194462）。相关性扫描给出 `cv~日成交量 0.72`、`fv~日成交额 0.19` —— **不足以定字段名**。⇒ **未定前, `cv`/`fv` 不得进任何因子**。
2. **`dtgc` 的 `fba` 语义未定**。2026-09-16: 中新赛克 `fba`=11.06亿 / `zj`=1.20亿 / `lt`=41.5亿; 天融信 `fba`=27.10亿 / `zj`=4.48亿 / `lt`=81.6亿。`fba/zj` 与 `fba/lt` **都不恒定** ⇒ 不能当「封板额」用。
3. **2020-01-02 `dtgc` 的 `zj`=297.8亿 成因未知**。抽样（2020-06/2021-01/2023-01/2025-01）显示是**孤例**, 但**未逐日普查** ⇒ 使用前过滤 `zj/lt>1`。

### 6.2 tqsdk
4. **期权 K 线历史深度未验证** —— 探针超时未复测（首轮 6 个连续调用全 `TqTimeoutError`, 属限频而非不可用）。
5. **EDB 指标 id 清单与历史深度未取** —— `edb.shinnytech.com` 抓取超时 1800s 未返回; 只证实「id=1 可用」。
6. **`query_portfolio`/`query_symbol_ranking` 的 `broker` 参数语义未验**（docstring 有, 未测）。

### 6.3 归因未定
7. **`hslt/cxgc` / `hslt/qsgc` 价值未探** —— 为省配额主动放弃, 勿当成「已否决」。
8. **`stock_daily.circ_mv`/`total_mv` 全表 100% NULL**（11,580,600 行 / 0 非空）—— 但估值实际在 `valuation_daily`(25 天) 与 `valuation_baostock_*`, 故这两列**疑为 vestigial**, **与记忆 `finagent-totalmv-stopped-0901` 的「停更」不是同一件事**。**归属未定, 不主张为缺陷**（本次我改用 `turnover` 反推流通股完成量级检验）。建议 valuation/stale-tables 线核。

---

## 7. 缺陷（报缺陷前查四处: 注释 / 配置 / 设计文档 / **记忆库**）

> 每条注明「设计文档已查」「记忆库已查」+ `路径:行号`。

### D1 `limitup_pool_mairui` 无调度 —— 根因明确, 方案已有但未落地
- **实测**: `grep -c "mairui" src/agent/scheduler.py` = **0**; `src/web_server.py` = **0**; `grep -rln mairui --include=*.bat --include=*.ps1` = **无输出**（已用 `-c` 计数复核, 非「grep 无输出≠不存在」陷阱）。
- **设计文档已查**: `docs/mairui-scheduling-plan.md`(09-17) **已给出方案 A**（挂 `src/agent/scheduler.py` 事件 `mairui_ztgc` @18:40 + 进 `_TRADING_DAY_EVENTS` + `web_server` handler 用 subprocess 隔离仿 `factor_pnl`）—— **未实施**。
- **记忆库已查**: `finagent-mairui-source` 明写「**session cron 随会话结束失效** ⇒ 需挂 Windows 计划任务或手动跑」。
- **后果**: 直接造成 **2025-02-13 → 2026-07-15 共 348 交易日断层**（占 21%, 且落在 split=0.7 的 **test 段**）。
- **现状**: 他路分身已于 **2026-09-19 12:25:18** 补掉 334 天, **剩 14 天**。
- **另**: 采集器**无 PID 锁** ⇒ 今日已实际发生并发运行（不同端点故未冲突）。

### D2 `scripts/pull_all_futures_minute.py` 进程已死 45.4h（**非代码缺陷**）
- **实测**: `scripts/_pull_all_futures_minute.log` mtime = **2026-09-17 15:28:15**（用 mtime 判活, 非 tasklist）; `futures_minute` 停在 24 品种。
- **代码已查**: `:151-165` `incomplete_symbols()` 判据**正确**（按 `MAX(substr(ts,1,10)) < END`, 不是「有没有行」）⇒ 半截品种**会**续拉, **不存在静默跳过**。旁证: `TA` 的 `collected_at=2026-09-17T15:29:28` 晚于最后一行日志 73 秒, 且只到 2018-12-28 = 被砍断而非跳过。
- **记忆库已查**: `finagent-bg-task-kill-gotcha`「非 OOM 被 harness 守卫杀; 修 = PowerShell 分离」。⇒ **纯属进程没了, 重启即恢复**。
- **发现权**: `docs/evidence-20260919-futures-cup.md` ③(c)/T3 先于我报出; 本文件补精确范围（64 品种 + 9 半截）。

### D3 mairui 采集器空池日不落 `done` 集合（观察项, 影响≈0）
- `src/data/market/limitup_pool_mairui.py:120-141` `_write()` 空行返回 0 且**不写任何日期** ⇒ 该交易日每次运行都被重取。
- **实测反证**: `dtgc/2020-01-02` 也有 1 只 ⇒ **涨停池为空的交易日实际不存在** ⇒ 影响≈0。列为观察项。

### （已修复, 不重复报）`limitup_pool_mairui.py:182` 的过时注释
我读文件时该行仍写「实测 ~280 次即 429」（与模块 docstring line 15-17 的 500/天 结论冲突）。
**但 12:13:27 已被另一路改成**「节流 ~1 次/s(天花板=500 次/天, 见模块 docstring line 15-17)」⇒ **不需要我改**。

---

## 8. 需拍板

| # | 事项 | 我的建议 | 为什么需要你 |
|---|---|---|---|
| **P-a** | **授权 tqsdk 抢救（分钟线 73 品种, 写库 +5.5h 墙钟）** | **是** —— 唯一硬截止（09-28）, 过期不可补, 重启即恢复无需改代码 | 属写库长跑, 超本次「只读」红线; 且 D9 已在 `decisions-pending-20260919.md:97` 挂着 |
| **P-b** | **是否排 dtgc + zbgc 采集器（新建 + 6.5 天配额）** | **是** —— 直接服务 B6（恐慌反弹条件化）与 C7（炸板样本墙）, 是 B/C 栏被误杀因子的**唯一 6 年数据补丁** | 需新建采集器（写代码）+ 6.5 天配额占用 |
| **P-c** | **`lup/auction`（竞价, 11 天配额）是否现在排** | **否, 暂缓** —— 净增量只 `ov` 一个字段且无消费方 | 怕「为用配额而用」; 若你认可「竞价量独立维度值得先囤」, 我改排 |
| **P-d** | **mairui 调度落地（方案已在 `docs/mairui-scheduling-plan.md`）** | 按方案 A 挂 `scheduler.mairui_ztgc` | 改 `scheduler.py` + `web_server.py`（需重启才生效）; 且关系到「断档会否重演」 |
| **P-e** | **`query_symbol_ranking` / EDB / 具体合约日线 三条是否列为 P1-P2 抢拉** | ranking 与具体合约日线**是**; EDB 需先拿到 id 清单 | 均为写库长跑; 且 ranking 价值**未经检验**（股票侧席位是负向拥挤） |

---

## 附: 本轮产出文件

| 文件 | 说明 |
|---|---|
| `docs/evidence-20260919-capped-sources.md` | 本文件 |
| `scripts/_probe_mairui_unused_endpoints.py` | mairui 未用端点探针（shape / xlong 两模式, 带调用计数） |
| `scripts/_probe_mairui_pool_units.py` | dtgc/zbgc 单位量级体检（zj/lt 比值判据） |
| `scripts/_probe_tqsdk_remaining.py` | tqsdk 全能力普查 |
| `scripts/_probe_tqsdk_remaining2.py` | ranking 深度 + 具体合约 K 线 + EDB |
| `scripts/_probe_tqsdk_ranking_pin.py` | ranking 历史起点定位 |
| `data/probe_auction_000993.json` | 000993 竞价全序列 2,954 行（供离线语义核对） |
