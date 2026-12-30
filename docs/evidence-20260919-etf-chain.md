# ETF 数据链改造 + 反爬防封 + 备用源 — 实测取证

- **取证时刻**：2026-09-19 12:10 ~ 12:25 (+0800)，**周六**（非交易日，避开盘中写入）
- **执行者**：数据源工程师（任务 ① ETF 链改造 + 反爬防封 + 备用源）
- **红线遵守**：未改交易路径（`paper_broker`/`trading_daemon`/`execution_*` 一行未碰）；未打印任何密钥/token/licence（itick 探测只报 `code=401 msg=auth failed`，token 仅以**键名 + 位置 + 长度**形式出现在本文 ❹ 节）；DB 一律 `?mode=ro` 只读；无 git 写；源码改动全部用 `Edit`；已跑全量 `pytest tests/ -q` = **460 passed**。
- **被测文件**：`src/data/sources/sina_client.py`（改前 1196 行 → 改后 1519 行）
- **探针脚本**（只读，可复跑）：`_probe_etf_chain_0919.py`、`_probe_backup_sources_0919.py`、`_verify_guard_fails_on_old_code.py`

---

## ⓿ 先纠前提（任务书里 4 条与实测不符）

任务书的背景「已实测，直接用」，其中 4 条经本次实测**不成立或不复现**。先纠，再谈方案。

| # | 任务书原话 | 实测 | 证据 |
|---|---|---|---|
| P1 | 「akshare `fund_etf_hist_sina` 会为**从未有数据**的代码卡 **15-23s**」 | **不复现**。6 个从不存在的 ETF 代码实测 **0.25~1.0s**；退市 ETF（510331/510361/510860/159846）**0.52~0.69s** | `_probe_etf_chain_0919.py`；记忆 `finagent-data-sources:33` 写于 2026-08-23，**记忆说 15-23s / 实测 0.25~1.0s** |
| P2 | 「约 100 个从未有数据的代码每天都会进 `_need`」 | **已不成立**。`pipeline.py:243` 加了 `delist_date IS NULL` 过滤，100 只退市 ETF **已被排除**在日线宇宙外；实测 `_need` 缺号 = **0** | 只读 SQL：universe 6891 只，2026-09-18 有行 **6891/6891**，缺号 0 |
| P3 | 「`zzshare_daily`(实测 0 行)」 | 成立，但对 ETF 的结论要加重：**6/6 全 0 行**，且其中一次 **18.13s 超时** | `_probe_etf_chain_0919.py` 输出 `510331 zzshare 0行/18.13s` |
| P4 | 「东财 `fund_etf_hist_em` 反爬 blocked」 | **只对长区间成立**。短窗 20260801–20260918 → **35 行 / 0.46s 正常**；长窗 20160101– → `ConnectionError: RemoteDisconnected` | `_probe_backup_sources_0919.py` + 直测；**记忆说 blocked / 实测区间相关** |

**附带纠一处**：任务书说 baostock 约束是「**工作日** 09:00-16:00」。实测 **周六 12:20 可用**（510300 1 行 / 2.36s 含 login、159915 1 行 / 0.08s）；真正的约束是**时刻**不是星期 —— 09-18 生产日志在 **17:04 / 17:14 / 17:24** 三度 `10002007 网络接收错误` 熔断（每 600s 重犯一次）。**盘后 17:0x 才是它宕机的窗口，而那正是生产的采集窗口。**

---

## ❶ 现链 vs 建议链（逐位给理由）

### 现链（改前，`sina_client.py:1018-1025`）

| 位 | 源 | host | 实测（单日 / 全历史） |
|---|---|---|---|
| 0 | `etf_sina` = akshare `fund_etf_hist_sina` | `finance.sina.com.cn/realstock` | 1 行 / 0.57~1.08s；2604 行 / 0.46~0.55s |
| 1 | `baostock_daily` | baostock.com | 1 行 / 0.08~2.36s（**17:0x 宕机**） |
| 2 | `tencent_daily` | `ifzq.gtimg.cn` | 1 行 / 0.23~0.30s |
| 3 | `zzshare_daily` | `api.zizizaizai.com` | **0 行**（一次 18.13s 超时） |
| 4 | `akshare_daily` = `stock_zh_a_daily` | — | **0 行**（ETF 报 `'date'` / `No value to decode`） |

**现链的结构性问题**：位 0/1/2 里，位 0 是**唯一**被 akshare 专用 ETF 端点服务的源；而任务的根因（`sina_client.py:1018` 把 sina 排除在 ETF 之外）意味着 **`money.finance.sina.com.cn` 这条 host 在 ETF 链里完全缺席** —— 它本来是个可用源（记忆 `finagent-etf-daily-backfill-sina` 记了，09-04 用它回补 1721/1750 只、146 万行）。

### 建议链（已落地）

| 位 | 源 | host（**封禁面**） | 进链理由（全部实测） |
|---|---|---|---|
| 0 | **`etf_snapshot_em`**（新增）<br>东财全市场快照 `ak.fund_etf_spot_em()` | **`push2delay.eastmoney.com`**<br>（实测读的是 akshare 源码，**不是** WAF 敏感的 `push2`） | **1 次调用（内部 16 页）覆盖 1621 只 ETF / 27.2s**。请求数 **1670 → 16（÷104）**，ETF 段 **~30min → ~96s**。见 ❸ 批量优先。**只在单日请求时入链**（它只有一个交易日）。 |
| 1 | **`etf_sina_native`**（新增）<br>`CN_MarketData.getKLineData` | `money.finance.sina.com.cn` | 与位 2 **不同 host ⇒ 真独立源**（不是同 host 重试）。单日 0.27~0.62s；**无数据代码 0.27~0.30s，比位 2 的 0.52~0.69s 失败更快**。无 `py_mini_racer` 依赖（该 dll 曾两次损坏，见记忆 `finagent-data-sources`）。 |
| 2 | `etf_sina`（保留） | `finance.sina.com.cn/realstock` | **保留的唯一理由是 host 多样性**：sina 全域封禁时位 1/2 会一起死，它在另一面。且它能给全历史（2604 行），不受 `datalen` 约束。 |
| 3 | `baostock_daily` | baostock.com | 独立 socket + 真实 `amount`/`turnover`。**不能放更前**：09-18 生产 17:0x 实测宕机 3 次熔断；放太前等于让盘后采集踩一个已知会倒的源。 |
| 4 | `tencent_daily` | `ifzq.gtimg.cn` | 单日最快（0.23~0.30s），排它是因为下面这个坑。 |
| 5 | `zzshare_daily` | `api.zizizaizai.com` | **对 ETF 恒 0 行（6/6）**。建议**从 ETF 链移除**，见 ❹。 |
| 6 | `akshare_daily` | — | **对 ETF 恒 0 行**。建议**从 ETF 链移除**，见 ❹。 |

