# 巅峰交易者·全国期货模拟赛 — 赛前侦察取证

- **取证时刻**：2026-09-19 01:16 ~ 01:25 (+0800)，**周六凌晨**（夜盘时段内）
- **执行者**：期货大赛准备员（任务 4）
- **红线遵守声明**：全程**未下任何单、未撤单、未调仓、未提交任何交易指令**；未写库、未改生产代码、未做 git 写、未杀进程。
  本文件是本次任务**唯一写入的文件**。
- **并发编辑见证**：另一会话正在改本仓库。`src/agent/factor_backtester.py` mtime = **2026-09-19 01:07:35**（本次核对于 01:24:27 记）⇒ 本文件所引读码行号以该时刻为准，可能已被并发改动。
- **工具口径**：`panda` CLI（npm global `@chongqingliangyunzhijing/contest-cli`）与 `panda_data`（PyPI）；sqlite 一律 `?mode=ro` 只读 URI 打开。

---

## ⓿ 先纠前提（与任务背景不符之处）

| 任务背景「据称」 | 实测 | 证据 |
|---|---|---|
| 「PandaAI 期货仿真大赛」 | 官方名 **「巅峰交易者 · 全国期货模拟赛」S1 · PandaAI × 大盘手网** | 官网 `contest` 页 `<title>`；`RulesView` 章节名 `S1 · 赛事规则` |
| 账户 3394 / `futures_cup_2026` / 虚拟 500 万 | **全部成立** | `panda whoami --json`，01:17:22 |
| CLI 在 `chongqingliangyunzhijing/contest-cli` | 成立，**npm global**，`panda` v**0.1.19**，**最新 0.1.22（可更新）** | `panda update --check --json`，01:24:37 |
| 「配 `panda-trading` skill **0.6.3**」 | 装了 0.6.3，但**服务端要求 0.6.6 / spec 1.1.6**，`upToDate: false` | `panda skill status --client claude --global --json` |
| 「每日限额数据源」 | = `panda_data`，**模块化按权限售卖**（官方口径），非「每日限额」 | 官网 data-service（见 ③） |
| 「`panda_data` 登录 OK 但 0 模块」 | **当前不可复现**：本机 `is_authenticated()=False`，从未落盘凭证 ⇒ 连登录都没有 | 见 ③ 之实测 |

---

## ① 赛事事实表（官方来源：官网 `RulesView` chunk，非二手转述）

**来源**：`https://www.pandaaiquant.com/contest/assets/RulesView-xhSdD4c1.js`（官网 SPA 自带规则页 chunk，curl 取回，15,296 字节，01:20 前后取）。

| 项 | 官方规则原文 / 值 |
|---|---|
| 报名与熟悉期 | **2026-09-14 — 2026-10-07**；「用户报名、熟悉平台、测试交易；**此阶段成绩不计入正式排名**」 |
| **正式比赛期** | **2026-10-08 — 2027-04-07**（「首届大赛正式比赛期共 6 个月」） |
| 月度榜 | 2026-10（M1）起至 2027-03，共 6 期；**月度结算不清盘，持仓延续** |
| 总赛程结算 | 结束后**统一清盘**，产生半年总榜 |
| 初始权益 | 500 万模拟资金；**比赛期间不可出入金** |
| 品种 | 上期所/大商所/郑商所/中金所/广期所期货品种；期权待定 |
| 方向 | 多空双向不限 |
| 交易方式 | 手工 / 策略 / AI辅助；**按使用时长占比统计，>50% 即当月/全赛程归类** |
| 交易时间·涨跌停·限仓 | **与交易所实盘一致** |
| 手续费 | **交易所标准 × 1.5** 模拟收取 |
| **每日委托上限** | **100 笔/交易日** |
| 合约到期 | 交割月前一个月最后一个交易日 **15:00 收盘后停牌**；当日结算后按结算价**强制平仓**，盈亏计入；提前 3 交易日站内通知 |
| 入榜门槛 | 月度榜 **≥10 有效交易日**；半年总榜 **≥60 有效交易日**；未达标不入排名样本 n |
| 同分规则 | 最大本金收益率↓ → 最大回撤率↑ → 累计净利润↓ → 注册时间↑ |
| 奖金池 | 总 80,000 元（税前，代扣 20%）；半年总榜 60,000（冠 30,000/亚 20,000/季 10,000）；月度冠军 1,000×6；六大月度主题赛 6,000；悬赏池 8,000 |
| 综合得分 | `= 最大本金收益率得分×25% + 账户累计净值得分×30% + 最大回撤率得分×20% + 累计净利润得分×25%` |
| 单项得分 | `= (n + 1 − 名次) ÷ n × 100`，n = 计算日进入评分的有效账户数 |
| 利续比 | **不计入**综合得分（仅展示） |

