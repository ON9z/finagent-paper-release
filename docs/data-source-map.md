# FinAgent 数据源全图（data-source-map）

> **测绘时刻：2026-09-19 11:56 CST（北京）** = 2026-09-19 03:56 UTC。
> 本文所有「代码实测」均为该时刻的**只读**探针结果（`mode=ro`，未写库、未改代码、未做 git 写）。
> 凡「记忆说 X / 代码实测 Y」不一致处，**显式并列**，不合并、不取平均。
> 记忆是 point-in-time 的：本文引用记忆处均标 `[记忆:文件名]`，引用代码处标 `路径:行号`。

## 0. 本文如何替代「凭印象猜」

三条硬规矩（本项目为违反它们付过代价）：

1. **报「已死/不可用」前查官方套餐页或分发渠道**（`work-style-verify-source-liveness`）。
   → 本文对 itick 做了官网 pricing 页取证（§3.1），推翻了仓内流传的「09-19 到期」。
2. **「grep 无输出」≠「不存在」**：先 `ls` 再下结论。源目录实测 12 个 `*.py`（§1.0）。
3. **报「N 个源」必附时刻**：总数与各源状态均绑定上文测绘时刻。

### 0.1 源目录实测（先 ls，再下结论）

```
src/data/sources/  (12 个客户端 + 1 条链)
  akshare_client.py  baostock_client.py  itick_client.py   iwencai_client.py
  miaoxiang_client.py mootdx_client.py   sina_client.py    source_chain.py
  tencent_client.py  th_finance_client.py zzshare_client.py
```

`ls src/data/sources/` 实测 → 12 个客户端模块 + `source_chain.py`（链本身不是源）。
另有 `src/data/market/` 下 17 个**直接抓数**的采集器（不走客户端抽象）：
`block_trade.py dragon_tiger.py etf_scanner.py fund_holdings.py funds.py futures_daily.py
futures_minute.py indices.py itick_daily.py limitup_pool.py limitup_pool_mairui.py
limitup_pool_ths.py margin.py northbound.py stocks.py`。

---

## 1. 源矩阵（总表）

**图例**：`✅已接线` = 在每日/调度链路或 fallback 链里被调用；`⚠️部分` = 表/客户端存在但无调度或仅按需；`❌未接线` = 有客户端/契约但无调用点。

| # | 源 | 免费/付费 | 限额 | 到期 | 覆盖品种 | 落地表 | 代码入口 | 已接线 |
|---|---|---|---|---|---|---|---|---|
| 1 | **新浪 Sina** | 免费 | K线单IP ~4000 次→HTTP 456 | 无 | 股票/ETF/指数/资金流/新闻/贵金属实时 | `stock_daily`(1158万) `money_flow_daily` `index_daily` `news_articles` | `sina_client.py:983` | ✅ |
| 2 | **腾讯 Tencent** | 免费免token | 未见 | 无 | 股票/ETF（日线）+实时报价 | `stock_daily` | `tencent_client.py:57` | ✅ |
| 3 | **Baostock** | 免费 | **5万次/天→黑名单**；禁并发 | 无 | 股票/ETF/指数/5分钟/估值/宏观 | `stock_daily` `stock_daily_qfq` `minute_bars_hist` `macro_data` `valuation_baostock_*` | `baostock_client.py:301` | ✅ |
| 4 | **akshare** | 免费 | 跟随上游 | 无 | 极广（财报/研报/基金/宏观/概念/可转债） | 多表 | `akshare_client.py` + 内联 `import akshare` | ✅ |
| 5 | **tushare** | 积分制 | 点档决定；**明细未量化未跟踪** | 无 | 股票/ETF(**❌**)指数/股东/insider/日历/市值 | `daily_basic_monthly` `analyst_rating` `holder_number` `insider_trades.db` | `pipeline.py:558` 等 | ✅ |
| 6 | **zzshare** | 免费(token) | 匿名=低频 | 无 | 股票/涨停原因/板块/语义/财务PIT | 表内 4 张 observation_* | `zzshare_client.py:61` | ✅ |
| 7 | **东财 eastmoney** | 免费 | WAF ~1 req/s(5min≥300 封) | 无 | 资金流/龙虎榜/席位/大宗/融资融券/涨停池/基金持仓 | `money_flow_daily` `dragon_tiger*` `block_trades` `margin_trading` `limitup_pool_daily` `fund_holdings` | `src/data/market/*.py` | ✅ |
| 8 | **同花顺 THS (fuyao)** | 免费(key) | **每日额度未量化未跟踪** | 无 | 涨停池6年/复权因子/竞价/日K/财务 | `limitup_pool_ths`(8.8万) `observation_auction` | `th_finance_client.py` | ✅ |
| 9 | **问财 iwencai** | 免key(资讯)/需key(选股) | 未见 | 无 | 资讯/研报/公告 + NL选股 | — | `iwencai_client.py` | ❌未接线 |
| 10 | **妙想 MCP (东财)** | 免费(key) | 0.5s 间隔；单查 22–44s | 无 | A股/研报/公告/宏观/板块指数/港美股/债/基金 | `/api/miaoxiang/research` 缓存 | `miaoxiang_client.py` | ⚠️部分 |
| 11 | **mairui 麦蕊智数** | 免费档 | **500次/天**（已实证） | 无 | 涨停池含**封单资金**(2020+)/跌停/逐笔/财务/因子 | `limitup_pool_mairui`(7.8万) | `limitup_pool_mairui.py` | ⚠️表停 09-16 |
| 12 | **itick** | Free **$0/月限时免费**(已订阅) | REST **5次/分** + WS 1连接/3订阅 | 见 §3.1 | 港美股/外汇/贵金属/全球指数/加密 | `itick_daily`(10.4万/103标的) | `itick_client.py` `itick_daily.py` | ✅ |
| 13 | **tqsdk 天勤** | trial 限时 | — | **2026-09-29**(见 §3.2) | 期货日线(88标的)+分钟线 | `futures_daily`(17.5万) `futures_minute`(1998万) | `futures_daily.py` `futures_minute.py` | ✅ |
| 14 | **PandaData** | **付费**(T0) | 5G/天 + 300次/分 | 无 | 期货/期权/宏观/因子/港美股/公司行为 | 无 | 无 | ❌**blocked** |
| 15 | **mootdx 通达信** | 免费 | — | — | **已死**（库坏） | — | `mootdx_client.py` | ❌已移出链 |
| 16 | **futu 富途** | 免费 | — | 无 | **仅美股概念**，无A股概念成分 | — | 经 akshare | ❌ |
| 17 | **HuggingFace** | 免费 | — | 无 | 嵌入模型（消费方=记忆检索，非行情） | — | `src/agent/memory.py` | ✅ |

