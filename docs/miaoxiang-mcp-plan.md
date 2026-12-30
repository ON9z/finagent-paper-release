# 妙想 MCP 利用方案(草稿 08-31)

> 目标:把东方财富「妙想 MCP」(11 个 NL 工具)接进 FinAgent 的 alpha 挖掘流水线,作为 **ideation/数据探针**,喂 factor_researcher 提假设,再走 factor_backtester 诚实验证。
> 铁律:**全 NL + 单次 ≤500 只** → 妙想是「发现新因子家族」的探针,不是 baostock/akshare 的全宇宙回补替代。回补仍走本地源。

---

## 0. 定位(一句话)

妙想 = 换 alpha 类型的「侦察兵」,专门侦察 FinAgent 从没证伪过的三个新家族;侦察到真信号 → 本地回补结构化数据 → factor_backtester 诚实回测 → PASS 才进决策链。

---

## 1. 三家族探针结果(08-31 实测)

| 家族 | 工具 | 探针结果 | 数据形状 | 增量价值 |
|---|---|---|---|---|
| **研报评级/目标价/盈利预测** | `mx_finance_search_news` | ✅ 富文本:评级(买入/增持/强烈推荐)、目标价(1647/204/656 元)、盈利预测(26-28 营收/净利 YoY),含「前值 182→新值 204 元」的上调痕迹 | 非结构化研报文本 | **最高**(新信号家族) |
| **行业景气/产业链** | `mx_macro_data` | ✅ 结构化时序:碳酸锂价格(日,多源)+工厂库存(周),带 `choiceUrl` 里的 EDB macroid(如 EMI01778974) | 结构化宏观 EDB 时序 | **中**(板块 alpha 升级) |
| **公司事件(股权激励/风险)** | `mx_ashare_finance_data` | ⚠ 空(`{"data":[]}`)——多问句叠加或口径未命中 | 待厘清 | 低(增减持已证伪,股权激励是唯一活口) |

**关键发现**:研报和宏观两个家族能返回可用的真实数据,且都带结构化锚点(研报的评级/目标价字段、宏观的 EDB macroid)——回补路径清晰。公司事件需先厘清 NL 查询口径。

---

## 2. 三个因子的 alpha 假设(待验证,不预设结论)

### 家族1 — 研报评级(analyst revision)→ 最高优先

假设(全部事件驱动,点-in-time shift(1)):
- `analyst_target_upside` = (最新目标价 − 现价)/现价。目标价隐含上行空间越大 → 未来收益越高。
- `rating_upgrade` = 评级上调事件(中性/增持 → 买入)。上调后 N 日漂移(类 dt_inst_net 的稀疏机构事件)。
- `target_revision` = 目标价上调幅度(新/旧 − 1)。上调幅度越大漂移越强。

回补源(本地结构化):
- tushare `report_rc`(机构评级,含 rating_change 上调/下调)+ `report_rc_target`(目标价)。**需先验证 tushare 积分权限**。
- 备选 akshare `stock_rank_forecast_cninfo` / `stock_analysis_em`。

回测口径:报告发布日期盘后 → shift(1);稀疏事件子集 rank(同 dt_inst_net)。

### 家族2 — 行业景气(sector prosperity)→ 中优先

假设(板块 beta → 成分股):
- `sector_prosperity` = 板块核心商品价格/库存/开工率的动量与同比(碳酸锂→锂电、多晶硅→光伏、铜/螺纹钢→有色钢铁)。
- 接 [[finagent-sector-alpha]] 的板块相对强弱,把「价格动量」升级为「产业基本面景气」。

回补源:东财 EDB(`choiceUrl` 的 macroid,结构化全历史)/ akshare `macro_*`。

### 家族3 — 公司事件(股权激励)→ 低优先

- 增减持已证伪([[finagent-insider-net-factor]]);唯一活口 = 股权激励(限制性股票/员工持股,利益绑定通常短期正信号)。
- 先厘清 NL 查询口径(今日探针空),再谈回补(akshare `stock_incentive_detail_cninfo`)。

---

## 3. 工作流(ideation → validation → ship)

```
Phase 0 探针    MCP 确认家族数据形状(研报/宏观已完成,公司事件待补)
Phase 1 假设    factor_researcher 按上面假设提具体因子(注册进 factor_library)
Phase 2 回补    通过预筛的家族 → 本地结构化回补(tushare report_rc / EDB macroid)
Phase 3 回测    factor_backtester 诚实回测(A1-A5 闸门:多闸门判决/预注册/作弊审计/新颖性筛查)
Phase 4 接线    PASS 因子 → factor_library 持久化 → 决策链(鳄鱼/猎豹)
```