### ⭐ 下一次「调仓/结算」的确切时刻

**本赛事无「调仓」概念**（自由交易；月度结算明确**不清盘**，持仓跨月延续）。最近的下一个系统时点：

| # | 时点 | 时刻 | 来源 |
|---|---|---|---|
| 1 | **日结算 + 排名更新** | **每交易日 20:35 首次更新，20:45 补跑**（未完成则保留上一份完整榜单） | `panda ranking-config --json`（01:18:21）`settlementUpdateTimes:["20:35","20:45"]`，与官方规则「五、交易与结算/日结算」一致 |
| 2 | **下一个结算更新** | **2026-09-21（周一）20:35** —— 账户 `tradeDate` 已是 `20260921`，且 `settlements` 最近一条为 `2026-09-18`（周五已结） | `panda account --json` 01:17:29 `"tradeDate":"20260921"`；`panda settlements --json` 01:17:35 |
| 3 | 月榜 M1 口径起点 | **2026-10-01**（`startDate:20261001`） | `ranking-config.periods[M1]` |
| 4 | 正式比赛期起点 | **2026-10-08**（官方规则） | `RulesView` |
| 5 | 清盘/总榜结束 | **2027-03-31**（live config，`endDatePending:true`）**vs 官方规则 2027-04-07** | 见下方 ⚠️ |

### ⚠️ 赛程口径自相矛盾（须用户/主办方确认，**未解前不应据此建仓**）

`panda ranking-config --json`（01:18:21）与官方规则页**不一致**，且 config 自标**未定稿**：

```json
{"rulesVersion":null,"confirmed":false,"contestStage":"configuration_pending",
 "endDatePending":true,"defaultMonthId":"M1",
 "periods":[{"id":"total","type":"total","name":"半年总榜",
             "startDate":"20260914","endDate":"20270331","requiredTradingDays":60}, ...]}
```

- 官方规则：正式比赛期 **2026-10-08 → 2027-04-07**，「熟悉期成绩**不计入**正式排名」。
- 服务端 config：半年总榜 **2026-09-14 → 2027-03-31**（且 `endDatePending`）。
- **且实时榜此刻已在给 407 个账户排名**：本账户 `tradingDays:3`、`total:407`，说明服务端**已在统计熟悉期活动**（09-16/17/18 三个交易日）。

⇒ 「熟悉期交易是否污染正式成绩」**无法从现有渠道判定**。因不可出入金 + 初始本金固定，若计入则**当前任何亏损都是永久性**的。**这是本次最重要的待拍板项（见 ⑦-1）。**

### 当前名次与收益率（01:18:24）

- 本账户：**rank 81 / 407**（live 实时榜），`equity 5,000,000`，`returnRate 0`，`totalScore 85.8228`，`tradingDays 3`，`tradeCount 0`，`enrollDate 2026-09-15 22:41:09`。
- 得分构成：`principalReturn 82.2785 / netValue 82.2785 / maxDrawdown **100** / netProfit 82.2785`，`total 85.8228`。
  **空仓=零回撤 ⇒ 最大回撤率项直接满分 100**，这是空账户能拿 85.82 的唯一原因。