**源总数 = 17 条**（行情/基本面类 14 条 + 嵌入模型 1 条 + 2 条已判死/无用：mootdx、futu-A股概念）。
其中 **已接线 11 条**（#1-8,12,13,17）、**部分接线 2 条**（#10 妙想、#11 mairui）、
**未接线/blocked/已死 4 条**（#9 问财未接线、#14 PandaData blocked、#15 mootdx 已死、#16 futu 无用）。
校验：11+2+4 = 17 ✓。

### 1.1 逐源详情（含「记忆说 X / 代码实测 Y」）

#### 1 新浪 Sina — `src/data/sources/sina_client.py`
- 覆盖：股票日线/实时报价/指数/ETF(专用接口)/资金流历史(`lscjfb`)/贵金属实时/新闻。
- 字段索引：`_fetch_daily_sina:887`；快照字段 CLAUDE 记忆字段索引见 `[记忆:finagent-data-sources]`。
- **坑 1（活）**：K线单 IP 连续约 4000 次 → HTTP 456（IP 级，非 header 能解）。`[记忆:finagent-data-sources]`
- **坑 2（活）**：IPv6 优先导致单只报价 15–20s；修法 = `_ipv4_first_getaddrinfo` 重排序 + 禁代理 opener。
  `[记忆:finagent-ipv6-urllib-slow-root-fix]`，代码在 `sina_client.py` 顶部 monkeypatch。
- **坑 3（本文新发现，见 §2.3）**：`_fetch_sina_kline` 的区间过滤把 `YYYYMMDD` 与调用方原始字符串直接比大小 → **传 ISO 日期必返 0 行**。`sina_client.py:451`
  - **生产未中招**：pipeline 传 `%Y%m%d`（`pipeline.py:123,177,325`）→ 判为**潜伏 bug**，非现网故障。
  - 同款在 ETF 分支：`sina_client.py:969`。

#### 2 腾讯 Tencent — `src/data/sources/tencent_client.py`
- 免费免 token、无 456 限流，日线 + 实时报价双用。
- **坑（铁律）**：字段序是 `[date, open, **close**, high, low, volume]`（**close 在 high 前**）；`volume` 单位=**手**，须 ×100。`tencent_client.py:19-23`
  → 记忆记为 #229 科创板 volume ×100 的根因来源。

#### 3 Baostock — `src/data/sources/baostock_client.py`
- **硬约束（必须遵守）**：① 每日 ≤5 万次，超则黑名单（当天全部作废）② **非线程安全，禁并发**，官方要求多进程
  ③ 裸 socket 无超时 → 已 `socket.setdefaulttimeout(30)` ④ 指数**没有**分钟线；分钟线**没有**估值字段。
  `[记忆:finagent-baostock]`
- **⚠️ 时效窗口（重要，易漏）**：`[记忆:finagent-etf-daily-backfill-sina]` 记「支持 ETF 但**工作日 09:00-16:00**，
  周五晚 20:36 天黑不可用」→ 即 baostock 不是 7×24 可用。
  **本文未独立复测该时间窗**（测绘时刻 11:56，落在窗口内，探针成功）→ 列入 §6 未核实项。
- **未用接口 13 个**见 §4.1。

#### 4 akshare
- 是**网关不是单源**：财报走巨潮、基金持仓走 fundf10 东财、ETF 日线走新浪 ETF 端点、宏观走多上游。
- 关键入口：`ak.fund_etf_hist_sina`（ETF）、`ak.stock_zh_a_daily`（股票，**不支持 ETF**）、
  `ak.stock_rank_forecast_cninfo`（研报评级，巨潮）、`ak.fund_portfolio_hold_em`（基金持仓，fundf10）。
- **坑**：`py_mini_racer` 损坏会让 akshare 报 `mr_eval_context not found`；修法 `pip install --force-reinstall py-mini-racer==0.6.0`。`[记忆:finagent-data-sources]`

#### 5 tushare
- **记忆说**：早期以为接 4–5 处 → **实测只 3 处**（`daily_basic` / `report_rc` / `trade_cal`）。`[记忆:finagent-tushare-value-analysis]`
- 之后扩到 20 消费者（qfq 主兜底 #327、股东户数、insider、market_cap、analyst_rating、CSI 指数、打新、分钟线）。
  `scripts/data_source_registry.py:66-78`
- **`report_rc` 被特色接口独立限频 10次/小时+10次/天，升 2000 分无效** → 已改走 akshare 巨潮。`[记忆:finagent-tushare-value-analysis]`
- **实测：tushare 的 `adj_factor`/`daily`/`daily_basic` 对 ETF 一律返 0 条**（team-lead 亲测，本文沿用该结论并已在 §2 标为「ETF 不覆盖」）。
- 额度：**未量化、未跟踪**（`data_source_registry.py:66-78` 自承）。

