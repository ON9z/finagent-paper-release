# FinAgent：中国金融市场的纸面交易研究原型

[English](README.md) | 中文 | [日本語](README.ja.md)

[![License: MIT + CC BY 4.0](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue)](#许可)
[![Verify](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml/badge.svg)](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml)
![Release](https://img.shields.io/badge/release-v0.2.6-blue)
![Status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

生命周期： 研究发布 v0.2.6（2027-01-01；日期口径 UTC+8）。已冻结，仅接受勘误。作者： Jiadong Lin（林嘉栋），独立研究者；勘误请走 GitHub issues。

v0.2.1 说明： 数据库修复（`src/data/storage/database.py` 中的 `init_db` / `drop_db` / `backup_db`，以及默认数据库路径走 `get_data_dir()`）自 v0.2.1 引入，后续补丁保留。下文记录的 `finagent db init` / `db status` / `db backup` 命令自 v0.2.1 起可用，不在 v0.2.0 tag 中。

> 这是什么？ FinAgent 是一个面向中国金融市场的分析与纸面交易研究原型，覆盖 A 股、基金、债券、指数和可转债。它包含行情数据管线、技术/市场状态分析、因子研究循环、LLM 编排层、向量记忆库、双账户纸面交易模拟器和本地网页仪表盘。系统只用模拟账户——不接券商，也没有自动实盘下单路径；另有一本手工实盘记录簿（`src/agent/live_track.py`），只记录人在券商终端录入的真实成交。
>
> 重点是什么？ 更有参考价值的是那份 28 条主张台账（C01–C28）：它记录了这个项目能证明什么、不能证明什么——部分主张只在限定范围内保留，两条仪器混淆（问题出在测量工具，而不是模型），一条撤回，两条未核。整份记录以负结果为主。

适合谁：对 LLM 智能体编排、以及纸面交易研究原型的审计式主张台账感兴趣的读者。它不是实盘交易系统，没有自备数据和 API key 也跑不成完整产品。仓库体积约 149 MB（解压后 8,907 个文件；压缩约 57 MB）。

## 先看结论

- **是什么。** FinAgent 应用代码的脱敏公开版：`src/` 下 351 个 Python 文件、`tests/` 465 个 Python 文件 + 2 个 fixture、`evals/` 评测代码、`scripts/` 1,792 个 Python 文件、`docs/` 6,104 个文件的研究档案，以及聚合结果。
- **不是什么。** 不是实盘交易系统，不接券商，不是投资建议，也不声称 alpha 或优越性。两个研究用模拟账户被只读守卫禁止下单（`FAST_TRACK_READ_ONLY = True`）；`replay_*` 账户只用于模拟回放。
- **台账。** 28 条裁决过的主张：23 条保留（限定范围内；C28 明确标为探索性）、2 条仪器混淆（C01、C11）、1 条撤回（C14）、2 条未核（Markdown 表里的 C02、C18）。关键案例：C14 撤回（158/164 条程序蒸馏样本硬编码训练股票代码）；C11 仪器混淆（61 因子预筛：44 弱/6 反向/6 不可测/5 待过闸；台账的“硬性闸门 0/61”不引用）；C28 探索性（六臂选股对比未检出 alpha）。
- **排除了什么。** 行情数据库、分钟线、生成因子、冻结评测任务集、模型权重、凭据和旧 `.git` 历史。没有它们，完整流水线、网页仪表盘和数值评测都无法复现。旧凭据是否已轮换无法验证，也不声称已吊销。

从这里开始： 5 分钟 → 读[主张台账](#28-条主张台账c01c28)；想运行 → [快速开始](#快速开始与验证)；想审计这个包 → `python -X utf8 verify.py`。

![FinAgent 主张台账状态总览](assets/overview.svg)

## 仓库全貌

| 项目 | 仓库里的情况 |
|---|---|
| 语言/运行环境 | Python（`pyproject.toml` 要求 >=3.11；`verify.py` 只用标准库，3.10+ 可跑） |
| 入口 | Typer 命令行（`finagent ...`，8 个命令组、28 条命令）和本地 HTTP 仪表盘（`python -m src.web_server`，默认端口 8888） |
| 存储 | SQLAlchemy（28 个 ORM 模型、12 个具体 repository + `BaseRepository`）；SQLite 存行情、分钟线、agent 记忆、replay——数据库不在仓库里 |
| LLM 层 | OpenAI 兼容客户端，通过环境变量配置（代码里主用 DeepSeek）；不含任何 key |
| 交易模式 | 只有纸面交易。两个研究用模拟账户（`main_paper`、`portfolio_2`）被只读守卫禁止下单；`replay_*` 只用于模拟回放；日历驱动的执行台账是纸面工作流 |
| 证据 | `docs/mc4-conclusion-ledger-20261214.md` 和 `.jsonl`（C01–C28），以及评测代码和聚合结果 |
| 包检查 | `python -X utf8 verify.py`（只查 manifest 哈希、文件类型、凭据、PII；不重跑科学实验） |

## 28 条主张台账（C01–C28）

台账（`docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`，日期 2026-12-14）为每条主张登记缺陷码（D1–D18、D24）、证据等级（E1–E3）和裁决状态。Markdown 台账由 JSONL 经 `scripts/build_ledger_md.py` 生成；状态分布由 `scripts/count_ledger.py` 输出：

| 状态 | 条数 | 编号 |
|---|---:|---|
| 保留（限定范围内） | 23 | C03–C10、C12、C13（逐条限定）、C15–C17、C19–C27、C28（探索性） |
| 仪器混淆（问题出在测量工具，而不是模型） | 2 | C01、C11 |
| 撤回 | 1 | C14 |
| 未核 | 2 | C02（Markdown 表；见下方说明）、C18 |

关键案例（台账原文要点）：

- **C14——撤回（旧管线）。** 158/164 条程序蒸馏样本硬编码了训练股票代码（G1 复测 159/164：code 158、date 72、return_const 61）。缺陷 D11、D16。在训练行上跑得通只证明“这一行算得出金标”，不证明泛化；硬编码的程序照样能通过。
- **C11——仪器混淆，不引用。** 台账记“因子硬性闸门 0/61 通过；LLM 选股≈随机”，缺陷 D14（自建因子库，用户否决），等级 E2。底层 61 因子普查只是预筛，不是十道闸门的判决：它报的是 44 个弱/未决、6 个反向、6 个不可测、5 个候选待过十道闸门和盲 holdout（T=61；34 个月度决策日，2024-01 至 2026-11）。
- **C28——保留（探索性）。** 六臂选股对比（50 题）未检出 alpha：base −0.907（49）、v8r −1.401（50）、p2f1 −0.789（49）；DeepSeek −0.816，CI [−2.71, 1.05]；i问财 +0.474，CI [−1.67, 2.47]；RankIC 全≈0 且 CI 含 0。数字照录台账，台账未记单位；括号内为 n。缺陷 D13；台账注明 n=10 个日期、功效不足，并把 C28 降为探索性。
- **C02——Markdown 表写成之后又复核过。** Markdown 行写“未核（不显著）”（v1 0.774 对 0.677）；JSONL 审计块补上 b=5、c=2、p=0.4531，并记录“已复测(F1)”：F1 0.935 对 0.677，b=8，c=0，p=0.0078，n=31，并注明风险提示覆盖回归（0.839 对 0.968）。以 JSONL 为较新的记录；论文引用的对账说明 `docs/ledger_reconciliation.md` 不在本次发布里。

Markdown 台账由 `scripts/build_ledger_md.py` 从 JSONL 生成；`scripts/count_ledger.py` 输出统一计数（28 条主张：保留 23、仪器混淆 2、撤回 1、未核 2；D24 行是缺陷登记，不计入主张）。C02 按已发布的状态表计为未核，尽管 JSONL 审计块记录了 F1 复测。

## 架构

```mermaid
flowchart TD
    DS[数据源:Sina、Baostock、Tencent、AKShare、i问财、妙想、Mootdx 等] --> ST[(SQLite 存储:market_data、minute_bars、agent_memory、replay)]
    ST --> AN[分析:regime、技术指标、板块轮动、情绪、追涨过滤等]
    AN --> AG[智能体与因子栈:Orchestrator 七阶段、TradingDaemon、SignalEngine、Strategist、RiskManager、因子库/回测器]
    AG --> SIM[纸面模拟:PaperBroker、DualPortfolioManager、ExecutionLedger;FAST_TRACK_READ_ONLY 守卫]
    SIM --> MEM[记忆、反思、学习、简报]
    MEM --> IF[CLI + 本地 HTTP API / 仪表盘]
```

决策循环（`AgentOrchestrator.run_daily_cycle`）依次运行 `observe → analyze → think → decide → act → reflect → brief`；非交易时段会跳过 `act`。`TradingDaemon` 负责盘中扫描。

## 仓库内容

### 数据层 `src/data/`（62 个 Python 文件）
- `sources/`：Sina、Baostock、Tencent、AKShare、i问财、妙想、Mootdx、iTick、TH Finance、ZZShare 的客户端，以及 `source_chain.py` 回退链。
- `market/`：股票、指数、基金、ETF 扫描、龙虎榜、融资融券、北向资金、大宗交易、基金持仓、涨停池、期货日线/分钟线辅助、公告等。
- `news/`：抓取器、jieba NLP 管线、规则情绪、政策抽取。
- `storage/`：SQLAlchemy 引擎、28 个 ORM 模型、12 个具体 repository（另有 `BaseRepository`）。
- 数据放在仓库外。`config/default.yaml` 用 `system.data_root` 解析路径（这里脱敏为 `<EXCLUDED_DATA_ROOT>`）；预期数据库是 `market_data.db`、`minute_bars.db`、`agent_memory.db`。回放库（`replay.db`）在 `src/replay/replay_db.py` 里单独配置。

### 分析层 `src/analysis/`（20 个 Python 文件）
市场状态（regime）、技术指标与 ATR 止损、板块轮动、基本面、市场宽度、市场结构、情绪与短线情绪、选股筛选、图表计算、北向分析、追涨过滤、涨停规则、恐慌极值、收益归因。

### 智能体与因子研究 `src/agent/`（141 个 Python 文件）
- **决策循环**：`AgentOrchestrator.run_daily_cycle` 依次跑上面七个阶段。`TradingDaemon` 负责盘中扫描；周围有 `SignalEngine`、`Strategist`、`RiskManager`、`paper_risk`、`risk_budget`、`goal_ledger`。
- **因子栈**：`factor_library`、`factor_backtester`、`factor_researcher`、`factor_graveyard`、`factor_registry`、`factor_units`、`finance_pit_factors`。因子研究线另见 [factor-falsification 仓库](https://github.com/ON9z/factor-falsification-release)。
- **记忆与学习**：`memory.py`（SQLite 向量记忆）、`reflector.py`、`learning_officer.py`、`memory_auditor.py`、`attribution.py`、`outcome_attribution.py`、`review_system`、`briefing.py`。
- **回放**：`src/replay/`（8 个 Python 文件）使用独立的 `replay.db`；`replay_*` 账户只在这个回放引擎里成交，不受 `FAST_TRACK_READ_ONLY` 门禁限制。

### 纸面交易与执行轨 `src/simulation/`（16 个 Python 文件）、`src/agent/execution_pipeline.py`
- `PaperBroker`、`PaperPortfolio`、`DualPortfolioManager`、`constraints`、`fee_calculator`、`matching`、`metrics`、`backtester` 实现 A 股纸面规则：T+1、涨跌停、印花税与费用、滑点、仓位约束。费率模型：佣金 0.025%（最低 5 元）、印花税卖出 0.05%、过户费 0.001%（2022-04-29 起沪深两市 0/3/6 开头的股票，ETF/基金不收）。
- 两个研究用模拟账户：
  - Hunter（`main_paper`，5 万元）——盘中快速交易路径；
  - Validator（`portfolio_2`，50 万元）——盘后分析路径。
- `FAST_TRACK_READ_ONLY = True` 禁止 `main_paper`/`portfolio_2` 下单（下单返回状态 `SKIPPED`）。
- 另有一条并行的、日历驱动的执行轨：`src/agent/execution_pipeline.py` 和 `src/simulation/execution_ledger.py`。它做盘前打新提醒、尾盘闲置现金逆回购（GC001/R-001）、盘后结算、红利低波调仓、恐慌逆向调仓、中签卖出处理；写入执行账本（8 张 `exec_*` 表）。它按确定性规则运行，不接券商，不是实盘通道。
- `src/agent/live_track.py` 是一本手工实盘成交记录簿（“Track B”，账户 `live_track`，成交存在 `exec_fills`）：人在券商终端下单，再把真实成交录入，用来对比纸面成本模型没有覆盖的滑点和真实费用。仓库不含券商 SDK、自动下单接口，也不含这条轨道的任何实盘数据。

### 接口
- 命令行（Typer）：8 个命令组、28 条命令——`data`、`news`、`sim`、`analyze`、`agent`、`db`、`schedule`、`benchmark`。例如 `finagent data fetch`、`finagent analyze regime`、`finagent agent briefing`、`finagent sim portfolio`、`finagent db status`、`finagent schedule run-daily`、`finagent benchmark run`。
- 本地仪表盘：`python -m src.web_server` 提供页面和 `/api/` JSON 接口（dashboard、market、portfolio、trading_day、run_daily、memories、briefing、search、quote、scheduler、memory_audit、cashflow、compare、goals、pnl、trades、health 等）。`docs/ARCHITECTURE.md` 说明进程角色：web server + 进程内 TradingDaemon + 调度器 + 健康监控。默认只绑定 `127.0.0.1:8888` 且没有鉴权；要用 `FINAGENT_WEB_HOST=0.0.0.0` 显式暴露（仅限可信网络）。

### 评测、台账与文档
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`：上面描述的 28 条主张台账。
- `research/` 有一个小型 vibe-coding pilot（`research/vibe_coding/`：README、`eval_vibe.py`、`run_api_baseline.py`、`specs.jsonl`、fixtures）。
- `evals/`（63 个文件）：L0 确定性评测集（`evals/README.md`、`evals/run.py`、`evals/tasks.jsonl`，32 条任务：tool_call 10、extract 8、classify 8、format 6）、MC4 exam v3/v4/v5 代码、契约判据（contract ruler）与契约形状评测、以及生成脚本（61 因子预筛脚本在 `scripts/_mc4_factor_sweep.py`）。冻结回放样本（`evals/replays/`）和含 A 股价格、公告或股票映射的冻结任务集已排除，所以 `evals/README.md` 里的 `--replay evals/replays/known_good.jsonl` 示例在发布版里跑不通；`--live` 需要你自己的 API key。
- `docs/` 是很大的研究档案（6,104 个文件，多为 Markdown；102 个子目录，顶层 46 个），覆盖 MC4、LLM 生命周期审计、因子研究和历史 futures-cup 笔记。它不是一份统一的最新手册：建议从 `docs/ARCHITECTURE.md`（2026-09-26 快照）、`docs/mc4-conclusion-ledger-20261214.md`、`docs/mc4-definitions-v2-20261216.md`、`docs/llm-lifecycle-paper-20261029/`、`docs/PRE_RELEASE-SECURITY.md` 入手。部分旧笔记含已被取代的结论。
- `tests/` 有 465 个 Python 文件（458 个 `test_*.py`、`conftest.py`、6 个 `__init__.py`）；`scripts/` 有 1,792 个 Python 文件（含原始根目录脚本所在的 `scripts/root_scripts/`）。

## 快速开始与验证

包完整性检查（只靠本仓库就能跑；Python 3.10+，只用标准库；CI 用 3.12）：

```bash
python -X utf8 verify.py
```

预期输出（实测）：

```json
{
  "ok": true,
  "package": "finagent",
  "files": 8907,
  "bytes": 148856855,
  "errors": [],
  "error_count": 0
}
```

它检查 manifest 哈希、禁止的文件类型/路径、凭据与 PII 模式。它不运行应用、测试或评测；检查通过只表示这个包完整，不代表科学结论被复现。2027-01-01 审计机实测 8,907 个文件约 59 秒（耗时随机器变化）。辅助脚本 `scripts/check_overview_svg.py` 从台账 JSONL 重算概览图计数，并在 CI 中运行。`docs/` 下的归档笔记可能含 `C:/Users/<USER>` 之类的占位机器路径；不随包发布真实用户名。

要运行应用（需要 Python >=3.11 和仓库里没有的数据）。按目的选安装档位：

| 读者 | 安装 | 得到什么 |
|---|---|---|
| 只读台账和文档 | 不装 | 无需安装 |
| 运行 CLI、建表结构 | `pip install -e .` | 核心依赖（typer、rich、pyyaml、python-dotenv、structlog、sqlalchemy、schedule） |
| 拉行情数据或看仪表盘 | `pip install -e ".[data]"` | 加装 akshare、pandas、numpy、jieba、httpx |
| 用 LLM 层 | `pip install -e ".[llm]"` | 加装 openai、httpx、jinja2 |
| 跑测试 / 完整开发 | `pip install -e ".[dev,data,llm]"` | 加装 pytest 及 data、llm 依赖 |

```bash
pip install -e .                  # 基础档；附加依赖见上表
cp .env.example .env              # 填入你自己的 API key；不要把 .env 提交进仓库
# 编辑 config/default.yaml：system.data_root 指向你的本地数据目录
finagent db init                  # 在 <data_root>/database/market_data.db 建空表结构（28 张表）
finagent data fetch               # 从已配置的数据源拉取行情（可用网络时）
finagent db status                # 看各表行数；`finagent db backup` 写 <data_root>/backup.db
finagent --help
python -m src.web_server          # 本地仪表盘 http://localhost:8888
```

行情数据库、分钟线、回放样本、模型文件和 judge/LLM 凭据都不在仓库里。没有它们，完整流水线、网页仪表盘和数值评测无法复现。仓库没有任何实盘券商连接。

无行情数据、无 API key 的冒烟测试：`python scripts/demo_coldstart.py` 会在 `FINAGENT_DATA_DIR`（或 `--data-dir`）下建立 28 张表的空结构并插入少量合成行，然后打印启动仪表盘的命令。预期输出：`demo database: ... (28 tables, synthetic rows in stock_daily)`，随后是 `start the dashboard: python -m src.web_server`。这些行是合成数据，只用来确认存储层能启动，不是行情数据。

不要随手运行 `finagent schedule run-daily`：自动调度已退役，但这个手工入口仍在代码里，会重跑整条流水线，并可能与 `web_server` 的进程内调度器重复（见该命令 docstring 与台账 A65）。

维护说明：任何文件改动都必须重算 `MANIFEST.json` 并更新上面 `verify.py` 的预期输出，否则 CI 的 `verify.py` 会失败（见 `scripts/` 与发版说明）。

数据库与记忆向量库。 `finagent db init` 在 `<system.data_root>/database/market_data.db` 建立空表结构（28 张表）；`finagent data fetch` 等命令从数据源填充。`agent_memory.db` 由 `src/agent/memory.py` 首次使用时创建 —— SQLite 向量记忆，嵌入来自 `sentence-transformers` 的 `paraphrase-multilingual-MiniLM-L12-v2`（384 维）；没有 sentence-transformers 时退化为确定性的 384 维 hash 向量（`_simple_embed`）；向量以 `.npy` BLOB 存储。`minute_bars.db` 与 `replay.db` 同样是本地运行期数据库（四个库都不随仓库发布）。

### 冷启动清单

`pip install -e .` 之后，没有任何数据和 API key 时能做什么：
- 读 28 条主张台账与本 README（无需安装）；
- `finagent db init` 建立 28 张表的空结构；`finagent db status` 显示空表；
- `finagent --help` 列出 8 个命令组、28 条命令。

需要你自备的输入（不随仓库发布）：
- 含 `DEEPSEEK_API_KEY` 的 `.env`（LLM 功能需要）；
- 行情数据：`finagent data fetch`，或把 `config/default.yaml` 的 `system.data_root` 指向已有数据库；
- 仪表盘在空库上能启动，但页面要等数据拉取后才有内容；`evals/` 回放需要自备 fixture 或 `--live`。

## 排除了什么，以及安全说明

- **市场数据**：所有 A 股/期货数据库、分钟线、生成因子、缓存、冻结评测任务集、逐股 dump、事件收益 CSV、因子原始序列。
- **凭据与历史**：`.env*`（只保留占位 `.env.example`）、beta API key/invite 文件、`*.secret`、任何旧 `.git` 历史。`docs/PRE_RELEASE-SECURITY.md` 记录了旧 git 历史含 API key；这里是干净树，没有那段历史。旧凭据是否已轮换无法从这里验证，本仓库也不声称它们已吊销。
- **个人与运行数据**：日志、会话记录、简历、本地用户路径、主机名、邮箱、平台 ID、GitHub handle 已排除或脱敏。`verify.py` 只报告 manifest/格式/凭据/PII 检查。
- **第三方内容**：模型权重和第三方论文/仓库不再分发。
- **运维提示**：本地仪表盘默认只绑定 `127.0.0.1:8888`、没有鉴权，还包含可以触发每日运行的接口。设置 `FINAGENT_WEB_HOST=0.0.0.0` 会暴露到所有网卡；只在可信网络上这样做。

## 范围与局限

- FinAgent 是只用模拟账户的研究原型：不是实盘交易系统，不接券商，没有自动实盘下单路径，这里没有任何投资建议。
- **不声称 alpha。** C28 是探索性的（未检出 alpha，CI 含 0）；C11 仪器混淆、不引用。“未检出”不等于证明不存在。
- **不声称超越老师或产品。** C03 是 n=40 的描述性对比；C27 记为“未胜、线关闭”，不写“证明失败”。
- **不声称通用金融能力。** 各面得分取决于协议、提示词和 schema；不存在单一总分。
- **台账不是完整审计。** 正式裁决 28 条主张，对照 4,373 张候选卡片的审计全集（2026-12-14 审计时已入台账 26 条，C27/C28 是后补的）；未入台账的文档是历史笔记，不是结果。
- **不能脱离原机复现**；数值复现需要被排除的数据和外部模型/API 访问。
- 代码 MIT，文档 CC BY 4.0。

## 术语表

| 术语 | 含义 |
|---|---|
| CI | 台账里记录的置信区间；“CI 含 0”表示区间跨过 0 |
| CLEL | 结论台账（2026-12-14）：28 条裁决主张 C01–C28，含缺陷码、证据等级与状态 |
| program-distillation（程序蒸馏） | 用老师模型产出的程序/过程来训练模型（C14 涉及 v9 程序蒸馏语料） |
| face scores（四面得分） | `scripts/_mc4_v8_eval.py` 里四个评测集的得分：A = 30 题多算子集（code 输出 schema）、B = dev40、C = OOD200、D = 复合干净两族 50；依赖协议、提示词与 schema |
| `D1`–`D18`、`D24` | 台账的缺陷登记码（每个 ID 对应一种测量/设计缺陷；见 `docs/mc4-conclusion-ledger-20261214.md`） |
| `E1`–`E3` | 台账记录的“证据等级”码（台账规则：证据等级 ≥ E3 才可保留） |
| RankIC | 排序信息系数（因子得分与前向收益的秩相关），用于 C28 选股对比 |

## 常见问题

<details>
<summary><b>这是一个实盘交易机器人吗？</b></summary>

不是。仓库没有券商 SDK 或下单 API。`FAST_TRACK_READ_ONLY = True` 让 `main_paper` 和 `portfolio_2` 的下单返回 `SKIPPED`。`src/agent/live_track.py` 只记录人工录入的成交。
</details>

<details>
<summary><b>它能赚钱吗？有 alpha 吗？</b></summary>

不声称 alpha。C28（六臂选股）报告未检出 alpha，CI 含 0；C11（61 因子预筛）仪器混淆、不引用。“未检出”不等于证明没有这种能力。
</details>

<details>
<summary><b>台账是什么？为什么是 28 条？</b></summary>

CLEL（2026-12-14）：只有正式裁决的主张才有编号。每条带缺陷码（D1–D18、D24）、证据等级（E1–E3）和状态（保留、仪器混淆、撤回、未核）。规则：没有编号就不入账。
</details>

<details>
<summary><b>C14 为什么被撤回？</b></summary>

158/164 条程序蒸馏样本硬编码了训练股票代码（G1 复测 159/164）。在训练行上通过只证明程序能算出金标，不证明泛化。
</details>

<details>
<summary><b>C11 记录了什么？</b></summary>

“因子硬性闸门 0/61 通过；LLM 选股≈随机”，标记为仪器混淆（D14）、不引用。底层 61 因子普查只是预筛：44 个弱/未决、6 个反向、6 个不可测、5 个候选待过十道闸门和盲 holdout。
</details>

<details>
<summary><b>为什么 Markdown 表和 JSONL 在部分主张上不一致？</b></summary>

Markdown 台账由 JSONL 经 `scripts/build_ledger_md.py` 生成，`scripts/count_ledger.py` 输出统一计数。C02 在已发布状态表里仍记“未核（不显著）”，而 JSONL 审计块记录 F1 复测（0.935 对 0.677，b=8，c=0，p=0.0078，n=31），同时标注限定（风险提示覆盖 0.839 对 0.968）。
</details>

<details>
<summary><b>我能复现这些数字吗？</b></summary>

只靠本仓库不行。行情数据、冻结任务集、回放样本、模型权重和凭据都已排除。这里有的是代码和聚合结果；开箱即用的只有 `verify.py`。
</details>

<details>
<summary><b>我能用自己的数据跑它吗？</b></summary>

可以，需要 Python >=3.11：`pip install -e ".[dev]"`，把 `.env.example` 复制成 `.env`，在 `config/default.yaml` 里把 `system.data_root` 指向你的数据目录。流水线和仪表盘需要你自己的数据库；单元测试还需要 dev 依赖。
</details>

<details>
<summary><b>API key 那件事是怎么回事？</b></summary>

旧 git 历史里含过 key（见 `docs/PRE_RELEASE-SECURITY.md`）。本次发布是不含那段历史的干净树，也不含任何凭据。是否轮换无法验证，也不作声称；发布者应当轮换任何旧 key。
</details>

<details>
<summary><b>两个模拟账户是什么？</b></summary>

Hunter（`main_paper`，5 万元）是盘中快速交易路径；Validator（`portfolio_2`，50 万元）是盘后分析路径。两者都是纸面账户，被 `FAST_TRACK_READ_ONLY` 禁止下单。另有一条独立的日历驱动执行台账，属于纸面工作流，不是券商接入。
</details>

## 引用

```bibtex
@software{lin_finagent_2026,
  author  = {Lin, Jiadong},
  title   = {FinAgent: A Paper-Trading Research Prototype for Chinese Financial Markets},
  year    = {2026},
  version = {0.2.6},
  url     = {https://github.com/ON9z/finagent-paper-release},
  note    = {Paper-trading research prototype; C01-C28 claims ledger; no alpha claim}
}
```

论文标题为 *FinAgent: A Paper-Trading Prototype for Chinese Financial Markets and What Its Claims Ledger Could Establish*（作者 Jiadong Lin，林嘉栋）。arXiv 投稿待定（需要 endorser），目前没有 arXiv 编号。机器可读的引用元数据在 `CITATION.cff`。

## 许可

代码采用 MIT License（`LICENSE`）；文档采用 CC BY 4.0（`LICENSE-CC-BY-4.0`）。适用范围、排除项与免责声明见 `LICENSING.md`。GitHub 会把根目录 `LICENSE` 识别为 MIT。

## 相关发布

这四个仓库是同一个研究计划的独立发布；数字不能跨仓库合并。

| 仓库 | 是什么 | 方向 |
|---|---|---|
| FinAgent（本仓库） | 中国金融市场的纸面交易研究原型 + 28 条主张台账 | LLM 智能体与评测治理 |
| [RAG 评测](https://github.com/ON9z/rag-evaluation-release) | 检索覆盖不等于答案正确：一次小型 RAG 评测 | LLM 评测与测量 |
| [Factor Falsification](https://github.com/ON9z/factor-falsification-release) | 42 个预设 A 股因子单元的十道闸门验证：0 个存活 | 因子研究 |
| [PandaAI Mining](https://github.com/ON9z/pandaai-mining-release) | PandaAI 因子挖掘探索：五因子池，不声称 alpha | 因子研究 |

`-release` 后缀表示本研究计划的脱敏、带版本的公开发布。Factor Falsification 的更早快照（2026-09-05）已归档于[遗留快照仓库](https://github.com/ON9z/factor-falsification-legacy)，已被 `-release` 仓库取代。同一作者的其他工作：[agent-lessons](https://github.com/ON9z/hoh-lun-ong-gow) —— 长程 AI Agent 协作的失效模式与工程准则（活跃维护）。