- 榜前列（`panda ranking --board-type live --json`，仅返回 top10）：`total 407`，**全部 `tradingModes:["manual"]`**；rank1 青山不见扶光 `ret +91.96%` / `dd 0` / `score 100`；rank5 细水常流 `ret +64.19%` / **`dd 0.1341`** / **`score 80.15`**。
  ⇒ **实测：13.41% 的最大回撤把总分从 ~99 档打到 80.15，单这一项代价≈19 分**（20% 权重上限）。这是本赛事评分结构里**最陡的一根杠杆**。

---

## ② 账户 3394 只读快照（全部只读查询，01:17:29–01:17:43）

```bash
panda account   --json   # 01:17:29
{"ok":true,"data":{"accountId":"3394","ready":true,"startCapital":5000000,
 "totalProfit":5000000,"staticProfit":5000000,"availableFunds":5000000,
 "margin":0,"frozenCapital":0,"holdingPnl":0,"positionPnl":0,"dailyPnl":0,
 "cost":0,"addProfit":0,"riskRate":0,"marketValue":0,"tradeDate":"20260921"}}

panda positions --json   # 01:17:30  -> {"ok":true,"data":[]}
panda orders --status open --json       # 01:17:43 -> data:[] , total 0
panda trades --date today --json        # 01:17:43 -> data:[]
panda snapshot  --json                  # 01:17:43 -> positions:[] openOrders:[]
```

**一句话**：账户 3394 **完全空仓、零委托、零成交、零手续费、零浮动盈亏**，权益=可用=初始 500 万，从未交易过。

**连通性/授权**（`panda doctor --json` 01:18:32）：

```json
{"allOk":true,"checks":[
 {"name":"本地凭证","ok":true,"detail":"C:/Users/<USER>\\.panda\\credentials.json"},
 {"name":"交易通道","ok":true,"detail":"账户 3394, 可用 5000000"},
 {"name":"交易授权","ok":true,"detail":"生效中, 至 2036-09-16T01:17:23"}]}
```

⚠️ **注意**：`doctor` 显示**交易授权生效**（`scope: futures:read futures:trade`）。后台已备好下单能力——这是本次任务**主动不使用**的能力。

**行情通路**（`panda quote 黄金 --json` 01:18:32）：

```json
{"contractCode":"au2612","symbol":"au2612.SHF","ready":true,"latestPrice":950,
 "open":946.5,"high":950.34,"low":941.8,"preclose":951.38,"change":-1.38,
 "changeRate":-0.001451,"limitUp":1078.64,"limitDown":813.7,
 "askPrice1":950.02,"askVolume1":23,"bidPrice1":949.94,"bidVolume1":1,
 "volume":49965,"openInterest":199734,"tradeDate":"20260921",
 "time":"11833","quoteTime":"2026-09-19 11833"}
```

⇒ 单品种实时快照**可用**（含涨跌停价、买卖一、持仓量）；夜盘在线（`ranking.sessionLabel:"夜盘交易中"`）。

**🐛 轻微缺陷（可观测性）**：`quoteTime` 为 `"2026-09-19 11833"`——`time` 字段 `"11833"` 是 `01:18:33` **去掉冒号**的裸数字，拼进 `quoteTime` 后不可读（不是 `01:18:33`）。**记录在案，非阻塞**；仅影响展示。

---

## ③ 数据通路：可用 / 不可用清单

### 3.1 可用 ✅