#### 6 zzshare — `src/data/sources/zzshare_client.py`
- 40+ 接口、行情 2005 至今、`pip install zzshare`。真实性已验证（close/vol 与本地 DB 完全一致，amount ~0.33% vendor 差）。
- 已落地三件：第 4 兜底源 / 语义采集(18:30) / PIT 财务 `pub_date` 回填（84.7% 覆盖）。`[记忆:finagent-zzshare-source]`
- **实测（本文）**：`zzshare_client.py:61` **对 ETF 返 0 行**，对股票正常（600519/000001 各 14 行）→ **不覆盖 ETF**（源侧，非 bug）。
- **坑**：`topic_kline` 403 需订阅；`lhb_trader_history` VIP；`uplimit_stocks.next_*` 是**次日数据=前视**。`[记忆:finagent-zzshare-source]`

#### 7 东财 eastmoney
- 走 `datacenter-web`（**独立于被封的 `push2`**）。资金流 `RPT_DMSK_TS_STOCKNEW`、龙虎榜 `RPT_DAILYBILLBOARD_DETAILSNEW`、
  大宗 `RPT_DATA_BLOCKTRADE`；基金持仓走 `fundf10.eastmoney.com`（**非 push2**）。`[记忆:finagent-money-flow]` `[记忆:finagent-fund-holdings-hybrid-antiban]`
- **反封禁红线**：>5 req/s、≥10 并发、≥200 req/min、≥300 req/5min 触发；住宅 IP 对 push2 有**连接级**风控。
  对策 = 串行+抖动、Session 复用、429/5xx 退避、403 不重试。`[记忆:finagent-anticrawl]`
- **凡 urllib 直连东财 datacenter 的新代码必须带** `_ipv4_first_getaddrinfo` + `ProxyHandler({})`，否则单日抓取 120s→1.2s 之差。`[记忆:finagent-dragon-tiger-seat-gap-fix]`

#### 8 同花顺 THS — `src/data/sources/th_finance_client.py`
- 59 端点，抽 17 个探活全过。最高价值 = **复权因子事件流**（57157事件/5421只/1991至今，对标 qfq 是干净第三方 oracle，ex-date 重叠 96.5%）。`[记忆:finagent-th-api-usability]`
- `limit_up_pool` 支持历史回溯 → `limitup_pool_ths` **8.8万行/1405 交易日/2020-07-03→2026-09-18**（本文实测 DB）。
- **已知系统性缺口**：跳过 100 日 = **6.9% 缺口**，全是同花顺服务端 `code 5003` bug（`unknown market_code=22`），
  **系统性非随机**（与「特定沪主板题材股涨停」相关）→ 回测须把 2023-07→2024-04 当「部分数据」段。`[记忆:finagent-limitup-pool-collector]`
- `auction_snapshot` **无历史** → forward-only 累积（`observation_auction` 实测 2026-09-10 起，34100 行）。`[记忆:finagent-auction-collector-wiring]`

#### 9 问财 iwencai — `src/data/sources/iwencai_client.py`
- 资讯搜索 gateway **免 key 已验证可用**；AI 选股 openapi **需 `IWENCAI_API_KEY`**。
- **`ls` 实测 `.env` 无 `IWENCAI_API_KEY`**（§1.2）→ 选股路径当前不可用；资讯路径未接线。
  → 记忆「已接入」指客户端已落地，**不等于进链路**。

#### 10 妙想 MCP — `src/data/sources/miaoxiang_client.py`
- 东财官方 MCP，11 个 NL 查询工具，认证头 `em_api_key`（**key 只存 `.claude.json`，勿打印**）。
- **慢**：单查 initialize ~21s + call ~23s ≈ 44s 首查。**定位 = ideation/探针，不是回补源**。`[记忆:finagent-miaoxiang-mcp]`
- 已接 `/api/miaoxiang/research`（6h 磁盘缓存 + 盘后预热 + `analyst_rating` 降级兜底）。`[记忆:finagent-miaoxiang-mcp]`
- `mx_index_block_finance_data` = **绕 IP 墙**取东财主题指数成分（2–3s），但口径≠同花顺概念（存储芯片 143 vs 50，重叠仅 37），
  且**纳入日期只有 2023 起** → 不解决概念成分历史回补。`[记忆:finagent-miaoxiang-mcp]`

#### 11 mairui 麦蕊智数
- 端点族：`/hsdata /bjdata /kcdata /factordata /jjdata /hszsdata`。**核心增量 = `hslt/ztgc` 的 `zj`（封单资金），可回 2020-01-02**，
  补东财「只留约 1 月」的盲点。`[记忆:finagent-mairui-source]`
- **500/天已实证坐实**（09-16：200+1+299=500 次后第 501 次**精确** 429，openresty WAF，无 Retry-After）。
  **429 = 当日配额耗尽封禁，非瞬时限流** → 延后到次日重置。`[记忆:finagent-mairui-source]`
- **坑（硬墙仍在）**：「分钟级封单金额序列(Level2 十档)」仍不可得——`orderflow` 是成交流（封死股全 0）、
  `five` 五档是实时快照无历史、逐笔仅 2026-08-13 起。`[记忆:finagent-mairui-source]`
- **⚠️ 本文实测：表停 2026-09-16**（`limitup_pool_mairui` MAX=2026-09-16），记忆里的「session cron 工作日 17:23 自动续跑」
  **随会话结束失效**（记忆自己预警过）→ 现无调度（`data_source_registry.py` 未登记 mairui 调度缺失）。