与现有流水线的对接点:
- **factor_researcher**:妙想探针结果作为「新家族 ideation 输入」,把研究员从「挖已判死日频家族」转向「挖研报/景气新家族」。
- **factor_library**:新增 `analyst_target_upside` / `rating_upgrade` / `sector_prosperity` 等原子因子,带 available_since + 无泄露铁律。
- **板块 alpha**:行业景气因子直接喂 [[finagent-sector-alpha]] 的板块相对强弱。

---

## 4. 边界与风险

1. **500 只/请求上限**:不能全宇宙回补,只能探针抽样。回补必须走本地源。
2. **研报文本非结构化**:评级/目标价需 LLM 或正则解析,有解析误差 → 但回补走 tushare 结构化字段,避开此坑(妙想只做 ideation)。
3. **em_api_key 敏感**:只存 `.claude.json`(CLI redacted),不进 FinAgent 代码/不进 git/不进记忆。若未来要在 FinAgent 内直接调妙想,需另建本地 MCP client 并同等级保护 key。
4. **回测前必须先点-in-time 滞后**:研报发布日期、评级日期都是盘后,信号日 t 只用 t-1 及更早的(与 dt_inst_net 同源铁律),否则 look-ahead。

---

## 5. 排期(建议)

| 优先级 | 任务 | 前置 | 产物 |
|---|---|---|---|
| P0(本周) | 验证 tushare `report_rc`/`report_rc_target` 积分权限 → 回补 → 回测 `analyst_target_upside`/`rating_upgrade` | tushare 积分够 | PASS/FAIL 定案 |
| P1(下周) | 行业景气:EDB macroid 回补碳酸锂/多晶硅 → `sector_prosperity` 因子回测 | P0 完成后 | 板块景气因子定案 |
| P2(待定) | 公司事件口径厘清 → 股权激励因子 | 厘清 NL 口径 | 事件因子定案 |

---

## 6. P0 实现进度(08-31 落地)

**tushare `report_rc` 实测**:
- ⚠ 权限 OK, 但硬限流 **10次/小时 + 10次/天**(analyst_backfill.log 实锤, 早前误记 1/min)。全市场按日期查询可用(单日 ~1106 行/205 股, 无需逐股)。
- ✅ 可用字段: `rating`(干净评级字符串: 买入/增持/中性/区间操作/推荐/强烈推荐...)、`max_price`/`min_price`(干净目标价区间, 元)。
- ⚠ **`op_rt`/`op_pr`/`tp` 是缩放出错的数值**(如 tp=5725400, 目标价不可能是 570 万)——跳过不用, 用 `rating`+`max_price` 替代。
- ⚠ **目标价 max_price 仅近期研报有**(2022 年 0 覆盖), 评级 `rating` 覆盖全 4 年。
- 无 `report_rc_target` 接口(报「请指定正确的接口名」), 目标价就在 `report_rc` 里。

**已落地代码**:
- `scripts/backfill_analyst_rating.py` — 回补 report_rc → `analyst_rating` 表(幂等, 1/min 退避, rating→score 映射: 买入/强烈推荐/强推=1, 增持/推荐=2, 中性/区间操作=3, 减持/卖出=4)。
- `factor_backtester._asof_join_analyst` — report_date(盘后)→signal_date 首个≥报告日的交易日, as-of 前向填充(评级水平/目标价在下一份研报前保持)。
- `factor_library` 两因子: `analyst_rating`(评级共识分, direction='low'=做多最看多) + `analyst_upside`(目标价上行空间, direction='high')。available_since=2022-07-21。

**状态**: 全量回补仅完成 6 个交易日(2022-07-21~07-28)即撞 10次/天 硬限流 → **998 交易日 ≈ 100 天, 不可行**。已修脚本限流逻辑(360s 间隔 + 每日 10 次封顶 + 撞「次/天」即停, 明早续跑)。**回测被数据卡住** → 两条路: ①改走 akshare 研报源(`stock_rank_forecast_cninfo`/`stock_analysis_em`, 绕开限流); ②升级 tushare 积分。

---

## 7. P1 行业景气(sector_prosperity)细化方案(08-31)

> 家族2「行业景气」从 §2 一句话假设,细化为可落地的四段流水线。核心障碍已核实:**FinAgent 现有板块 infra 只有申万一级(`stocks.industry_sw_l1`, 31 行业),无概念板块/申万二级;akshare_client.py 无任何商品期货/现货接口**。所以 P1 不是「算个因子」,是补两块数据 + 一张映射表 + 一个因子。

### 7.1 商品价格数据源(环节1)

