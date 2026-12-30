# FinAgent：中国金融市场的纸面交易研究原型

**English** | [中文](README.zh.md) | [日本語](README.ja.md)

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent 是一个面向中国金融市场的分析和纸面交易研究原型，覆盖 A 股、基金、债券、指数和可转债。它只用模拟账户，不接券商，也没有实盘下单路径。这个仓库公开脱敏后的应用代码、测试、脚本、评测代码、文档档案和聚合结果，以及一份 28 条主张的台账：哪些结论在限定范围内保留，哪些被撤回、测量工具混淆或未核。

## 一眼看全

| 项目 | 仓库里的情况 |
|---|---|
| 语言/运行环境 | Python（`pyproject.toml` 要求 >=3.11；`verify.py` 只用标准库，3.10+ 可跑） |
| 入口 | Typer 命令行（`finagent ...`）和本地 HTTP 仪表盘（`python -m src.web_server`，默认 `localhost:8888`） |
| 存储 | SQLite：行情库、分钟线、agent 记忆、replay；**数据库不在仓库里** |
| LLM 层 | OpenAI 兼容客户端，通过环境变量配置（代码里主用 DeepSeek）；**不含任何 key** |
| 交易模式 | 只有纸面交易。两个研究用模拟账户被只读守卫禁止下单；另有独立的日历驱动执行台账，属于纸面工作流 |
| 证据 | `docs/mc4-conclusion-ledger-20261214.md` 和 `.jsonl`（C01–C28），以及评测代码和聚合结果 |
| 包检查 | `python -X utf8 verify.py`（只查 manifest、文件类型、凭据和 PII；不重跑科学实验） |

## 架构

```
数据源                        存储                        分析                    决策/智能体
Sina、Baostock、Tencent  ->  SQLite（行情、分钟线、   ->  regime、技术指标、   ->  Orchestrator（七阶段）
AKShare、i问财、妙想、        agent 记忆、replay）     板块、情绪、追涨过滤…      TradingDaemon（盘中）
Mootdx 等                                                 |                      SignalEngine、Strategist、
        |                                                 |                      RiskManager、因子栈
        v                                                 v                              |
  source_chain 降级链       SQLAlchemy 模型                                          纸面模拟
                                                                                      PaperBroker / Portfolio
                                                                                      DualPortfolioManager
                                                                                      ExecutionLedger（日历）
                                                                                             |
                                                                                             v
                                                                                      记忆/反思/学习
                                                                                      CLI + 本地 HTTP API
```

## 仓库内容

### 数据层 `src/data/`
- `sources/`：Sina、Baostock、Tencent、AKShare、i问财、妙想、Mootdx、iTick、TH Finance、ZZShare 的客户端，以及 `source_chain.py` 降级链。
- `market/`：股票、指数、基金、ETF 扫描、龙虎榜、融资融券、北向资金、大宗交易、基金持仓、涨停池、期货日线/分钟线辅助、公告等。
- `news/`：抓取器、jieba NLP 管线、规则情绪、政策抽取。
- `storage/`：SQLAlchemy 引擎、28 个 ORM 模型、13 个 repository。
- 数据放在仓库外。`config/default.yaml` 用 `system.data_root` 解析路径（这里脱敏为 `<EXCLUDED_DATA_ROOT>`）；预期数据库是 `market_data.db`、`minute_bars.db`、`agent_memory.db`、`replay.db`。

### 分析层 `src/analysis/`
市场状态（regime）、技术指标与 ATR 止损、板块轮动、基本面、市场宽度、市场结构、情绪与短线情绪、选股筛选、图形计算、北向分析、追涨过滤、涨停规则、恐慌极值、收益归因。