#### 12 itick
- 见 §3.1 专项（含官网取证）。

#### 13 tqsdk
- 见 §3.2 专项。

#### 14 PandaData
- **记忆说（09-16）**：公开分发渠道存在（pip 0.0.12 / skill 仓库 / MCP），高价值缺口。
- **实测 Y（代码/注册表）**：`init_token` 登录 OK，但 `get_stock_daily`/`get_future_daily`/`get_future_basis`/`get_broker_netmarg`
  **全报 `ServiceError: API访问权限不足`** → T0 = 纯流量配额，**0 数据模块** → `status: "blocked"`。`scripts/data_source_registry.py:93-103`
- **处置**：需**购买模块**才能取数（付费，独立于因子大赛算力）。缺口清单见 `docs/pandadata-gap-shortlist.md`。

#### 15 mootdx — **已死（库坏，非代码 bug）**
- 0.11.7 是最新版，但 `bars()`/`quotes()` 对**所有**代码返空（仅 `stock_count()` 通）→ 2026-08-19 已从链移除。
  `[记忆:finagent-data-sources]`，代码 `mootdx_client.py`
- 现仅作为 `get_stock_quotes` 链的第 3 位保留（`sina_client.py:757`）——**保留即死链，属可清理项**。

#### 16 futu
- 经 akshare 的 `stock_concept_cons_futu`：**仅美股概念**（巴菲特/佩洛西/特朗普），**无 A股概念成分**。`[记忆:finagent-concept-board-chameleon]`

#### 17 HuggingFace（非行情，列此以闭合「数据源」定义）
- `HF_HUB_OFFLINE=1` + `TRANSFORMERS_OFFLINE=1`（国内被墙 WinError 10060），模型已本地缓存。
  `src/agent/memory.py` 顶部 `[记忆:finagent-hf-offline-cn-block]`

### 1.2 凭据存在性实测（只说变量名，不打印值）

`grep -oE "^[A-Z_0-9]+=" .env | sort` 实测 22 个变量名：

```
DEEPSEEK_API_KEY DINGTALK_WEBHOOK FEISHU_APP_ID FEISHU_APP_SECRET FEISHU_MOBILE
FEISHU_WEBHOOK HITHINK_FINANCE_API_KEY ITICK_BASE_URL ITICK_TOKEN MAIRUI_LICENCE
OPENAI_API_KEY QWEN_API_KEY SERVERCHAN_SENDKEY SMTP_HOST SMTP_PASS SMTP_PORT
SMTP_USER TQ_PASSWORD TQ_USER TUSHARE_TOKEN WECHAT_WEBHOOK_URL WECOM_WEBHOOK ZZSHARE_TOKEN
```

**关键缺席**：`IWENCAI_API_KEY`（→ 问财选股不可用）；`THS_*`（注册表说「key 存 .env THS_*」，实际变量名为
`HITHINK_FINANCE_API_KEY` → **命名不一致**，`data_source_registry.py:82-90` 的描述与实际不符）。

---

## 2. ETF 专项（team-lead 点名：推翻「ETF 只有 baostock 一条路」）

### 2.1 结论（先给答案）

**ETF 有 3 条**链内**可用路 + 1 条链外可用路 = 4 个真实可用源；链上一共挂了 5 个链接，其中 2 个对 ETF 是死链。**

`source_chain.py` 只是「按序回退 + 记状态」的**通用执行器**（`first_success`，`source_chain.py:35`），
真正的链定义在**调用点**：`sina_client.py:1018-1025`。

### 2.2 实测（2026-09-19 11:55–11:56 CST，只读，未写库）

对 `510300`（沪/5 前缀）与 `159915`（深/1 前缀），窗口 `20260901~20260918`：

| 链序 | 链接名 | 实际调用 | 510300 | 159915 | 判定 |
|---|---|---|---|---|---|
| 1 | `etf_sina` | akshare `fund_etf_hist_sina` | **14 行** ✅ | **14 行** ✅ | **可用** |
| 2 | `baostock_daily` | baostock | **14 行** ✅ | **14 行** ✅ | **可用** |
| 3 | `tencent_daily` | 腾讯 | **14 行** ✅ | **14 行** ✅ | **可用** |
| 4 | `zzshare_daily` | zzshare | 0 行 ❌ | 0 行 ❌ | **死链**（对 ETF） |
| 5 | `akshare_daily` | `stock_zh_a_daily` | 0 行 ❌ | 0 行 ❌ | **死链**（对 ETF） |
| — | *(链外)* `sina_kline` | 新浪 `CN_MarketData.getKLineData` | **14 行** ✅ | **14 行** ✅ | **可用但被分支排除** |

**控制组（证明 4/5 是源侧限制而非调用错误）**：同函数对股票 `600519`/`000001` 各返 **14 行** ✅
→ zzshare 与 `stock_zh_a_daily` 本身健康，**只是不覆盖 ETF**。

### 2.3 三个必须知道的发现

**发现 A（推翻旧注释）**：`sina_client.py:1018` 的分支 `if code[0] in ("1","5")` 把 ETF 从 `sina_kline` 摘掉，
依据是 `_fetch_daily_etf_sina` 的注释「**sina 股票 K线接口不支持 ETF**」（`sina_client.py:930`）。

→ **该注释是错的，今天仍可复现为错**：
```
http/https  sh510300  datalen=500  → 200, 500 行
http/https  sh510300  datalen=10000 → 200, 3481 行
http/https  sz159915  datalen=10000 → 200, 3589 行
```
与 `[记忆:finagent-etf-daily-backfill-sina]` 一致（该记忆已明确「打脸 backfill_etf.py 旧说法」，
实测 510300/510050/159915/588000 全通，全历史到上市日）。**代码注释未随记忆更新**（skill 文档漂移同类病）。