| 通路 | 能力 | 实测证据（时刻） |
|---|---|---|
| `panda` 交易 MCP/CLI | 账户/持仓/委托/成交/排名/结算 + **单品种实时快照** | ②全节，01:17–01:18 |
| `panda ranking-config` | 赛程/榜单周期/结算时点元数据 | 01:18:21 |
| `panda quote <一个品种>` | 最新价、涨跌停、买卖一、OI、`tradeDate` | 01:18:32 |
| `futures_daily` 表 | **88 品种 × 2016→**，175,116 行，OHLC+volume+open_oi+close_oi | 只读 sqlite 01:19 |
| `futures_minute` 表 | **24 品种** 1min，19,976,355 行，2016→ | 只读 sqlite 01:19 |
| tqsdk（**至 2026-09-29**） | 日线增量仍在跑（10 品种） | 09-18 16:00 采集戳 |

**明确边界（来自 skill 自述，已核对）**：`panda-trading` **只提供单品种最新快照**，不提供 K 线/历史/全市场扫描/批量下载/基本面。
> 依据：`C:/Users/<USER>\.claude\skills\panda-trading\SKILL.md:9`（「行情只支持…一个中文品种名…不提供 K 线、历史行情、全市场扫描、批量下载、基本面或其他 `panda_data` 数据接口」）。**设计文档已查。**

### 3.2 不可用 / 有缺口 ❌

**(a) `futures_daily` 新鲜度已分三层（本次新发现）**

```sql
select max(trade_date) md, count(*) from futures_daily group by symbol;  -- 只读
-- 2026-09-18 : 10 品种   <- 调度在跑的 10 个
-- 2026-09-16 : 77 品种   <- 一次性回补，已停更 2 个交易日
-- 2026-01-16 :  1 品种   <- LR(CZCE 粳稻)，疑品种停牌/退市
```

- 10 个新鲜 = `src/data/market/futures_daily.py:37-46` 硬编码的 `FUTURES`（IF/IC/IH/IM/T/TF/TS/TL/au/ag）。
- 77 个停在 09-16 = `scripts/pull_all_futures.py` 的一次性抢拉，**未接调度**。
- **调度只覆盖 10 个**：`src/agent/scheduler.py:50` → `("futures_daily", time(16, 0), "期货主连日线更新")`。⇒ **77 个品种不会自动刷新。**
- 交易所覆盖（够用）：CZCE 27 / DCE 23 / SHFE 20 / CFFEX 8 / INE 5 / GFEX 5 = 88。

**(b) tqsdk 2026-09-29 到期 —— 且**早于正式比赛期（10-08）**

- 登记：`scripts/data_source_registry.py:26` `"expiry": "2026-09-29"`，`quota` 明写「日线增量(futures_daily)仍依赖此源, **到期后断**」。
- ⇒ **正式比赛期开始时，唯一能取期货历史日线的源已经死了。** 存量数据不受影响，但**赛期中无法再取任何日线增量**。

**(c) 77 品种分钟线抢拉已中断，且不会再自己恢复（本次新发现，高优先级）**

```
scripts/_pull_all_futures_minute.log  mtime = 2026-09-17 15:28:15  （距今 ~33.5h 未推进）
最后一行: [15:28:15]   [6/79] sc   sc   1104053 根 (累计 6993778 | 已耗时 29.5min)
PID 21556: tasklist 查无此进程
```

- 证据链：**日志 mtime 冻结 33.5 小时 + 进程不存在 + 日志无自身「完成」收尾行** ⇒ 是**被中断/终止**，非「限速等待的正常形态」（限速等待会让日志 mtime 持续推进、进程存活；二者皆否）。
- 旁证：`futures_minute` 中 `TA` 行 `collected_at=2026-09-17T15:29:28`（**晚于最后一行日志 73 秒**），且 `TA` 只到 **2018-12-28** ⇒ 在 15:28–15:29 之间被砍断。
- 库内实况：**24 品种有分钟线**（计划 77+）。日志 14:58:46 自述「库内 18 个品种有数据, 其中 **9 个未拉完**(IC/IF/IH/IM/T/TF/TL/TS…)」。
- 时间账：**距 tqsdk 到期（09-29）仅 ~10 天**，而分钟线是全项目唯一可得的期货日内历史。