**为什么位 1 在位 2 之前（而非互换）**：两者都是 sina，真正的区别是「失败多快」。无数据代码位 1 **0.27~0.30s** vs 位 2 **0.52~0.69s** —— 位 1 放前面，那些走到第二位的代码平均省 ~0.3s；而成功路径由位 0 包办，位 1 几乎不被触达。**代价 ~0，收益是次要路径更快收敛。**

**为什么位 0 是「条件入链」而不是「永远在第 0 位」**：它只有一个交易日。若多日请求也让它在链里被拒绝，`source_chain.record` 会记一次 **fail** ⇒ 源健康度里 `etf_snapshot_em` 出现大量**假失败**（设计性拒绝 ≠ 源坏了），**而这套统计正是用来观测封禁的**。

### 正确性前提：改链前先验「四个源给的是同一个数」

改链只保证更快，**不保证数值不变**。故先做交叉源对账（2026-09-18 收盘，6 只 ETF）：

| code | `sina_native` | `tencent` | `baostock` | 三者一致? |
|---|---|---|---|---|
| 510300 | 4.582 | 4.582 | 4.582 | ✅ |
| 159915 | 3.391 | 3.391 | 3.391 | ✅ |
| 588000 | 1.744 | 1.744 | 1.744 | ✅ |
| 510050 | 2.975 | 2.975 | 2.975 | ✅ |
| 159919 | 4.781 | 4.781 | 4.781 | ✅ |
| 512880 | 1.057 | 1.057 | 1.057 | ✅ |

成交量同样逐位吻合（如 510300 = 629,721,100 股，`sina_native` 629,721,123 —— 差 23 股是浮点尾数，DB 取整）。**结论：三个源口径一致，改序不引入数值漂移。**（`sina` 原生与 baostock 同为**不复权**，记忆 `finagent-etf-daily-backfill-sina` 已用 600519 2016-01-04 close=210.02 两源吻合验证。）

---

## ❷ 实测每条的耗时/覆盖率

### 单日取数 20260918..20260918（生产形态，8 只样本）

| code | 类型 | `sina_native` | `ak_etf_sina` | `tencent` | `zzshare` |
|---|---|---|---|---|---|
| 510300 | 存续 | 1行 / 0.45s | 1行 / 1.08s | 1行 / 0.30s | 0行 / 0.63s |
| 510050 | 存续 | 1行 / 0.35s | 1行 / 0.57s | 1行 / 0.29s | 0行 / 0.92s |
| 588000 | 存续 | 1行 / 0.36s | 1行 / 0.65s | 1行 / 0.27s | 0行 / 0.54s |
| 159915 | 存续 | 1行 / 0.36s | 1行 / 0.63s | 1行 / 0.23s | 0行 / 0.61s |
| 510331 | 退市·0行 | 0行 / 0.27s | 0行 / 0.54s | 0行 / 0.30s | 0行 / **18.13s** |
| 510361 | 退市·0行 | 0行 / 0.30s | 0行 / 0.52s | 0行 / 0.23s | 0行 / 0.58s |
| 510860 | 退市·有行 | 0行 / 0.42s | 0行 / 0.65s | 0行 / 0.25s | 0行 / 0.56s |
| 159846 | 退市·有行 | 0行 / 0.28s | 0行 / 0.69s | 0行 / 0.24s | 0行 / 0.58s |

**退市 ETF 全源返 0 行** ⇒ 不是 sina 单独 purge，是标的本身无当日行情（正确缺失）。

### 全历史取数 20160101..20260918

| code | `sina_native`（datalen=500） | `ak_etf_sina` |
|---|---|---|
| 510300 | **500 行** / 0.36s（**截断**） | 2604 行 / 0.46s |
| 510050 | **500 行** / 0.62s（**截断**） | 2604 行 / 0.51s |
| 588000 | **500 行** / 0.50s（**截断**） | 1420 行 / 0.46s |
| 159915 | **500 行** / 0.55s（**截断**） | 2603 行 / 0.54s |

### `datalen` 上限实测（`CN_MarketData.getKLineData`，sh510300）

| datalen | 返回行数 | 最早日期 | 耗时 |
|---|---|---|---|
| 500（**改前硬编码**） | 500 | — | — |
| 1000 | 1000 | 2022-08-08 | 0.42s |
| 2000 | 2000 | 2018-06-27 | 0.53s |
| **5000** | **3481** | **2012-05-28**（上市日起） | **0.64s** |
| 10000 | 3481 | 2012-05-28 | 0.64s |

⇒ 服务端封顶 ~5000。**改前 `datalen=500` 是硬编码，回补调用方拿到的是静默截断的尾部序列**（这正是数据层普查 #106 记的 `datalen=500(:404)`）。已修。

### 腾讯 `datalen` 的**静默**上限（重要坑，未修，见 ❹）

| datalen | 返回行数 |
|---|---|
| 320 | 320 |
| 500 | 500 |
| 1500 | **640**（已不足） |
| **2740** | **0 行（不报错）** |

`tencent_client.get_stock_daily` 按区间推算 `datalen`（`:75`），**任何 >~1500 自然日的回补窗口会让它静默返 0 行**，调用方看到的是「无数据」。单日路径不受影响（datalen=10）。