### 智能体与因子研究 `src/agent/`
- **决策循环**：`AgentOrchestrator.run_daily_cycle` 依次跑 `observe → analyze → think → decide → act → reflect → brief`。`TradingDaemon` 负责盘中扫描；周围有 `SignalEngine`、`Strategist`、`RiskManager`、`paper_risk`、`risk_budget`、`goal_ledger`。
- **因子栈**：`factor_library`、`factor_backtester`、`factor_researcher`、`factor_graveyard`、`factor_registry`、`factor_units`、`finance_pit_factors`。因子研究线另见 [factor-falsification 仓库](https://github.com/ON9z/factor-falsification-release)。
- **记忆与学习**：`memory.py`（SQLite 向量记忆）、`reflector.py`、`learning_officer.py`、`memory_auditor.py`、`attribution.py`、`outcome_attribution.py`、`review_system`、`briefing.py`。

### 纸面交易与执行轨 `src/simulation/`、`src/agent/execution_pipeline.py`
- `PaperBroker`、`PaperPortfolio`、`DualPortfolioManager`、`constraints`、`fee_calculator`、`matching`、`metrics`、`backtester` 实现 A 股纸面规则：T+1、涨跌停、印花税与费用、滑点、仓位约束。
- 两个研究用模拟账户：
  - Hunter（`main_paper`，5 万元）——盘中快速交易路径；
  - Validator（`portfolio_2`，50 万元）——盘后分析路径。
- `FAST_TRACK_READ_ONLY = True` 禁止 `main_paper`/`portfolio_2` 下单；`replay_*` 只用于模拟回放，不是实盘路径。
- 另有一条并行的、**日历驱动**的执行轨：`src/agent/execution_pipeline.py` 和 `src/simulation/execution_ledger.py`。它做盘前打新提醒、尾盘闲置现金逆回购（GC001/R-001）、盘后结算、红利低波调仓、恐慌逆向调仓、中签卖出处理；写入执行账本（`exec_*` 表）。它按确定性规则运行，不接券商，不是实盘通道。

### 接口
- 命令行（Typer）：`data`、`news`、`sim`、`analyze`、`agent`、`db`、`schedule`、`benchmark`。例如 `finagent data fetch`、`finagent analyze regime`、`finagent agent briefing`、`finagent sim portfolio`、`finagent db status`、`finagent schedule run-daily`、`finagent benchmark run`。
- 本地仪表盘：`python -m src.web_server` 提供页面和 `/api/` JSON 接口（dashboard、market、portfolio、trading_day、run_daily、memories、briefing、search、quote、scheduler、memory_audit、cashflow、compare、goals、pnl 等）。`docs/ARCHITECTURE.md` 说明进程角色：web server 进程内含 TradingDaemon、调度器和健康监控。

### 评测、台账与文档
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`：28 条裁决过的主张（C01–C28），带缺陷码、证据等级和状态：限定范围内保留（部分明确标为探索性）、测量工具混淆（问题出在评测工具而不是模型）、撤回、未核。
- 台账关键事实：C14 撤回（158/164 条程序蒸馏样本写死训练股票代码；训练行能跑通不等于能泛化）；C11 测量工具混淆、不引用（台账记“因子硬闸 0/61 通过”，但底层普查只是预筛：44 弱/未决、6 反向、6 不可测、5 个候选待过闸）；C28 探索性（六臂选股对比未检出 alpha）。
- `evals/` 是评测代码和生成器；含 A 股价格、公告或股票映射的冻结任务集已排除。
- `docs/` 是一个很大的研究档案（6,000+ 文件，绝大多数是 Markdown），覆盖 MC4、LLM 生命周期审计、因子研究以及历史 futures-cup 笔记。它不是一份统一的最新手册：建议从 `docs/ARCHITECTURE.md`（2026-09-26 快照）、`docs/mc4-conclusion-ledger-20261214.md`、`docs/mc4-definitions-v2-20261216.md`、`docs/llm-lifecycle-paper-20261029/`、`docs/PRE_RELEASE-SECURITY.md` 入手；部分旧笔记包含已被取代的结论。
- `tests/` 有 465 个测试模块；`scripts/` 是研究和运维脚本（原始根目录脚本在 `scripts/root_scripts/`）。

## 快速开始与验证

包完整性检查（只靠本仓库就能跑）：

```bash
python -X utf8 verify.py
```

它输出 JSON（`ok`、文件数、字节数、errors），检查 manifest 哈希、禁止的文件类型/路径、凭据与 PII 模式。它不会运行应用、测试或评测。

要运行应用（需要 Python >=3.11 和仓库里没有的数据）：

```bash
pip install -e .                  # 或：pip install -e ".[dev]"
cp .env.example .env              # 填入你自己的 API key；不要把 .env 提交进仓库
# 编辑 config/default.yaml：system.data_root 指向你的本地数据目录
finagent --help
python -m src.web_server          # 本地仪表盘 http://localhost:8888
```

行情数据库、分钟线、模型文件和 judge/LLM 凭据都不在仓库里。没有它们，完整流水线、网页仪表盘和数值评测无法复现。仓库没有任何实盘券商连接。

## 排除了什么，以及安全说明

- **市场数据**：所有 A 股/期货数据库、分钟线、生成因子、缓存、冻结评测任务集、逐股 dump、事件收益 CSV、因子原始序列。
- **凭据与历史**：`.env*`（只保留占位 `.env.example`）、beta API key/invite 文件、`*.secret`、任何旧 `.git` 历史。`docs/PRE_RELEASE-SECURITY.md` 记录了旧 git 历史含 API key；这里是干净树，没有那段历史。旧凭据是否已轮换无法从这里验证，本仓库也不声称它们已吊销。
- **个人与运行数据**：日志、会话记录、简历、本地用户路径、主机名、邮箱、平台 ID、GitHub handle 已排除或脱敏。`verify.py` 只报告 manifest/格式/凭据/PII 检查。
- **第三方内容**：模型权重和第三方论文/仓库不再分发。

## 范围与非主张

FinAgent 是只用模拟账户的研究原型。这里没有投资建议、实盘交易系统或 alpha 主张。台账把部分主张标为限定范围内保留、部分为测量工具混淆、一条撤回、部分未核；这些状态本身就是结果。代码 MIT，文档 CC BY 4.0。

相关仓库：[RAG 评测](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release)。