**(d) `panda_data`：模块化售卖，且本机连登录都没有**

- **官方渠道核实**（官网 `data-service` 页面 meta + 搜索摘要，01:22）：
  > 「股票 / 期货双底座、**7 大标准场景包、21 项单独权限按需选择**阶梯折扣，模块越多优惠力度越大」；页面 meta keywords 含「**模块化自由组合按算力计价**」
  ⇒ **模块门控是设计，不是缺陷。** 早期「凭前端反编译判死」的错误**不重演**——本次是查官网分发渠道得出的。
- **本机实测（01:21）**：
  ```
  panda_data.auth_manager.is_authenticated() -> False
  user.json path -> C:/Users/<USER>\AppData\Local\Programs\Python\Python311\Lib\user.json   exists -> False
  调用 get_future_daily(symbol='RB_DOMINANT', start_date='2026-09-15', end_date='2026-09-18')
    -> ClientNotInitializedError: 客户端未初始化，请先调用 panda_data.init_token() 进行登录！
  ```
  ⇒ **当前阻塞点在登录，不在模块**。记忆「登录 OK 但 0 模块」**不可复现**（本机无任何持久化凭证）。「0 模块」这一层**尚未被实测**——要先有密码登录才能测。
- **附带缺陷**：凭证落盘路径由 `find_project_root(os.path.dirname(__file__))` 推出，结果是
  `…\Programs\Python\Python311\Lib\user.json` —— **落在 Python 安装目录内**（`site-packages` 的上一级）。Python 升级/重装即丢凭证。记录在案。
- 可用方法面（`dir(panda_data)`，218 方法级）：期货域含 `get_future_daily / get_future_basis / get_future_dominant / get_future_detail / get_future_min / get_future_term_structure / get_future_inventory / get_broker_netmarg …` ⇒ 与 `docs/pandadata-gap-shortlist.md` P0/P1 对得上。

### 3.3 「设计文档已查」记录（取证规矩要求）

| 断言 | 查证位置 |
|---|---|
| 期货在本项目**被设计为观察层，不参与交易** | `src/data/market/futures_daily.py:5` 「FinAgent 是 A股纸面系统, **期货不直接交易**, 只进监控层/观察层」；同文件 `:23`、`futures_minute.py:18` 「观察层 record-only, **不写账本/不 place_order**」 |
| 交易通道不提供历史/批量行情 | `~/.claude/skills/panda-trading/SKILL.md:9` |
| tqsdk 到期与后果 | `scripts/data_source_registry.py:26-30`（含 `fallback: baostock / akshare`、`warn_days: 14`） |
| 调度只跑 10 品种 | `src/agent/scheduler.py:46-50`、`src/agent/scheduler.py:89`（`"futures_daily": 60` 分钟预算） |

⚠️ **`futures_daily.py:5` 的「期货不直接交易」是本项目的既有设计前提，而本赛事恰好把这个前提推翻了。** 任何后续接线都要先处理这个设计冲突（不是 bug，是范围变更）。

---

## ④ 可复用基建清单（`文件:行号`）