### 覆盖率（只读 SQL，2026-09-19 12:0x）

| 指标 | 值 |
|---|---|
| 日线宇宙（`stocks`，非北交所/非B股，`delist_date IS NULL`） | **6891** |
| 2026-09-18 有 `stock_daily` 行 | **6891 / 6891（100%）** |
| ETF 宇宙（6 位且 `1%`/`5%`） | 1770 |
| 其中已退市 | 100（**29 只零行**，与记忆 `finagent-etf-daily-backfill-sina` 记的「29 失败=全退市 ETF」逐只对上） |
| `stock_daily` 中不同 ETF 代码 | 1741 |

**生产健康度旁证**：`web_server.stdout.2026-09-1{6,7,8}.log` 三天均 `Stock daily via Sina count=need=6882/6887/6891`；**`456` 在 09-15~09-19 全部日志中出现 0 次** ⇒ 456 当前**未在触发**（现在的 1s 节流 + ETF 不在该 host 上，两个因素共同挡住了）。

---

## ❸ 反爬防封（抖动 / 退避 / 批量优先 / 可观测）

### 3.1 批量优先（**本文件里最大的杠杆**）

「批量优先」在 ETF 日线上**无法靠单次多标的实现** —— 实测三条路都不通：

| 尝试 | 结果 |
|---|---|
| sina `symbol=sh510300,sz159915` | 返回 `null`（**不支持多标的**） |
| tencent `param=` 逗号并列 / 重复 `&param=` | 前者返 0 键，后者只回最后一个 ⇒ **不支持** |
| 东财 `push2his` 多 `secid` | 裸请求 `RemoteDisconnected`（单 secid 亦然 ⇒ 是该请求参数不全被 WAF 拒，**不作为封锁证据**） |
| itick `klines` 批量 | 支持批量，但 `code=401 msg=auth failed` + 免费档 10 根/请求 ⇒ 不可用 |

⇒ **批量优先必须做在「一次调用覆盖整个宇宙」的层，而不是「一次调用多个标的」的层。**

**落地**：新增位 0 `etf_snapshot_em` = `ak.fund_etf_spot_em()`，**一次调用覆盖 1621 只 ETF**（内部 16 页 / 27.2s）。

实测字段（2026-09-18 收盘，510300）：最新价 **4.582**、开盘 4.556、最高 4.596、最低 4.548、成交量 **6297211 手**（×100 = 629,721,100 股）、成交额 **2,877,462,543 元**、换手率 **2.66**、昨收 4.532、数据日期 2026-09-18。**逐字段与前四源一致。**

**两个附带收益（都是缺陷转正）**：
1. `turnover`（换手率）：sina 原生与 akshare etf 两条路都**硬置 0.0**（`sina_client.py:637`、`_fetch_daily_etf_sina` 的 `df["turnover"]=0.0`）—— 正是数据层普查 **#104**（09-18 全市场 6,731/6,891 行 turnover=0）。快照给**真值 2.66**。
2. `amount`（成交额）：sina 原生是 `volume × 均价` 的**估算**（`:635`）。快照给**交易所真值 2,877,462,543**（估算值 2,879,399,729.75，差 0.07%）。

**实测批量收益**（同进程，单日 20260918）：

| 规模 | 结果 | 用时 | 均摊 |
|---|---|---|---|
| 20 只 | 20/20 成功 | 28.4s | 1.42s/只（含一次性 27s 加载） |
| 200 只 | 200/200 成功 | 35.8s | **0.179s/只** |
| 1621 只（全宇宙，外推） | — | ~96s | ~0.06s/只 |

对照**改前逐只**（`ak_etf_hist_sina` 实测 0.57~1.08s/只）：200 只 ≈ 220s → **6.1×**；1670 只 ≈ 1837s（30.6min）→ **~19×**。**请求数 1670 → 16，÷104。**

### 3.2 抖动（jitter）

改前 `_rate_limit` 是**精确 1.000s 节拍**（`_min_interval` 固定）—— 服务端看到的是固定周期，比人/浏览器规律得多，是可指纹化的机器人特征；且固定周期会让重试/多进程在限流窗口边界**对齐**，同时撞 456。

**改法**：目标间隔 = `_min_interval × U(0.7, 1.3)`，**期望值不变**。
⇒ 请求间隔被拉散（0.7s~1.3s），而**平均吞吐不变**（这是关键：抖动不该付出吞吐代价）。代价 ~0。

### 3.3 退避（456/429 熔断）

**改前缺陷（这是本节的核心）**：`_fetch_sina_kline` 用 `except Exception: return 空 DataFrame` 一把抓 ⇒ **HTTP 456（IP 级反爬）与「该代码无数据」在调用方看来完全一样**。被封时链只会静默逐个降级到 baostock/tencent，而 baostock 恰好在盘后 17:0x 实测宕机 ⇒ **「sina 被封 + baostock 宕机」两个故障叠加时无人知道**。

**改法**（`_sina_kline_record` / `_sina_kline_circuit_open`）：
- 分型计数 `ok / empty / http_456 / http_429 / http_err / timeout / net_err / circuit_skip`
- **只有 456/429 参与熔断**（它们是**限流信号**=源活着但拒服务，继续打只会延长封禁）；**`empty`（无数据）绝不触发**，否则一批退市 ETF 会误封自己
- 连续 `_SINA456_LIMIT=3` 次 → 冷却 `_SINA456_COOLDOWN=900s`；冷却期内**根本不发请求**（真退避，不是换个姿势继续打）
- 成功一次清零**连续**计数（防全天零散 456 累积成假熔断）

**参数依据**：记忆 `finagent-data-sources` 记 456 是**IP 级**限流、阈值 ~4000 次连续 —— IP 级封禁的恢复时间不是秒级，故冷却取 **15min**（而非 ETF 熔断器的 10min）；阈值取 **3**（远小于 4000，宁可早停）。

### 3.4 配额/失败是否可观测 —— **改前不可观测，现已可观测**

`get_sina_kline_stats()` 返回：