| 商品 | 板块映射 | 期货主力 | 历史起点 | 4年覆盖 |
|---|---|---|---|---|
| 铜 | 工业金属(有色) | `futures_main_sina("CU0")` | 长 | ✅ |
| 螺纹钢 | 钢铁 | `futures_main_sina("RB0")` | 长 | ✅ |
| 原油 | 石油石化 | `futures_main_sina("SC0")` | 长 | ✅ |
| 沪铝/沪锌 | 工业金属 | `AL0`/`ZN0` | 长 | ✅ |
| PTA | 化学纤维 | `TA0` | 长 | ✅ |
| 碳酸锂 | 能源金属(锂) | `LC0` | 2023-07 上市 | ❌ 仅~2年 |
| 多晶硅 | 光伏设备 | `PS0` | 2024-12 上市 | ❌ 仅~8月 |

- **主力连续日线**(akshare `futures_main_sina`)是最现实结构化源,无 tushare 限流。接口名**待实现时验证**(备选 `futures_zh_daily_sina`)。
- **碳酸锂/多晶硅上市太晚**,覆盖不了 4 年窗口。若要 4 年现货,需东财 EDB macroid(妙想 `mx_macro_data` 已确认有,含工厂库存周频)——但 akshare 无稳定 EDB 封装,是 P1 的**主要不确定性**。**策略:先用铜/螺纹钢/原油/铝/PTA 这 5 个长历史商品跑通整条链路(它们已有 4 年),验证「商品动量→板块→成分股」框架有没有 alpha,再决定是否费力接 EDB 现货补碳酸锂/多晶硅。**

### 7.2 板块粒度(环节2,最关键)

申万一级太粗(碳酸锂→「有色金属」会把铜铝稀土混进锂;多晶硅→「电力设备」混进风电电网电池)。**必须先回补申万二级**(akshare `stock_board_industry_name_em` 或 `sw_index_second_info` + 成分股)→ 能源金属/工业金属/光伏设备/普钢/化学纤维/油服工程 才是可映射的粒度。

- 备选:东财概念板块(锂矿/光伏概念),但概念板块成分股漂移快、且 FinAgent 从未有概念板块表,申万二级更稳。
- 映射表 = **手工 curator 一张小表**(10 行内,非自动化):`commodity → sw_l2 板块 → 该板块成分股列表`,存本地表 `sector_prosperity_map`。

### 7.3 因子定义(环节3)

- `sector_prosperity` = 每股映射到其 `industry_sw_l2` 板块,取该板块核心商品的**价格同比**(YoY,~250 交易日)与**中期动量**(60日收益)。
- **关键设计选择:用「同比」而非「短期动量」**——产业链景气拐点(库存→开工→价格→股价)是慢信号,短期商品动量已被商品期货市场快速定价、大概率零 alpha;同比拐点更慢、更不拥挤,是真正可能 alpha 的地方(与 [[finagent-sector-alpha]] 已证实的「板块 alpha 是慢速信号」一致)。
- 因子值是**板块级**(板块内所有股票同值),不是个股级 → 本质是「板块 beta 时序信号」,喂 factor_backtester 做横截面 rank 回测。

### 7.4 诚实性铁律

- 点-in-time:商品收盘价(期货收盘)盘后才知道 → 信号日 shift(1),与 dt_inst_net/analyst 同源铁律。
- 主力换月跳空:`futures_main_sina` 主力连续已做换月处理,但要核对无复权跳空污染动量(若换月跳空大,改用「主力加权」或复权)。(已知 [[finagent-qfq-date-format-bug]] 的复权口径教训,商品同样要盯。)

### 7.5 分阶段排期

| 阶段 | 任务 | 产物 |
|---|---|---|
| P1a | 回补 5 个长历史商品期货日线 + 申万二级行业分类/成分股 | `commodity_daily` 表 + `industry_sw_l2` 回填 |
| P1b | 建 `sector_prosperity_map`(商品→板块→成分股,手工 curator) | 映射表 |
| P1c | factor_library 注册 `sector_prosperity`(同比+动量,板块级) | 因子 |
| P1d | factor_backtester A1-A5 诚实回测,对照 [[finagent-sector-alpha]] 板块相对强弱 | PASS/FAIL 定案 |

### 7.6 预期风险(先声明,不预设结论)

- 商品价格是公开宏观信息,大概率已被股价快速定价 → 商品动量对股价 0 alpha(与 value/quality/资金流一样被证伪的概率不低)。
- 唯一 alpha 希望 = **同比拐点的慢传导链**(碳酸锂 2022 年从 60 万/吨崩到 10 万,锂板块股价同期崩,这个「拐点」若用 YoY 捕捉到,理论上可避空)。但 4 年窗口里这种极端拐点样本极少,统计功效可能不足。

---

关联 [[finagent-miaoxiang-mcp]] [[finagent-llm-researcher-loop-hardening]] [[finagent-sector-alpha]] [[finagent-dt-inst-net-factor]] [[finagent-fundamental-factor]]
