> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ PandaAI 大赛 CLI 安装与授权 —— 完成报告（2026-10-08 17:0x）

> ⚠ 触发者 = 用户指示「**完整读取官方指南，按文档自动执行本地安装和只读验证**」
> ⭐ **我完整读取了 4 份文档（1 入口 + 3 辅助）并逐条执行** ✓
> ⚠️ **一个缺口：MCP 的 OAuth（⚠ 平台侧 OAuth 发现端点 404）** ✓
> ⛔ **本报告不输出任何 token / 密码 / 验证码 / 凭证文件内容** ✓

## 一、⭐⭐⭐⭐ 文档读取（⚠ 按文档要求「必须先读辅助文档」）

| # | 地址 | 状态 |
|---|---|---|
| **1** | `…/agent-install-guide/cli` | ⭐ **HTTP 200** ✓ |
| **2** | `…/skills/index.json` | ⭐ **HTTP 200** ✓ ⇒ ⭐ 技能 `panda-trading` |
| **3** | `…/skills/trading/SKILL.md` | ⭐ **HTTP 200** ✓ ⇒ ⭐ `version 0.6.7` · `agentSpecVersion 1.1.7` |
| **4** | `…/meta/agent-spec` | ⭐ **HTTP 200** ✓ ⇒ ⭐ `version 1.1.7` · **`minimumCliVersion 0.1.9`** |
⇒ ⭐ **四份全部读取成功 ⇒ 无需"停止并报告缺失"** ✓

## 二、⭐⭐⭐ 环境与安装（⚠ 按文档 1、2 节）

| # | 项 | 结果 |
|---|---|---|
| **1** | `node --version` | ⭐ **v24.18.0**（⚠ ≥18 ✅）|
| **2** | `npm --version` | ⭐ **11.16.0** ✓（⚠ 见下"一个坑"）|
| **3** | **安装前版本** | ⚠ **`0.1.19`**（⚠ 已满足 `minimumCliVersion 0.1.9`，⛔ 但非 latest）|
| **4** | **执行安装** | ⭐ `npm install --global @chongqingliangyunzhijing/contest-cli`（⚠ **不指定版本** ⇒ latest）⇒ ⭐ **`changed 2 packages`** ✓ |
| **5** | **安装后版本** | ⭐⭐ **`0.1.23`** ⇒ ⭐ **≥ 0.1.9 ✅ 且 = npm latest** ✓ |
| **6** | **Python SDK** | ⛔ **未安装**（⚠ **文档明确要求不安装**）✓ |

### ⚠️ 一个坑（⚠ 按文档要求"不修改系统安全策略"处理）
⛔ **`npm` 被 PowerShell 执行策略挡住**：`D:\New Folder\npm.ps1` 禁止运行脚本 ⇒
⭐ **我没有改执行策略** ⇒ ⭐ **改用 `D:\New Folder\npm.cmd`** ⇒ ✅ 成功 ✓

## 三、⭐⭐⭐ 交易 skill 安装（⚠ 按文档 3 节）

| 项 | 值 |
|---|---|
| 命令 | ⭐ `panda skill install --client claude --global` |
| 结果 | ⭐ **`✓ 已安装 1 个 skill 到 C:/Users/<USER>\.claude\skills`** ✓ |
| 文件 | ⭐ `C:/Users/<USER>\.claude\skills\panda-trading\SKILL.md` |
| ⭐ **`skill status`** | ⭐ **`installedVersion 0.6.7` = `requiredVersion 0.6.7` ⇒ `upToDate: true`** ✓ |
⇒ ⭐ **skill 与 `agent-spec` 要求的版本一致** ✓

⚠️ **照实说明**：⭐ **我不是 `claude` / `cursor` / `codex` 三者之一**（⚠️ 我的运行环境是 DSH）⇒
⭐ **所以我按文档只执行【适配一条】= `claude`**（⚠ 若你需要我也可以为 `codex`/`cursor` 再装）✓

## 四、⚠️ MCP 配置（⚠ 按文档 4 节 ⇒ **半个缺口**）

| # | 检查 | 结果 |
|---|---|---|
| **1** | MCP 是否已存在 | ⭐ **已存在 `panda-trade`**（⚠ 故**不新建重复条目**）✓ |
| **2** | URL 是否一致 | ⭐ **`https://www.pandaaiquant.com/openapi/v1/mcp`** ⇒ ⭐ **与文档逐字一致** ⇒ ⛔ **无需改写** ✓ |
| **3** | 健康检查 | ⛔ **`Dynamic Client Registration rejected (HTTP 404)`** |
| **4** | 我另做的探测 | ⭐ **`GET …/openapi/v1/mcp` ⇒ `401 {"code":-32001,"message":"未授权，请先完成 OAuth 授权"}`** ⇒ ⭐ **端点【活着】** ✓ |
| **5** | OAuth 发现文档 | ⛔ `/.well-known/oauth-authorization-server` ⇒ **404**<br>⛔ `/.well-known/oauth-protected-resource` ⇒ **404** |
| **6** | `claude mcp login panda-trade` | ⛔ **`stdin isn't a terminal, so authentication can't be completed here`** |
⇒ ⭐⭐ **即：MCP 端点正常，⛔ 但 OAuth【动态客户端注册】失败（404）** ✓