```
{'ok':…, 'empty':…, 'http_456':…, 'http_429':…, 'http_err':…,
 'timeout':…, 'net_err':…, 'circuit_skip':…,
 'circuit_open': bool, 'last_456_ts': 'YYYY-mm-dd HH:MM:SS'|None,
 'cooldown_remaining_s': int, 'total': int, 'ok_rate': float|None}
```

两个刻意的口径决定：
- **`ok_rate` 的分母 = 真发出的请求**（`total - circuit_skip`）。`circuit_skip` 没发请求，不能拉低成功率 —— 否则「熔断保护生效」会被读成「源质量下降」。
- `source_chain.get_stats()` 按源记 success/fail（既有能力），与上面的 K 线计数互补。

**是否已接到告警/体检**：**没有**。`get_sina_kline_stats()` 目前只能被主动调用（本次是用探针调的）。接进盘后体检/飞书晨报属另一个模块（`pre_market`/`daily-check`），**未动** —— 需 lead 拍板，见 ❹。

---

## ❹ 备用源：还缺哪条

### 4.1 链内两条对 ETF 已死的源（建议移除，**未动**）

| 位 | 源 | 证据 | 建议 |
|---|---|---|---|
| 5 | `zzshare_daily` | 对 ETF **6/6 返 0 行**，一次 **18.13s** 超时 | 从 **ETF** 链移除（**股票**链保留，它自称科创板 volume 单位正确） |
| 6 | `akshare_daily` | 对 ETF 恒 **0 行**：`stock_zh_a_daily` 报 `'date'` KeyError / `No value to decode`（ETF 无 qfq 口径） | 从 **ETF** 链移除 |

代价：每只 ETF 走到尾链时白付 ~0.6s + 一次 18s 超时风险；收益 0。**没动是因为「移除链节」是行为裁定，不是缺陷修复** —— 留待 lead 定。

### 4.2 真正缺的那条：**第二个独立的日线 host**

现在的空洞是：**当 ① sina 被 456 封 ② baostock 处于 17:0x 宕机窗 ③ 东财快照陈旧/缺席，三者同时成立**时，ETF 只剩 **tencent 一根独苗**（`ifzq.gtimg.cn`，且 >1500 日窗口静默返 0）。

候选排序（全部实测过）：

| 候选 | 实测 | 判定 |
|---|---|---|
| **东财 `fund_etf_hist_em`（akshare）** | 短窗 20260801–20260918 → **35 行 / 0.46s 正常**；长窗 → `RemoteDisconnected` | **最优先候选**。host=`push2his.eastmoney.com`，与**现有全部 ETF 链节都不同**，且正是「单日」形态它能答。**未加**：位 0 快照已在happy path 覆盖，再加第三个东财消费者会抬 WAF 压力 ⇒ 需 lead 拍板 |
| mairui `hsstock/history/{code}.SH/{period}/{div}/{lic}` | 端点存在、历史长、可分页（`lt≤100`）；**免费档 500 次/天** | 1670 只 ETF **填不满**。只能作「手工救火单只」工具，不能当链节 |
| itick `fund` 产品 | `symbol/list?type=fund` → `RuntimeError: code=401 msg=auth failed`（0.69s）；且免费档 **10 根/请求**（1670 只 × 167 页不可行） | **不可用**。⚠ token 事项见 4.3 |

### 4.3 需 lead 拍板的事项

1. **itick `ITICK_TOKEN` 疑似失效**（服务端返 `code=401 auth failed`）。键名 `ITICK_TOKEN`，位置 `.env` 第 4x 行区（`itick_client.py:61` 读取），`len ≈ 32`。**按红线未打印其值**。这是记忆 `finagent-data-source-expiry` 记的「itick=活的免费源」与实测的唯一冲突点，**不建议据此判源已死**（依记忆 `work-style-verify-source-liveness`：一次探测不判死），请确认是 token 过期还是套餐变更。
2. 是否把 `get_sina_kline_stats()` 接进盘后体检 / 飞书晨报（现在只能主动调）。
3. 是否移除 ETF 链里 `zzshare_daily` / `akshare_daily` 两节。
4. 是否加东财 `fund_etf_hist_em` 作第十节。
5. **`etf_snapshot_em` 的语义变更**：它给 ETF 的 `turnover` 从恒 0.0 变成真值、`amount` 从估算变成真值 ⇒ 1670 行/日。任何「假设 ETF turnover 恒 0」的下游需复核。

---

## ❺ patch（`src/data/sources/sina_client.py`）

| # | 改动 | 关键位置 |
|---|---|---|
| 1 | 新增 `_sina_kline*` 456/429 熔断 + 分型计数 + `get_sina_kline_stats()` + `_sina_kline_datalen_for()` | 文件头模块级状态区 |
| 2 | `_rate_limit()` 加抖动（`U(0.7,1.3)`，均值不变） | `SinaClient._rate_limit` |
| 3 | `_fetch_sina_kline(..., datalen=500)`：加 `datalen` 形参 / 熔断短路 / HTTPError 分型 / timeout 分型 / 空结果分型 / 成功计数 | `_fetch_sina_kline` |
| 4 | **日期口径归一**：区间过滤前把 `start/end` 归一为 `YYYYMMDD` | `_fetch_sina_kline` rows 循环前 |
| 5 | 新增 `_fetch_daily_etf_snapshot()` + `_etf_snapshot_load()`（TTL 6h、单日守卫、日期吻合守卫、手→股 ×100） | 紧接 `_fetch_daily_etf_sina` 后 |
| 6 | 新增 `_fetch_daily_etf_sina_native()`（datalen 按区间推算） | 同上 |
| 7 | ETF 链 5 位 → 7 位，位 0 条件入链；逐位理由写进代码注释 | `get_stock_daily` ETF 分支 |
| 8 | 订正 `_fetch_daily_etf_sina` 里「待用户裁定」的注释（已裁定 + 补 host 事实） | 该函数 docstring |

### 新增守卫测试 `tests/test_sina_kline_antiban.py`（14 例）