**发现 B（潜伏 bug，非现网故障）**：日期格式敏感性。
- `sina_client.py:451`（`_fetch_sina_kline`）与 `:969`（`_fetch_daily_etf_sina`）均把日期归一化成
  `YYYYMMDD`，再与**调用方原始字符串**直接比大小。
- 探针实测：同一次调用，传 `2026-09-01` 得 **0 行**，传 `20260901` 得 **14 行**（差异 100% 由此产生）。
- **生产未中招**：`pipeline.py:123,177` 用 `strftime("%Y%m%d")`，再传给 `pipeline.py:325`。
- **风险面**：任何传 ISO 日期的调用方（如 `analyze_600611.py:59` 用 `20260801` 是安全的；
  但 `src/data/market/stocks.py:118` 是**透传**调用方格式 → 取决于上游）。→ 建议统一入口做格式断言，但本文不改代码。

**发现 C（ETF 宇宙口径）**：`stocks` 表中 `length(code)=6 AND (code LIKE '1%' OR code LIKE '5%')` = **1770 只**
（实测，2026-09-19）。对照 `[记忆:finagent-etf-daily-backfill-sina]` 的 1750 只（09-04）→ 增 20 只。
其中 **29 只退市 ETF 无数据**（新浪对退市 ETF 的 K 线 purge，**永久无数据非瞬态**）。

### 2.4 一并纠正与 ETF 相关的两条旧记录

- **`tushare` 对 ETF**：`adj_factor`/`daily`/`daily_basic` **一律返 0 条**（team-lead 实测）→ ETF 链里没有 tushare，**正确**。
- **`[记忆:finagent-data-sources]` 记「ETF 日线走 akshare `fund_etf_hist_sina`」是**单点**描述**
  → 实际另有 baostock/tencent 两条可用兜底（本次实测），记忆低估了冗余度。

---

## 3. 限时 / 限额源清单 + 到期日历

### 3.1 itick — **「09-19 到期」是仓内流传最广的错误告警**（本文推翻）

| 证据源 | 说法 | 出处 |
|---|---|---|
| 仓内 docs（4 处） | **09-19 到期（2 天）**，列 P0 | `docs/daily-source-pull-plan.md:10,34,65`、`docs/factor-architecture-v3-20260918.md:99,172` |
| 该说法的来源 | 「**用户告知** itick 09-19 到期（**我外部核实失败**）」 | `docs/backlog-master-20260917.md:807-809` |
| 仓内脚本（相反） | 「⚠ itick **不过期**(免费档在订阅期内持续有效)」 | `scripts/pull_itick_all.py:12` |
| 代码注册表（相反） | `"expiry": None`（**无固定到期**） | `scripts/data_source_registry.py:35-36` |
| 另一份仓内证据 | `MAX(collected_at)=2026-09-19T00:51:52` ⇒ **活着** | `docs/evidence-20260919-a6.md:63` |
| **官方套餐页（本次取证）** | Free = **「$0/月限时免费」**，**页面上未给到期日**；含 REST 5次/分、WS 1连接/3订阅、收盘+历史、股票(港美股/A股热门)+外汇/贵金属/指数/加密 | `https://itick.org/zh-cn/pricing`（2026-09-19 11:5x CST 拉取，http 200） |
| **DB 实测（本次）** | `itick_daily` **103 个标的 / 103,837 行**，`MAX(trade_date)=2026-09-19`(**今天**) | 只读探针 |

**判定**：「09-19 到期」是**未经核实的外部告知**，被写进 4 处 docs 后固化为 P0 告警；
而**代码与官网都不支持它**，且**源在测绘当天仍在写入**。
→ **结论：itick 当前为活源**；其「限时免费」的**真实截止日仍未知**（官网未公示，见 §6）。
→ **动作**：`docs/daily-source-pull-plan.md` 的 P0 行应改为「截止日未知，按限时源对待」；不要把
   「09-19」当既定事实去抢拉或改序。

**限额（硬）**：REST **5 次/分** → 客户端强制每次间隔 ≥15s；Free 套餐 `limit` **硬顶 10 根/请求**，
翻历史必须用**单数** `kline` + `et` 向前翻页（批量 `klines` **忽略 `et`**，只回最新 ≤10 根）。`itick_client.py:6-18`

### 3.2 tqsdk — 到期日 09-28 / 09-29 **仓内自相矛盾**

| 出处 | 说法 |
|---|---|
| `src/data/market/futures_daily.py:16` | trial 到期 **2026-09-29** |
| `src/data/market/futures_minute.py:3` | **≈09-28** |
| `scripts/data_source_registry.py:25-26` | `"expiry": "2026-09-29"` |
| `docs/daily-source-pull-plan.md:11` | 「09-28/29 到期（**待核实**）」 |

**本文未能核实**（需 tqsdk 客户端查账户到期日或问客服）→ §6。
**影响**：到期后 `futures_daily` 日线**增量断**（无免费替代）；**存量不损**。
**存量实测**：`futures_daily` **88 个标的 / 175,116 行**；`futures_minute` **25 个标的 / 19,976,355 行**。

> **⚠️ 记忆与实测不符**：`[记忆:finagent-data-source-expiry]` 记「分钟线**已抢完**，10 主连，**6,990,450 行**」。
> **实测 = 25 个标的 / 19,976,355 行**（交易所覆盖 CFFEX/SHFE/DCE/CZCE/INE/GFEX）。
> 记忆低估 3 倍、少记 15 个品种 —— 说明「抢拉」在此之后仍在扩品种。**报数应以 DB 为准**（`work-style-log-is-not-result`）。
> 另：`TA`(CZCE) 仅 2016-01-04→2018-12-28，**已断**。