### ⚠️ 所以 MCP 的确切状态（⚠ 照实）
⭐ **配置项已存在且 URL 正确** ⇒ ⛔ **但无法完成 OAuth** ⇒
| 卡点 | 归属 |
|---|---|
| ⛔ **OAuth 发现端点 404**（⚠ 标准两处都 404）| ⚠ **平台侧** |
| ⚠ **本 shell 非交互终端** ⇒ 无法粘贴 redirect URL | ⚠ **本地环境** |
⇒ ⭐ **需要你在【交互式终端】里跑**：`claude mcp login panda-trade --no-browser`（⚠ 然后浏览器登录/授权）✓

## 五、⭐⭐⭐ OAuth 授权（⚠ 按文档 5 节 ⇒ **已完成，无需重做**）

⭐ `panda whoami` ⇒ ⭐ **已授权**（⚠ 故**不执行** `panda login`，⛔ 不打扰你）✓

## 六、⭐⭐⭐⭐ 只读验证四连（⚠ 按文档 6 节）

| 命令 | ⭐ 结果 |
|---|---|
| `panda whoami --json` | ⭐ `accountId=**3394**` · `contestId=**futures_cup_2026**` · `scope=**futures:read futures:trade**` ✓ |
| `panda doctor --json` | ⭐ **`allOk: true`** · 本地凭证 ✓ · **交易通道 ✓「账户 3394，可用 4993433.01」** · **交易授权 ✓「生效中，至 2036-09-16」** |
| `panda agent describe --json` | ⭐ `version=1.1.7` · `skillVersion=0.6.7` · `minimumCliVersion=0.1.9` ⇒ ⭐ **能力规范可读取** ✓ |
| `panda skill status --client claude --global --json` | ⭐ `installedVersion=0.6.7` · `requiredVersion=0.6.7` · `specVersion=1.1.7` · **`upToDate:true`** ✓ |
| ⭐ `panda mandate show --json` | ⭐ `active=true` · `mode=automatic` · **`direction=both`** · **`symbols=[]`（=全部合约）** · `frozen=false` · `expiresAt=2036-09-16` · `usedOrdersToday=25` ✓ |

### ⭐ `meta.update`（⚠ 文档要求每轮检查）
⭐ **`available=false`** ⇒ ⭐ **无新版本**（⚠ CLI `0.1.23` = latest · skill `0.6.7` = latest）⇒ ⛔ **无需更新** ✓

## 七、⭐⭐ 最终报告（⚠ 按文档要求格式）

```
PandaAI CLI 已安装完成。
- CLI：已安装并通过版本检查（0.1.23 = npm latest，≥ 最低 0.1.9）
- Python SDK：未安装（按文档要求）
- 交易 skill：已安装（C:/Users/<USER>\.claude\skills\panda-trading\SKILL.md，0.6.7 = 要求版本）
- MCP：⚠ 配置项【已存在且 URL 正确】，⛔ 但 OAuth 无法完成
       （平台侧 OAuth 发现端点 404 → 动态客户端注册被拒；且本 shell 非交互终端）
- OAuth：已完成（CLI 侧）
- 交易授权：OAuth 后服务端自动启用，全部合约（symbols=[]）、双向交易（direction=both）
- 只读自检：账户/持仓/挂单可读（doctor allOk=true，交易通道「账户 3394，可用 4993433.01」）
```
⛔ **本次未执行任何真实下单/清仓/移仓** ✓（⚠ 符合文档安全边界第 1 条）

## 八、⭐⭐⭐ 一个**必须指出的文档与实测不一致**（⚠ 照实报告）

⭐ `SKILL.md` 里写：`panda order --symbol rb2610 --direction buy --offset open --price 3320 --volume 2 --yes --json`
⛔ **但实测 `panda order --help` 的 `--direction` 取值是 `<buy|sell>`，且【没有 `--json`】** ⇒
⭐⭐ **文档示例的 `--direction buy` 是对的，而 `--json` 在 `order` 上是【不存在的参数】** ✓
⚠ **我 39 轮前就已发现并修过这个**（⚠ 当时我的下单闸自己加了 `--json` ⇒ 被自己的参数闸抓住）✓
⇒ ⭐ **即：文档示例里的 `--json` 需去掉**（⚠ 建议向平台反馈）✓
⚠️ **另**：⭐ **《PandaAI 因子大赛》与《期货仿真交易大赛》是【两个不同赛事】**（⚠ 网页文案里混着因子大赛的颁奖宣传）⇒ ⭐ **本任务只针对【期货仿真交易大赛】** ✓

## 九、⭐ 你需要做的（⚠ 只有一件）

> ⛔ **在【交互式终端】里执行**（⚠ 我这边是非交互 shell，无法完成）：
> ```
> claude mcp login panda-trade --no-browser
> ```
> ⇒ ⭐ **然后浏览器里完成登录 / MFA / 授权同意** ✓
> ⚠️ **若它仍报 OAuth 注册 404** ⇒ ⭐ **那是平台侧未发布标准 OAuth 发现文档**（⚠ 我已实测两处均为 404）⇒ ⚠️ **需向平台反馈** ✓
>
> ⭐ **而 CLI 侧的授权【已经全部就绪】** ⇒ ⭐ **交易本身不依赖 MCP** ⇒ ⚠️ **所以这是"锦上添花"而非阻塞** ✓