覆盖：456 分型+熔断打开、熔断期内**零请求**、`ok_rate` 分母不含 `circuit_skip`、**空响应不得触发熔断**（反向守卫）、456/429/500 三分、成功清零连续计数、datalen 推算（含 ISO 同解 + 垃圾输入回落）、**ISO 入参不得被判成区间外**、快照三重守卫（多日拒 / 日期不符拒 / 吻合应答 + ×100）、链成员与顺序锁、**多日请求不污染源健康度**。

### 判据自检：守卫在**改前代码**上必须 FAIL

`_verify_guard_fails_on_old_code.py` 在内存里把源码文本还原成改前版本（不碰工作区文件）后运行同一批断言：

```
[old code] http_456=0 circuit_open=False          ← 456 被 except 吞掉
[old code] 熔断期内额外发出请求数 = 20             ← 无退避
[old code] datalen_for(2016..2026) = 500          ← 静默截断
[old code] ISO 单日入参返回行数 = 0                ← ISO 被判成区间外

自证成立 —— 守卫在改前代码上全部 FAIL:
   FAIL: 守卫未识别 456: http_456=0 != 3
   FAIL: 旧代码熔断期内仍发出 20 次请求(无退避)
   FAIL: 旧代码十年区间 datalen=500(=500 静默截断)
   FAIL: 旧代码 ISO 入参返回 0 行(期望 1)
```

⇒ 4 条守卫**都不是空转**：它们在改前代码上确实全红。

### 端到端验证（2026-09-19 12:20~12:23）

| 场景 | 结果 |
|---|---|
| 单日 `510300` | close=**4.582**、vol=629721100、amount=**2877462543.0**（真值）、turnover=**2.66**（真值）、pre_close=4.532；26.7s（含全宇宙快照加载） |
| 单日 `159915`（第 2 只） | close=3.391、vol=1852319800；**0.00s**（快照命中） |
| 多日 `510300` 20260101..20260918 | 快照按守卫拒绝 → `etf_sina_native` 返 **174 行**（2026-01-05..2026-09-18），末行 close=4.582 ✅ |
| 退市 `510331` 单日 | **0 行**，7 节链全走完无异常 ✅ |
| 源健康度 | `source_chain`: `etf_snapshot_em` success=2 / `etf_sina_native` success=1；`sina kline: ok=1, empty=1, ok_rate=0.5` ✅ |

`pytest tests/ -q` → **460 passed**（`--ignore=tests/test_sina_kline_antiban.py` 口径下 **446 passed** ⇒ 当时基线 446，本次净增 **14 例**，全绿；改动未使任何既有用例变红）。
（第一轮的「460/446」是 **12:1x 时点**数；追加轮收口时基线已被并发 agent 推到 470，见「追加轮」开头。）

---

## ❻ 附带发现：ETF 收盘价被 2 位小数化（**独立于本次改造，未修**）

对账时发现 `stock_daily` 里 ETF 的 OHLC 有 `round(x, 2)` 痕迹：

| code | date | DB close | 四源真值 | 差 |
|---|---|---|---|---|
| 510300 | 2026-09-10 | 4.62 | 4.617 | +0.003 |
| 510300 | 2026-09-11 | 4.58 | 4.579 | +0.001 |
| 510300 | 2026-09-14 | 4.55 | 4.552 | −0.002 |
| 510300 | 2026-09-17 | 4.53 | 4.532 | −0.002 |
| 510300 | 2026-09-18 | 4.58 | **4.582** | −0.002 |
| 510050 | 2026-09-18 | 2.98 | **2.975** | +0.005 |

510300 近 9 个交易日 **5 天**、510050 **5 天**。10/10 样本都精确等于 `round(真值, 2)`。误差最大 **0.005 元 / 2.975 = 0.17%** —— 对 1~2% 日频策略是可观的 α 侵蚀，且 `change_pct` 一并被污染。

**已排除的解释**（逐条查过）：
- schema 是 `FLOAT`（8 字节 double），**不截断**（`models.py:74`）
- 写入方 `pipeline.py:_store_one` **无 round**；全仓 grep 无对 OHLC 的 2 位取整
- **六个源没有一个返 2 位**：`sina_native` 4.617 / `ak_etf_sina` 4.617 / `tencent` 4.617 / `baostock` 4.617 / `zzshare` 空 / `stock_zh_a_daily` 空
- **只影响 ETF，不影响个股**（600519/000001/600036/000858 近 5 日 **0 处**不匹配）

⇒ 取整发生在**写入时刻的某个进程**里，而**当前树里的代码路径不产生它**（直接跑 `get_stock_daily('510300','20260918','20260918')` 得到 **4.582**，不是 4.58）⇒ 最强假设是**长跑进程加载的是旧代码**（web_server 09-19 00:48 才重启，09-18 17:32 的写入来自更早的进程）。**根因未钉死**，钉死需要 provenance 列或与已知good日比对。

**本次改造不引入该缺陷**（新链的位 0/1 都返 3 位小数），且**修复它需回写历史**，属需 lead 拍板的独立事项。

---

## ❼ 改了什么 / 没改什么

**改了**：`src/data/sources/sina_client.py`（8 处，见 ❺）；新增 `tests/test_sina_kline_antiban.py`；新增 `docs/evidence-20260919-etf-chain.md`（本文件）；新增 3 个只读探针脚本。

**没改（红线 + 待裁定）**：交易路径（`paper_broker`/`trading_daemon`/`execution_*`）一行未碰；未写库；无 git 写；未移除任何链节；未接告警；未回写 ETF 历史精度；未动 `pipeline.py`（`delist_date IS NULL` 过滤已在上游解决「never 代码」，无改动必要）。