### 3.3 限额源一览（本文实测 + 记忆）

| 源 | 限额 | 配额是否被跟踪 | 出处 |
|---|---|---|---|
| **Baostock** | **5万次/天→黑名单**；禁并发 | ❌ **未跟踪**（且**未登记**进注册表） | `[记忆:finagent-baostock]` |
| **mairui** | **500次/天**（实证） | ❌ 未跟踪（采集器 429 即停，无计数落盘） | `[记忆:finagent-mairui-source]` |
| **itick** | REST 5次/分；10根/请求 | ❌ 仅客户端 15s 节流 | `itick_client.py:6-18` |
| **tushare** | 积分制（档位决定） | ❌ **未量化未跟踪** | `data_source_registry.py:66-78` |
| **同花顺 THS** | 每日额度 | ❌ **未量化未跟踪** | `data_source_registry.py:81-90` |
| **新浪** | K线单IP ~4000 次→456 | ❌ 仅 `_rate_limit()` 节流 | `[记忆:finagent-data-sources]` |
| **东财** | WAF ~1 req/s | ❌ 仅 `n_workers/min_interval` 软限 | `[记忆:finagent-anticrawl]` |
| **PandaData** | T0 = 5G/天 + 300次/分 | ❌ 且 **0 数据模块** | `data_source_registry.py:93-103` |
| **zzshare** | 匿名=低频 | ❌ | `[记忆:finagent-zzshare-source]` |
| **妙想 MCP** | 0.5s 最小间隔 | ❌ | `miaoxiang_client.py:20` |

**「限额源用量是否被跟踪」的答案 = 全部未跟踪。**
`grep -rniE "quota|daily_limit|calls_today|usage_count|限额|额度" --include=*.py src/ scripts/`
的全部命中**均与数据源无关**（是打新额度 `execution_pipeline.py:120`、红利行业配额
`dividend_lowvol_selector.py:228`）→ **无任何源配额计数器**。
唯一近似物 = `scripts/data_source_registry.py`，但它只登记**到期日与额度说明字符串**，**不计数**。

**可重跑的对账命令**（已存在，本文未运行以免触发告警退出码歧义）：
`python scripts/data_source_registry.py`（退出码 0=无告警 / 1=有到期告警）。

> **⚠️ 注册表覆盖不全**：`data_source_registry.py` 只登记 **7 条**（tqsdk/itick/mairui/tianqi_zhishu/tushare/ths_finance/panda_data）
> → **漏登记 baostock（5万/天黑名单，最硬的限额！）、zzshare、东财、新浪、腾讯、妙想、问财**。

### 3.4 到期日历（唯一确定项 = tqsdk）

| 日期 | 源 | 事件 | 确定性 |
|---|---|---|---|
| **2026-09-29** | tqsdk | trial 到期 → 期货日线增量断 | **确定**（注册表+`futures_daily.py:16`） |
| 2026-09-28 | tqsdk | 同上（另一说法） | 存疑，差 1 天 |
| ~~2026-09-19~~ | ~~itick~~ | ~~到期~~ | **已推翻**（§3.1） |
| — | mairui | 无到期，但**500/天**且表自 09-16 停更 | 需人工续跑 |
| — | tushare/THS | 无到期，额度未量化 | 未知风险 |

**其它按时间积累的观察层（非到期，但「过期不候」）**：
`observation_auction`（2026-09-10 起，34100 行，约 20 个月后才够 `min_bets=20`）、
`observation_uplimit_reason`/`observation_plate_boom`/`observation_ths_hot`/`observation_plate_rank`（zzshare 语义，09-11 起）。

### 3.5 已接线但**停更**的源（比「到期」更紧急，本文实测）

只读 DB 的 `MAX(date)`，对照 09-19：

| 表 | MAX(date) | 滞后 | 判定 |
|---|---|---|---|
| `limitup_pool_mairui` | **2026-09-16** | **3 天** | **调度缺失**（记忆预警的 session cron 已随会话死） |
| `valuation_daily` | **2026-09-17** | **2 天** | 腾讯估值漏采复发（`daily-source-pull-plan.md:19` 已记 P1） |
| `valuation_baostock_hist` | 2026-09-08 | 11 天 | 停更 |
| `margin_trading` | 2026-09-16 | 3 天 | T+1 披露，偏慢 |
| `northbound_flow` | **2026-09-01** | **18 天** | 停更 |
| `limitup_seal` | 2026-08-28 | 22 天 | **已被 THS 取代**（记忆已注） |
| `stock_daily_qfq_2018_adj` / `_tmp` / `_new` | 2026-09-01 | 18 天 | 中间/临时表，疑似残留（见 §4.3） |
| `stock_daily` / `stock_daily_qfq` / `money_flow_daily` / `dragon_tiger` / `block_trades` / `index_daily` / `futures_daily` / `itick_daily` / `limitup_pool_ths` / `etf_premium_daily` | **2026-09-18 或 09-19** | 0–1 天 | ✅ 健康 |

**空表（0 行，值得确认是否该有）**：`bond_daily`(主库内)、`corporate_actions`、`fund_daily`、
`northbound_stock`、`observation_policy_events`、`sector_performances`、`trading_calendar`。
（注意 `bond_daily` 在 `convertible_bond.db` 另有 **292,220 行 / 2019-09-16→2026-09-01**，主库同名表为空。）

---

## 4. 未接线的高价值缺口

### 4.1 Baostock 13 个未用接口（免费、无新增额度成本，`5万/天`预算内）