| 资产 | 位置 | 可复用点 | 限制 |
|---|---|---|---|
| 日线表 | `futures_daily` @ `<EXCLUDED_DATA_ROOT>/database/market_data.db` | 88 品种 × 10 年 OHLCV+OI，**够做研究/回测** | 77 品种停更 09-16；主连未复权 |
| 分钟表 | `futures_minute` @ `<EXCLUDED_DATA_ROOT>/minute_bars.db` | 24 品种 1min，1997 万行 | 抢拉中断，53+ 品种缺 |
| 日线采集器 | `src/data/market/futures_daily.py:37-46`（`FUTURES` 10 硬编码）、`:51`（`_SCHEMA`）、`:128`（`INSERT OR REPLACE`） | 幂等、9 秒/次、裸 sqlite | 品种表硬编码 |
| 分钟采集器 | `src/data/market/futures_minute.py:31`（起始年）、`:41`（schema）、`:127`、`:143`（复用 `FUTURES`） | 按年区间、断点续跑 | — |
| 全品种抢拉 | `scripts/pull_all_futures.py`、`scripts/pull_all_futures_minute.py` | **均支持断点续跑**（`--force`/`--only`/`--start`/`--end`） | 见 ③(c) 已中断 |
| 调度位 | `src/agent/scheduler.py:50`（16:00）、`:70`（`_TRADING_DAY_EVENTS`）、`:89`（预算 60min） | 加品种只需扩 `FUTURES`；加事件需同步改 `EVENT_BUDGET_MIN` | 观察层失败不阻断 |
| 实时基差 | `src/data/futures.py`（`FuturesBasis`，Sina `CFF_IF0/IC0/IH0` vs 现货指数） | 现成实时基差，3 个股指期货 | **仅 IF/IC/IH，无商品**；仅实时无历史 |
| 多资产回测器 | `src/agent/multiasset_backtester.py` | 等权/逆波动率/目标波动率三套权重机制（注释见 `:1-18`） | **输入是 `stock_daily` ETF 收盘价**（`:40-48`），非期货；需换数据源 |
| 期现基差结论 | 记忆 `finagent-futures-basis-signal` | IF/IH/IM 深贴水→未来 20 日涨，IF/IH 牛熊同号；**IM 熊市翻号**（雪球对冲） | 定位是**监控层情绪指标**，自述「非交易信号」 |
| PandaData 缺口单 | `docs/pandadata-gap-shortlist.md` P0/P1 | 已列明期货域该买哪些方法 | 未购买 |
| 分钟线可行性 | `docs/tqsdk-minute-line-feasibility-20260916.md` | 抢拉技术路线已验证 | 文末自承「**可能无人消费**」 |

**结论**：**没有**现成的期货策略/回测代码。全仓库 `grep futures` 命中的是采集器、调度、实时基差与 ETF 回测器，**无任何期货策略实现**。

---

## ⑤ 候选思路（基于**能拿到的数据**；已回避项目证伪清单）

> **已死清单（不重复）**：追涨/打板/连板、资金流、龙虎榜/大宗交易、ML 方向预测（日线下线）、技术因子 21 死、gap、基本面行业景气、股东户数、事件资金。见记忆 `finagent-ml-no-alpha-conclusion-20260828`、`finagent-gap-factor-dead`、`finagent-moneyflow-factor-dead`、`finagent-blocktrade-domain-dead` 等。
> **为什么期货不算重走**：商品期货是**另一个资产类别**，且本赛事**允许做空**——杀死 A 股「打板/龙头」的**「买不到」不可交易性在这里不存在**。

### 思路 A — 商品截面动量（12 个月），月度调仓

- **依赖数据**：`futures_daily` 88 品种日线（10 个到 09-18、77 个到 09-16）。**今天就能做研究。**
- **怎么验证**：对 88 品种构造 12-1 动量，跑横截面 rank-IC + 多空五分位组合；走项目既有闸门（0.7 切分 OOS、NW-t、BH FDR、PBO/CPCV）；成本按**交易所×1.5** 与 **100 笔/日**上限约束；再做牛熊分段稳健性。
- **最大风险**：**主连未复权 ⇒ 换月跳空直接污染动量收益**（口径坑见 `futures_daily.py:10-13`）。不做换月处理，动量因子测出来的东西**无法区分「价格趋势」与「拼接跳空」**——这是会让整条结论作废的技术风险，且必须**先**解决。
- **次生风险**：77 品种停更 09-16、tqsdk 09-29 死 ⇒ **研究可做，实盘前瞻数据没有**。

### 思路 B — 用「换月跳空」反推展期收益（carry）

