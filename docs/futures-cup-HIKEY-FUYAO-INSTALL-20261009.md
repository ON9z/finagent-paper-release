> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ hikey / 同花顺金融数据 API（Fuyao）安装报告（2026-10-09 00:3x）

> ⚠ 触发者 = 你给的文档 https://fuyao.aicubes.cn/docs/api-reference/overview/ + 「装 hikey」
> ⭐ **结论：`hikey` 不在 PyPI** ⇒ ⭐ **正确装法 = 从源码装**（⚠️ GitHub 不通 ⇒ 走 **Gitee 镜像**）✓

## 一、⭐⭐⭐⭐⭐ 这是什么

| 项 | 值 |
|---|---|
| ⭐ 名称 | ⭐ **同花顺金融数据 API**（Fuyao）|
| ⭐ Base URL | `https://fuyao.aicubes.cn` |
| ⭐ 鉴权 | ⭐ **`X-api-key` 请求头**（⚠️ 或环境变量 `HITHINK_FINANCE_API_KEY`）|
| ⭐ 响应 | 统一信封 `{code,message,request_id,data:{timestamp,item}}` |
| ⭐ 限流 | ⚠️ **不限累计次数** ⇒ ⚠️ 但 HTTP 429 / `code=4001` 表示被限流 |
| ⭐ MCP | ⭐ 同一 capability 也暴露为 **MCP Tools**（⚠️ 与 PandaAI 的 MCP 不同 ⇒ ⚠️ **这个是本地的、无 OAuth 问题**）|

## 二、⭐⭐⭐⭐⭐ 与期货大赛【直接相关】的 21 个接口

| 接口 | ⭐ 用途 |
|---|---|
| ⭐ **`futures-varieties`** | 期货品种清单 |
| ⭐ **`futures-contracts`** / `futures-contract-detail` | 合约清单/详情 |
| ⭐ **`futures-main-continuous`** / `futures-main` / `futures-secondary-main` | ⭐ **主连 / 主力 / 次主力** |
| ⭐⭐ **`futures-contract-positions`** | ⭐ **合约持仓** |
| ⭐⭐ **`futures-contract-position-history`** | ⭐ **持仓历史** |
| ⭐ **`futures-variety-positions`** / `futures-company-variety-positions` / `futures-position-companies` | ⭐ **品种/公司持仓** |
| ⭐⭐ **`futures-warehouse-receipts`** | ⭐⭐ **仓单**（⚠️ 我【从未有过】的基本面数据）|
| ⭐⭐ **`futures-latest-basis`** / `futures-basis-history` | ⭐⭐ **基差**（⚠️ 我【从未测过】的维度）|
| ⭐ **`futures-commodity-indexes`** | ⭐ 商品指数 |
| ⭐ **`futures-trading-schedule`** / `futures-session-timeline` | ⭐ **交易日/交易时段** |
| ⭐ **`futures-intraday`** / `futures-daily` | ⭐ **分时 / 日线** |
| ⭐ `futures-variety-plates` | 品种板块 |

⇒ ⭐⭐ **即：⭐ 它能补我两个【从未有过】的维度：⭐ 仓单 + 基差** ✓

## 三、⭐⭐⭐ 安装过程（⚠️ 照实 · 含踩坑）

| # | 步骤 | ⭐ 结果 |
|---|---|---|
| **1** | `pip install hikey` | ⛔ **PyPI 没有**（`No matching distribution found`）|
| **2** | 查官方文档 | ⭐ **SDK 从 monorepo 源码装**（⚠️ 不是独立 PyPI 包）|
| **3** | `git clone github.com/HiThink-Tech/Financial-API` | ⛔ **GitHub 连不上**（`port 443 timeout`）|
| **4** | ⭐ **`git clone gitee.com/HiThink-Tech/Financial-API`** | ⭐ **成功**（⚠️ 官方 Gitee 镜像）|
| **5** | `pip install -e ./python` | ✅ **成功**（⚠️ 包名 `marketdb` v0.1.0）|
| **6** | 验证 CLI | ✅ **`fuyao --help` 出 62 个能力** |

⭐ **安装位置**：`C:/Users/<USER>\Financial-API`（⚠️ 在 FinAgent 仓库【之外】⇒ ⛔ 不污染账本）
⭐ **CLI 入口**：`python python\toolkit\fuyao\scripts\fuyao.py <capability> [args]`

## 四、⚠️ 踩到的副作用（⚠️ 我修了）

| # | 问题 | ⭐ 处理 |
|---|---|---|
| **1** | ⚠️ 装它把 **numpy 2.2.2 → 1.26.4** | ⭐ **我恢复为 2.4.6**（⚠️ 因 `akquant` 要求 ≥2.2.2）|
| **2** | ⚠️ `panda-data 1.0.1` 要求 `numpy<2.0` | ⚠️ **残留警告**（⚠️ 但不影响 FinAgent 核心与我的脚本）|
| **3** | ⭐ 验证 | ✅ `akshare`/`tqsdk`/`sklearn`/`scipy`/`duckdb`/`pyarrow` 全正常 · ✅ **FinAgent `scheduler` 可导入** |

## 五、⛔ 唯一缺的东西：**API Key**

```
⛔ 报错原文：[fuyao runtime error] HITHINK_FINANCE_API_KEY or the user credential
              file is required. Create an API key at https://fuyao.aicubes.cn/admin/
⇒ ⭐ **需要你登录同花顺账号** ⇒ 在 https://fuyao.aicubes.cn/admin/ 【创建 API Key】
⇒ ⭐ 然后设环境变量 `HITHINK_FINANCE_API_KEY`（⚠️ 或写用户级 `hithink-finance/credentials.env`）
```
⛔ **我拒绝臆造凭据**（⚠️ 也无法替你登录）⇒ ⭐ **这一步需要你** ✓

## 六、⭐⭐⭐ 拿到 key 后我立刻能做什么（⚠️ 两个新维度）

| # | 动作 | ⭐ 价值 |
|---|---|---|
| **1** | ⭐ **抓 `futures-warehouse-receipts`**（仓单）| ⭐⭐ **仓单增减 ⇒ 供需 ⇒ 可能预测价格**（⚠️ **我从未测过**）|
| **2** | ⭐ **抓 `futures-latest-basis` + `futures-basis-history`**（基差）| ⭐⭐ **基差是商品最经典的因子**（⚠️ 我之前只有 152 个观测 ⇒ ⭐ **这个能给全量**）|
| **3** | ⭐ 抓 `futures-main` / `futures-secondary-main` | ⭐ **解决"换月识别"**（⚠️ 我之前靠 OI 猜 ⇒ ⭐ **这个能给官方主力**）|
| **4** | ⭐ 抓 `futures-intraday` | ⭐ 补分钟数据（⚠️ 与 `minute_bars.db` 交叉验证）|

## 七、⭐ 状态

| 项 | 值 |
|---|---|
| ⭐ 有效交易日 | **1 / 60** |
| ⚠️ 持仓 | `RB2701.SHF` 1 手 · 今仓（→ 明日变昨仓）|
| ⭐ **新增能力** | ⭐ **Fuyao/同花顺 API（62 能力 · 21 期货）** |
| ⛔ **待你** | ⛔ **签发 `HITHINK_FINANCE_API_KEY`** |
| ⭐ 下一窗口 | **10-09 09:00**（层 1）· **10-09 21:00**（层 3 · ⭐ **CL 10-08 = +4.31% ⇒ 做多**）|