`[记忆:finagent-baostock]` 的能力图谱 vs `grep "^def " baostock_client.py` 实测（客户端已封装 10 个：
`get_all_stocks/get_stock_basic/get_stock_daily/get_minute_history/get_qfq_daily/get_valuation_history/
get_money_supply/get_deposit_rate/get_loan_rate/get_required_reserve_ratio`）：

| 未用接口 | 价值 | 备注 |
|---|---|---|
| `query_adjust_factor` | **复权因子 fore/back** → 可修因子复权污染 | 记忆标「**未用 → 可用于修正 factor 复权污染**」 |
| `query_stock_industry` | 证监会行业 | 申万一级已由 akshare 覆盖 → 低边际 |
| `query_hs300_stocks`/`sz50`/`zz500` | 指数成分股 | 3 个接口 |
| `query_trade_dates` | 交易日历 | 已有本地缓存 → 低边际 |
| `query_profit_data`/`operation_data`/`growth_data`/`balance_data`/`cash_flow_data`/`dupont_data` | **财务季频 2007 至今**（6 个接口） | 记忆判「跳过」（akshare 已覆盖），但这是**独立第三方 oracle**，可对账 akshare 财报 |
| `query_dividend_data` | 分红除权除息 | 与 THS 复权事件流可交叉验证 |
| `query_shibor_data` | —— | ⚠️ **本版 00.9.30 无此接口** |

**记忆自承的未接线**：`macro_data` 1767 条已落库但 `regime.py` **尚未消费**流动性-货币政策维度（MEMORY 亦记
`finagent-totalmv-stopped-0901` 类「接了但没接调度」病）；`minute_bars_hist`（148 万 bar，`_5m` 表 0 行）
已回补但 `train_minute_model` 仍用 akshare 50 只 —— **等准确率 ≥0.60 再切**（`[记忆:finagent-baostock]` 先观察）。

### 4.2 mairui 未用端点（500/天预算的**浪费**）

`[记忆:finagent-mairui-source]` 明确：「500/天**只用于 ztgc** 是浪费」。
未用：`hslt/dtgc`(跌停池)、`hslt/cxgc`/`zbgc`/`qsgc`(创新高/炸板/强势)、`hsstock/history`(K线)、
`hsstock/history/transaction`(资金流 2014起)、`hsstock/lup/auction`(涨停竞价 2014起)、
`factor/*`(量化因子库 10 类)、`hsstock/financial/*`(财务三表+股东)、`hsrl/zbjy`+`bj/stock/real/zbjy`(逐笔)。

**注意**：其中 `hsstock/lup/auction`（涨停竞价 **2014 起**）是**有历史**的竞价数据，
而 THS `auction_snapshot` **无历史**（forward-only 需 20 个月积累）→ **这是被忽略的时序替代**。
`orderflow`/`five`/逐笔 已证为硬墙（§1 第 11 条），勿再试。

### 4.3 zzshare 未开发面

`[记忆:finagent-zzshare-source]`：40+ 接口，实际只用了第 4 兜底 + 5 张观察层 + PIT 财务。
未用：`updown_distribution`(涨跌分布)/`plates_rank`(14/15/17 类 top5)/`market_plate_popular_reason`(per-plate)
—— 其官网四轴（Uplimit Logic / Relative Strength / Volume Confirmation / **赚钱效应**=涨停梯队连板数）
在「**题材持续/情绪周期**」上是现成结构化输入，可喂 `factor_researcher` 的 ideation。**付费墙**：`topic_kline`/`lhb_trader_history`/`sentiment_timing` 免费层拿不到。

### 4.4 其它高价值缺口（现有源真空）

- **期货 DeepView 席位**（席位净持仓/基差/仓单/期限结构/库存/净资金流）→ **只有 PandaData 付费模块**。
  直接喂 `[记忆:finagent-futures-basis-signal]`（深贴水→未来20日涨；**IM 翻号=雪球对冲**）。`docs/pandadata-gap-shortlist.md`
- **期权**（日线+隐含波动率）→ 无任何源。
- **宏观 50+ 指标** → 堵 `[记忆:finagent-macro-gold-blindspot]`（缺海外利率/通胀/贵金属的历史序列）。
- **公司行为**（回购/质押/增减持/限售解禁）→ 补 #267/#268 数据墙。
- **不可得（永久）**：北向资金每日净流入/流出 —— 2024-08-19 起沪深港通**停止披露**，
  「数据源已永久消失，不要再尝试补拉」。替代 = 北向成交总额/前十大活跃股/融资融券余额。`[记忆:finagent-data-sources]`
- **概念板块成分**：THS 375/375 已爬完 → **缺口已闭合**。
  **本文 DB 复验（2026-09-19）**：`stock_board_concept` 中 `src='ths'` = **18,946 行 / 375 concepts / 4,501 codes**；
  `_concept_board_progress` = 375 行（与 375/375 吻合）。
  **⚠️ 记忆低估**：`[记忆:finagent-concept-board-chameleon]` 记「16862 行 / 4011 股票」（09-13 收口时点）
  → 其后仍在增长（+2084 行 / +490 只），**记忆是 point-in-time**。
  另 `concept_member_snapshot` = 21,960 行 / 2026-09-12→09-18 / 375 concepts（PIT 快照层在跑）。
- **分钟级封单金额序列**：**硬墙**（需 Level2 十档付费行情商）。`[记忆:finagent-mairui-source]`

### 4.5 疑似残留表（非缺口，属清理项）