**残留（未修，已记录）**：
- `tencent_client.py:75` 的 datalen 推算法：>~1500 自然日窗口静默返 0 行（单日路径不受影响）
- 数据层普查 **#99**：`_rate_limit` 首调不 sleep（`sina_client.py:393 _last_request_time: float = 0.0`，且无模块级共享时间戳）+ **37 处** `SinaClient(..., rate_limit_per_minute=300)` 逐次新建实例（全仓 `SinaClient(` 构造共 **67 处**）⇒ **这些路径实际无节流**。这是「连续 ~4000 次触发 456」的现成通道。**未动**：修它要把限流状态改成模块级（跨实例共享），会改变 `trading_daemon.py:795/1963/2034` 等**交易路径**的时序 ⇒ 撞红线，需 lead 裁定。
- itick token 401（见 4.3）
- ETF 收盘价 2 位化（见 ❻）

---
---

# 追加轮（2026-09-19 12:35~12:50）：5 项待裁项全做

> lead 拍板「5 项全做」。本节 5 项逐条 ①结论 ②判据 ③patch。
> 全量 `pytest tests/ -q` = **491 passed**；其中 `tests/test_sina_kline_antiban.py` = **21 例**（实测 collect-only），
> 去掉本文件后 = **470 passed**。
> ⚠ **基线会动**：本会话有并发 agent 在改同一仓库 —— 我 12:1x 测的基线是 **446**，12:5x 再测已 **470**
> （别的 agent 加了 24 例）。故上文「446」是**时点数**，不是恒等式；引用时须带时刻。
> 新增守卫 7 类**全部**已拿改前代码自证会 FAIL（`_verify_guard_fails_on_old_code.py`）。

## 追加❶ itick token：**结论 = token 已失效，该源当前不可用**

| 项 | 值 |
|---|---|
| 判定 | **token 失效**（认证错），不是「到期临近」、不是限流 |
| 判据（lead 实测，未打印 token） | `ITICK_TOKEN 存在=True 长度=**64**`；`kline`/`quote` 两端点均 **HTTP 401** + `{"message":"Invalid API key in request"}` |
| 用户告知 | **09-19 今晚 12:00 过期** —— 与实测一致 |
| **我的原报有误** | 我上一轮报 `len≈32`（**推测值，没量**），**实测 64**。以实测为准。教训：没量过的数不要写成数 |

**仓内四处口径互相矛盾（均未核实过）—— 已逐处定位：**

| # | 位置 | 原文口径 |
|---|---|---|
| ① | `scripts/pull_itick_all.py:12` | 「⚠ itick **不过期**(免费档在订阅期内持续有效), 与 tqsdk(09-28 到期)不同 —— 故本任务**不紧急**」 |
| ② | `scripts/data_source_registry.py:35-36` | `"expiry": None,  # Free 免费套餐($0/月限时免费), 无固定到期` |
| ③ | `docs/daily-source-pull-plan.md:10,23-39` | 「**截止日「未证实」**」+ 明列「仓内有四个**互相矛盾**的口径」 |
| ④ | `docs/backlog-master-20260917.md:807-809` | 「**用户告知 itick 09-19 到期**（我外部核实失败：搜索引擎 `pool_collapsed`，4 引擎超时）」 |

⇒ **实测 + 用户告知指向 ④，①②是错的。** 本次**只记录不改**（统一口径需 lead 裁定）。

**⚠ 附带证据（lead 指出，我已核实落盘）：`itick_daily` 会每天静默失败**
- `src/agent/scheduler.py:40` — `("itick_daily", time(9, 20), "itick全球行情增量")`
- `src/agent/scheduler.py:69-70` — `_TRADING_DAY_EVENTS` = `(pre_market, auction_collect, mid_day, post_market, futures_daily, factor_pnl, qfq_daily, zzshare_semantic)` ⇒ **`itick_daily` 确实不在里面**，且 `:39` 注释写明是**故意**的（「全球市场在 A股节假日仍交易, 应该天天补」）
- ⇒ token 失效后它**每个自然日都跑一次并失败**；又因不在 `_TRADING_DAY_EVENTS` 里，**连「交易日事件未完成」那类检查也不会报它**。调度会显示「已触发」，实际 0 行产出 —— 属「空转不是错误」那一类。

## 追加❷ `get_sina_kline_stats()` 接进盘后体检 / 晨报

**接在哪（两点，都落在会被人看到的地方）：**

1. **盘后主记录** — `src/data/pipeline.py` 的 `fetch_market_data`：
   - 采集**前**取一次快照、**后**再取一次，**差值 = 本轮口径**（计数器是进程级累计，直接读会把前几轮的旧数混进来 —— 这正是「口径混用」的典型陷阱）
   - 写入 `result["sina_kline"]`。**为什么这不是死字段**：`pipeline.py:162-167` 的 `DailyPipeline.run` 把整个 `results` 原样丢进 `logger.info("DailyPipeline complete", results=...)` ⇒ 它会出现在**盘后日志**里，并随 `/api/scheduler` 可见。
   - 轮内出现 456/429 时**额外 `logger.warning`** —— 反爬熔断是可观测事件，不该只当一行数字埋在 dict 里。
   - **对照**：既有的 `result["stocks_daily_failed"]` / `stocks_daily_retried`（`pipeline.py:350-351`）全仓**零消费者** ⇒ 我没重蹈那个覆辙。

2. **体检端点** — `src/web_server.py` 的 `/api/health`（`:1174`）：
   - `circuit_open` ⇒ `score -= 20` + issue「新浪K线被反爬熔断(冷却余 Ns)」
   - 累计 `http_456 > 0` 但未冷却 ⇒ `score -= 10` + issue「本进程累计触发 456 ×N(最近 …)」
   - 完整 stats 同时塞进 `_health_status["sina_kline"]`，随响应体返回。

**坏了会怎样（fail-safe，已实测）**：
- 两处都包 `try/except`（`/api/health` 用该端点既有的 `except: pass` 风格，与相邻检查一致；pipeline 用 `except Exception as _e_stats` + `logger.debug`）。
- 统计抛异常 ⇒ **只少一行观测，采集照跑**。已用 `test_pipeline_health_fields_never_break_collection` 静态钉住 pipeline 侧必须保留 try。
- delta 与 issue 文案逻辑实测：造 3×456 + 7×ok + 2×empty ⇒ `delta={'ok':7,'empty':2,'http_456':3,'ok_rate':0.5833,'circuit_open':True}`、告警触发、health issue =「被反爬熔断(冷却余 900s)」。✅