- **依赖数据**：`futures_daily` 同一份，外加 `open_oi/close_oi`（用于识别换月）。
- **新颖点**：把 A 里被当**缺陷**的「换月跳空」本身当**信号**——相邻合约价差的方向/幅度**就是期限结构的斜率**，即 carry。商品 carry 是学术支持最强的商品因子之一（Erb-Harvey 一系），而本项目**从未做过**。
- **怎么验证**：先用跳空幅度 + OI 重置联合识别换月日；用识别出的跳空构造隐含 roll yield；多高 carry / 空低 carry，月度调仓；与项目既有结论做正交性检验。
- **最大风险**：**换月日没有被记录**，只能靠推断。推断错 → 因子静默被污染（且不会报错）。次风险：`KQ.m@` 的换月规则未见于任何文档（`grep` 无输出**不等于**不存在，但确实没找到）；干净的替代是 `panda_data.get_future_term_structure`，而它**模块门控未购买**。
- **与 A 的关系**：A 与 B 共用同一份数据、同一个技术风险；B 若成立，正好**顺手解掉 A 的污染问题**（用真实 roll 收益做复权）。

### 思路 C — 「评分规则工程」：低回撤优先的组合构造（**不是 alpha，是打分结构套利**）

- **依赖数据**：**零额外数据**。只需 ①的评分公式 + 可读的排行榜。
- **实测依据（本文件 ①）**：
  - 综合分 4 项里，**最大回撤率占 20% 且是唯一「越少越好」的项**；
  - rank5 回报 **+64.19%（榜内第 4 高）**，却因 **13.41% 回撤**只拿 **80.15** 分；rank1–4 **回撤全 0**，分数 98.99–100。
    ⇒ **一次两位数回撤 ≈ 掉 19 分**，且是**单项可独立造成**的。
  - 本账户**空仓即拿 85.82（rank 81/407）**——因为回撤项直接 100。
  - 榜前 10 **全部 `manual`**，靠 1–7 笔集中押注在 3 个交易日内做出 +15%~+92%。
- **思路**：构造一个**严格回撤封顶**的中低波动多品种组合，目标是在 6 个月里稳稳待在净值/净利润项的头部区间，**永远不让回撤项掉分**。理由：当前 407 个账户里有相当比例在用**3 日集中杠杆**博排名，6 个月尺度上先行者大概率爆掉——**排名的分母会变**。
- **怎么验证**：用 `futures_daily` 做历史模拟——给定目标波动/回撤上限的组合，在历史上会落在什么名次分位；再对本赛事**已观测到的排行榜离散度**做对照。成本极低、只用现有数据。
- **最大风险**：**它不是 alpha，封顶就是封顶**。且 25%+30%+25% 三项都绑定收益，**光靠不亏赢不了**——rank5 的 80 分已经证明「高收益+中回撤」仍能排前列。若头部账户的收益可持续，低波组合只能排中游。
- **时点约束**：见 ①/⑦-1——**熟悉期是否计分未定，未定前不应承担风险**。

---

## ⑥ 从现在到开赛的待办清单（按 **影响 × 阻塞** 排序）