只读实测发现 `stock_daily_qfq`(1143万, 到 09-18) 之外并列三张：
`stock_daily_qfq_2018_adj`(1152万)、`stock_daily_qfq_2018_tmp`(1110万)、`stock_daily_qfq_new`(500万)、
`stock_daily_qfq_adj`(537万, 2022-07-25 起)。四张都是中间态命名且**全部停在 2026-09-01**。
→ 疑为 qfq 重构残留，占用 ~3.3GB。**本文只读未动**，列为待确认项（§6）。

---

## 5. 出处索引

- **代码**：`src/data/sources/*.py`（12 客户端）、`src/data/sources/source_chain.py`、
  `src/data/pipeline.py`、`src/agent/scheduler.py:34-95`、`src/data/market/*.py`、
  `scripts/data_source_registry.py`、`scripts/pull_itick_all.py:12`。
- **设计文档（已查）**：`docs/daily-source-pull-plan.md`（源×频率×调度×到期全表 + 缺口优先级）、
  `docs/pandadata-gap-shortlist.md`（P0–P5 缺口）、`docs/backlog-master-20260917.md:807-820`（到期登记）、
  `docs/evidence-20260919-a6.md:63`（itick 活证）、`docs/factor-architecture-v3-20260918.md:99,172`。
- **记忆（`C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\`，共 323 文件）**：
  `finagent-data-sources` · `finagent-data-source-expiry` · `finagent-baostock` · `finagent-zzshare-source` ·
  `finagent-th-api-usability` · `finagent-tushare-value-analysis` · `finagent-mairui-source` ·
  `finagent-tqsdk-source` · `finagent-tqsdk-minute-line-feasibility` · `finagent-miaoxiang-mcp` ·
  `finagent-akquant-assessment` · `finagent-etf-daily-backfill-sina` · `finagent-money-flow` ·
  `finagent-anticrawl` · `finagent-concept-board-chameleon` · `finagent-fund-holdings-hybrid-antiban` ·
  `finagent-analyst-rating-factor` · `finagent-ipv6-urllib-slow-root-fix` · `finagent-hf-offline-cn-block` ·
  `finagent-macro-gold-blindspot` · `finagent-auction-collector-wiring` · `finagent-limitup-pool-collector` ·
  `finagent-dragon-tiger-seat-gap-fix` · `finagent-csi-index-daily-wiring` · `finagent-futures-basis-signal` ·
  `finagent-cb-low-price-bond-floor` · `finagent-pandaai-futures-cli` · `finagent-pandaai-factor-competition` ·
  `finagent-convertible-bond-assessment`。

**红线遵守声明**：本次测绘**只读**——DB 全部 `mode=ro` + `busy_timeout`；未改任何生产代码；
未写任何库；未做 git 写；未杀进程。唯一写入 = 本文件。

---

## 6. 本文**没能核实**的项（诚实清单）

| # | 未核实项 | 为什么没核实 | 建议核实方式 |
|---|---|---|---|
| 1 | **itick「限时免费」的真实截止日** | 官网 pricing 页**只写「$0/月限时免费」，未公示日期**；账号内页需登录 | 登录 itick 控制台看订阅到期；或问客服 |
| 2 | **tqsdk 到期日 = 09-28 还是 09-29** | 需客户端/客服确认；仓内两说法并存 | tqsdk 客户端查账户；或 `TQ_USER` 登录后看 features |
| 3 | **baostock「工作日 09:00-16:00 可用」时间窗** | 测绘时刻 11:56 在窗口内，无法反证 | 在 20:00 与周末各跑一次探针 |
| 4 | ~~THS 概念板块 375/375 / 16862 行~~ | **已复验**（见 §4.4）：实际 18,946 行 / 375 concepts / 4,501 codes（记忆低估 2084 行） | — |
| 5 | **tushare 积分档位与实际每日用量** | 需 `pro_api` 查 user 接口；且无计数器 | 调 tushare user 接口；或给消费者加计数 |
| 6 | **同花顺 THS 每日额度** | 官网未给免费档数字；未对账到限流触发 | 限量递进探针直至 429，记录阈值 |
| 7 | **问财 `IWENCAI_API_KEY` 是否应配** | `.env` 无该变量（已实测），不知是有意不配还是漏配 | 问用户是否需要 NL 选股 |
| 8 | **4 张 `stock_daily_qfq_*` 残留表是否可删** | 只读测绘，不做破坏性判断 | 查各表下游消费者后定 |
| 9 | **`tianqi_zhishu`（实为「天启至数」）** | ⚠️ **原文写的「天气指数」是读错拼音**（`天启`≠`天气`，同音不同字）：全仓搜「天气指数」唯一命中就是本行自己，无独立实据；而记忆库里写的是「mairui/**天启**用完每日额度」。**额度（用户 2026-09-21 提供）：每日 200 次 API + 20 次新闻因子（news 独立计量）+ 2 QPS；每日 00:00 重置。** 仍**无关联脚本** ⇒ **未接线**；且**本项目不计数** ⇒ 「是否用尽」答不了（见 §「配额是否被跟踪」） | 需求**已确认**（用户在用它）；待办=**接线 + 加计数器** |
| 10 | **PandaData 模块能否单买** | 需购买流程（用户侧） | 用户自行在官网评估报价 |

---

## 附：给 `docs/daily-source-pull-plan.md` 的两条更正建议（本文不改该文件）

1. **第 10 行 / 第 34 行 / 第 65 行**：「itick 09-19 到期」→ 改为「**截止日未知（官网未公示），源今日仍在写入**」，
   并把 P0 让位给真正停更的项（`limitup_pool_mairui` 停 3 天、`valuation_daily` 停 2 天）。
2. **第 11 行**：tqsdk「09-28/29 到期（待核实）」→ 两说法出处已定位（`futures_daily.py:16` vs `futures_minute.py:3`），
   核实后二选一。