## 追加❸ 移除 ETF 链里的 `zzshare` / `akshare_daily`

**结论**：已移除，理由写进 `sina_client.py` 链注释（含实测数字）。
- `zzshare_daily` — 对 ETF **6/6 全 0 行**，其中一次 **18.13s 超时**
- `akshare_daily` — 对 ETF **恒 0 行**（`stock_zh_a_daily` 走 qfq，ETF 无 qfq ⇒ `'date'` KeyError / `No value to decode`）
- **股票链保留两者**（未误删全局）—— 由 `test_etf_chain_dropped_dead_for_etf_sources` 双向锁定（ETF 链不得含 / 股票链必须仍在）。
- **切片守卫的守卫（重要）**：初版测试用 `split("_etf_sources")[-1]` 切片，取到的是 `first_success(_etf_sources)` 之后的 `)` ⇒ 断言**恒真**，是**空转守卫**。已修：改锚在 `_etf_sources = []` 与 `first_success(_etf_sources)` 之间，并加 `test_etf_chain_slice_anchor_is_not_vacuous` 要求切片里必须能查到 `etf_em`/`etf_sina_native` —— 否则守卫本身是坏的。

## 追加❹ 加东财 `fund_etf_hist_em` 作第 8 节（链尾）

**先实测（结论：它是坏的，且坏得快）**

| 时刻 | 请求 | 结果 |
|---|---|---|
| 12:15 | `510300` 20260801–20260918 | **35 行 / 0.46s 正常** |
| 12:22 | `510300` 20160101–20260918 | `ConnectionError: RemoteDisconnected` |
| 12:35 | 1d / 30d / 365d 三窗口 | **全部 `ConnectionError`（0.45~0.50s）** |
| 12:55（冷却 ~20min 后） | 1d / 30d / 365d | **仍全部 `ConnectionError`** |

⇒ 它是**区间敏感 + 调用次数敏感**的 WAF 目标：同一 IP 连打 ~10 次后从「正常」退化为「全窗口失败」，**20 分钟未恢复**。**它不是可靠链节。**

**位置：链尾第 8 位**，理由：
- 失败代价**低**（0.45~0.55s，比 zzshare 的 18s 好两个量级）⇒ 不至于拖慢整链；
- 但被反复触发会**持续对一个正在封我们的 WAF 加压** ⇒ 配**独立熔断**：连续 3 次失败 → 冷却 900s，期间短路**不发请求**；
- 放链尾 ⇒ **真实采集里几乎不会被触达**（happy path 由位 0 快照包办）。

**长窗失败时的行为（明确回答）**：长窗大概率 `RemoteDisconnected` ⇒ 返回空 DataFrame ⇒ `first_success` 记一次 fail 并继续（它已是最后一节，链到此结束）⇒ **不拖慢整链**；代价上限 = `3 × ~0.5s + 冷却期内 0`。

**⚠ 单位未抽验（必须标明）**：成交量「手→股」×100、换手率「%→分数」÷100 —— 这是**按 `fund_etf_spot_em` 的已验证口径类推**（那两条已实测：成交量 6297211 手 ×100 = 629,721,100 股与 DB 一致；换手率 2.66 = baostock `turn` 2.656929）。**但本端点全程 blocked，拿不到真值独立验证。** 代码 docstring 与测试都标了这个限度（测试锁的是「换算确实做了」，不是「系数已被本端点验证」）。**启用前必须抽验一次。**

## 追加❺ `turnover` 语义变更的下游穷举

**穷举口径**：`grep -rn "turnover" src/ | grep -v __pycache__` = **187 行**。逐行分三类：读 `stock_daily.turnover` / 同名不同概念（组合换手金额、别的表的列）/ 写入路径。

### ⓵ 直接回答 lead 的问题：**`turnover == 0` 当「ETF 无数据」哨兵的 = 0 处**

穷举后**没有一处**把 `turnover==0` 当存在性哨兵：
- 最像的是 `src/cli/analyze_commands.py:163` 的 `"turnover": d.turnover or 0` —— 那是**显示默认值填充**，不是哨兵判断。
- 两处**注释**提到 `turnover=0`：`src/replay/universe.py:16-17`（「几乎全为 0 ⇒ 活跃池过滤后为空」）与 `src/agent/factor_backtester.py:12`（「否则 turnover=0 伪影」）—— **但两处代码都只做 `> 阈值` 过滤，未做 `==0` 判断**。⇒ 语义变更**不会让任何哨兵失明**。
- **记忆库已查**：`finagent-data-sources:66` 那条先例讲的是「143 只 ETF 漏抓时用**分钟线**证明当日交易了」—— 是**用另一个源做存在性证据**，**不是靠 turnover 哨兵**。⇒ 该先例与本变更无关，不构成风险。

### ⓶ 但**数值**参与闸门/排序的 = **4 处**（这才是真正的行为变更面）

| # | 位置 | 用法 | ETF 受影响? |
|---|---|---|---|
| 1 | `src/agent/hunter_strategy.py:284,288` | SQL `AND sd.turnover>?`（min_turnover 0.01/0.005），再过 activity score（其中 `turnover` 占 **0.3 权重**） | **是** |
| 2 | `src/replay/universe.py:103,105` | 同形 SQL 闸门（replay 复刻真实盘） | **是** |
| 3 | `src/analysis/screening.py:75` | `df["turnover"] >= min_turnover*0.01` 过滤 | **是** |
| 4 | `src/analysis/screening.py:154` | `turnover_rank` 参与打分（权重 0.10） | **是** |