| # | 事项 | 为什么排这个位置 | 阻塞谁 |
|---|---|---|---|
| **T1** | **拍板「熟悉期是否计分」**（见 ⑦-1） | 决定「现在能不能动仓」这一**全局开关**。开关未定，其余全部悬空 | 阻塞所有交易决策 |
| **T2** | **抢救 tqsdk 日线增量（硬截止 09-29）** | 到期即永久断源；正式比赛期 10-08 开始时已无日线源。**时间不可逆** | 阻塞赛期中任何日线级策略 |
| **T3** | **重启 77 品种分钟线抢拉**（已中断 33.5h，③(c)） | 距 09-29 仅 ~10 天；这是唯一可得的期货日内历史，**过期不可补** | 阻塞日内研究 |
| **T4** | **把 `FUTURES` 从 10 扩到 88 并接调度** | 现在 77 品种停更；不扩则赛期中 78/88 品种无数据 | 阻塞 ④ 全部 |
| **T5** | **确认 panda_data 模块状态**（需用户密码登录后实测） | 「0 模块」至今**未被实测**（③(d)）；`get_future_basis / term_structure` 是 A/B 两条思路的干净数据源 | 阻塞 A/B |
| **T6** | **升级 CLI 0.1.19→0.1.22 与 skill 0.6.3→0.6.6** | 服务端 `upToDate:false`；**赛期前升完**（活动委托/未知回执期间禁升） | 决定**评分与交易方式归类**判定 |
| T7 | 确认「交易方式归类」（CLI/API 自动交易算**策略**还是 **AI辅助**） | 影响 M4（需 QUBE 策略）/M5（需 AI辅助）主题赛**参赛资格**与全赛程归类 | 影响评奖资格 |
| T8 | 记录 PX/SC/AG 等头部持仓品种的**可交易性**（涨跌停/夜盘/流动性） | 榜前集中在 PX/SC/AG/EB；套利/趋势都要先确认能进出 | 影响执行 |
| T9 | 复核 `quoteTime` 拼串缺陷（②末尾 🐛） | 低优先，仅可观测性 | 无阻塞 |

> **T2/T3 属于「有时限的抢救」，T1 属于「开关未定」。** 建议顺序：**T1 先问清 → T2/T3 立刻动手（纯数据抢救，不涉交易，无风险）→ T4/T5/T6 并行**。

---

## ⑦ 需用户拍板

1. **【最高】熟悉期（09-14~10-07）的交易是否计入正式成绩？**
   官方规则页写「**不计入**正式排名」，但服务端 config 的总榜 `startDate=20260914` 且**此刻已在给 407 个账户排名**（本户 `tradingDays:3`）。二者矛盾且 config 自标 `confirmed:false / configuration_pending`。
   **为何必须由用户定**：账户**不可出入金**、初始本金固定 500 万 ⇒ 若计入，**现在任何一笔亏损都永久带走**。在答案明确前，**保持空仓是唯一无风险选择**。
   （建议去官方渠道确认：赛事公告 / 主办方客服；本文件不擅自判定。）

2. **是否授权抢救 tqsdk 数据（T2/T3）？** 两者都会**大量写库**（`futures_daily` / `futures_minute`），超出本次任务「不写库」红线，**故本次一律未动手**，只报告状态与截止期。

3. **是否购买 PandaData 模块？** 官方售卖口径已核实（③(d)）；买什么由 `docs/pandadata-gap-shortlist.md` P0/P1 给出。若要买，A/B 两条思路的数据质量会上一个台阶（尤其 `get_future_basis` / `get_future_term_structure`）。

4. **赛程口径以哪份为准？** 官方规则（10-08 起 / 2027-04-07 止）vs 服务端 config（09-14 起 / 2027-03-31 止，pending）。影响**所有**时间规划。

5. **是否接受「思路 C（评分规则工程）」作为主策略框架？** 它的定位是**风险管理框架**而非 alpha 来源，与项目「唯正向选股为活」的既有判据取向不同，需用户认可其定位。

---

## 附录：本次用到的命令（可复现）

```bash
panda whoami --json ; panda doctor --json ; panda update --check --json
panda skill status --client claude --global --json
panda account --json ; panda positions --json ; panda snapshot --json
panda orders --status open --json ; panda trades --date today --json
panda ranking --board-type live --json ; panda ranking-me --json
panda ranking-config --json ; panda settlements --json ; panda quote 黄金 --json
# sqlite 只读
sqlite3('file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro')
sqlite3('file:///<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro')
# 官网官方渠道（curl，SPA chunk 取规则原文）
curl -sL https://www.pandaaiquant.com/contest/assets/RulesView-xhSdD4c1.js
curl -sL https://www.pandaaiquant.com/data-service
```

**全程未使用任何交易写操作。** 账户 3394 在本次取证前后状态一致：空仓、零委托、零成交、权益 5,000,000。