**未受影响（已逐处核）**：
- `src/agent/factor_library.py:96,107`（`turnover_avg`/`turnover_zscore` 因子）—— 因子宇宙读的是 **`stock_daily_qfq`**，而 `factor_backtester.py:360-361` **显式剔除 ETF**（`df[~df["code"].str.startswith(("5","1"))]`）⇒ ETF 根本不进因子面板；**且本变更不写 `stock_daily_qfq`**。
- `src/analysis/market_breadth.py:123` 的 `total_turnover` —— 名字像 turnover，**实际读的是 `d.amount`**（`:91-93` SELECT 第 7 列是 `d.amount`）⇒ 与换手率无关。
- `src/agent/advanced_framework.py:140` `if turnover > 5`（注释写「>5%」）—— 列口径其实是**分数**，`>5` = 500% ⇒ **永不触发**；且 `MoneyFlowDetector` 全仓 **0 引用**（同模块只有 `CrowdingMonitor` 被 import）⇒ **死代码**。**另记**（既存的潜在单位不一致，非本次引入）。
- `dividend_lowvol_selector.py:114`（`turnover_rate`）、`limitup_pool.py`（`hs`）、`dragon_tiger.py`（`turnover_today`）、`itick_daily.py`、`minute_collector.py` —— 均为**别的表 / 别的概念**。

### ⓷ 量化：这条行为变更到底有多大

`ak.fund_etf_spot_em()` 全量实测（1621 只）：

| 闸门 | 通过数 | 占比 |
|---|---|---|
| 换手率 > 1%（= 分数 > 0.01） | **1419** | 87.6% |
| 成交额 > 2000 万 | 642 | 39.6% |
| **两道闸同时过** | **630** | **38.9%** |

对照 DB 现状：**09-18 全市场只有 130 行**通过 `turnover>0.01`（其中 ETF 92 只）。⇒ 本变更会让 **约 630 只 ETF 新获得进活跃池的资格**。

**⚠ 这是本次改造里唯一一处会流到交易侧的效应，需 lead 裁定：**
- `trading_daemon.py:844-845` — `activity_pool = self._hunter.build_activity_pool(...)` → `portfolio_symbols.update(activity_pool)` ⇒ 活跃池**直接进实盘符号集**。
- 而 `build_activity_pool` 的 docstring 自称「Filter **6000+ stocks** → Top60」，**SQL 里却没有 ETF 排除条件**（`hunter_strategy.py:282-293` 只排除 `8%`/`4%`）。
- 且 `trading_daemon.py:848+` **另有一个专门的 `_cached_etf_pool`**（`code LIKE '1%'/'5%'`，`amount>500万`）⇒ 设计上是**股票池与 ETF 池分开**的。
- ⇒ 摆在 lead 面前的取舍：**(a)** 给 `build_activity_pool` 加 `NOT LIKE '1%'/'5%'`（属**交易路径改动**，撞红线，我未动）；**(b)** 接受 ETF 进活跃池。两条我都**没有自行决定**。
- 补充事实（不是免责）：该池**本来就是坏的** —— `replay/universe.py:16-17` 已记录「turnover 几乎全为 0 导致活跃池过滤后为空，真实盘同样看到空」。

---

## 追加轮：改了什么 / 判据自检

| # | 改动 | 文件 |
|---|---|---|
| 1 | **单位闸修复**：快照 `turnover` 由「存百分数」改为「存分数」(`/100.0`)。**这是我自己在上一轮引入的 100× 单位错** —— `stock_daily.turnover` 列口径是分数（`screening.py:72-75` 明写「0.03=3%」；`baostock_client.py:201` 用 `/100`），我却把东财的 2.66 原样写入 | `sina_client.py` |
| 2 | 新增 `_fetch_daily_etf_em` + 独立熔断（3 次失败 → 900s） | `sina_client.py` |
| 3 | ETF 链：移除 `zzshare_daily`/`akshare_daily`，加 `etf_em` 于链尾（6 位；单日 7 位） | `sina_client.py` |
| 4 | 盘后体检接线：`result["sina_kline"]` 本轮 delta + 456 告警 | `pipeline.py` |
| 5 | 体检端点接线：`/api/health` 加新浪 K线反爬检查（-20 / -10 分 + issue） | `web_server.py` |
| 6 | 新增 7 类守卫测试（单位闸 ×2 / 链成员 / 链移除 + 空转守卫 / 东财熔断 ×2 / pipeline fail-safe） | `tests/test_sina_kline_antiban.py` |
| 7 | 自证脚本扩到 7 类 | `_verify_guard_fails_on_old_code.py` |

**判据自检（自证脚本输出；改前代码上必须全红）**

```
[old code] http_456=0 circuit_open=False                      FAIL 456 未识别
[old code] 熔断期内额外发出请求数 = 20                          FAIL 无退避
[old code] datalen_for(2016..2026) = 500                      FAIL 静默截断
[old code] ISO 单日入参返回行数 = 0                             FAIL ISO 被判成区间外
[old code] 快照 turnover = 2.66 (应为 0.0266)                   FAIL 放大 100×
[old code] 东财逐只 turnover = 2.66 (应为 0.0266)                FAIL 放大 100×
[old code] ETF 链里仍在的「对 ETF 恒 0 行」源 = ['zzshare_daily','akshare_daily']   FAIL
[old code] 东财熔断期内额外发出请求数 = 20                       FAIL 无熔断, 持续对 WAF 加压
```

**端到端复验（12:41）**：单日 `510300` → close=**4.582** / vol=629721100 / amount=**2877462543**（真值）/ turnover=**0.0266**（= baostock `turn` 2.656929 ÷ 100 ✅）/ pre_close=4.532；第二只 `159915` **0.00s** 命中快照（turnover=0.0926 = 9.26÷100 ✅）；多日 → 快照拒绝 → `etf_sina_native` 174 行；退市 `510331` → 0 行、6 节链走完无异常。`source_chain`：ETF 侧已无 `zzshare_daily`/`akshare_daily`，新增 `etf_em`。

**⚠ 仍需 lead 拍板（本轮新增 3 项）**
1. **`build_activity_pool` 是否加 ETF 排除**（见 追加❺⓷；属交易路径改动，撞红线，我未动）
2. **`itick_daily` 每日静默失败**怎么处置（删事件 / 加告警 / 等 token 续期）
3. **`etf_em` 的单位系数启用前需抽验一次**（本端点全程 blocked，未独立验证）
