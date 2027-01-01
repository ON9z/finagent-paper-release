> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ MCP OAuth 的【最终真因】= authorize 路径错了（2026-10-08 17:2x）

> ⚠ 触发者 = 你贴的授权 URL 报 **"页面不存在"**
> ⭐ **真因链已完整闭合** ⇒ ⭐ **只差一个路径前缀** ✓
> ⛔ **本报告不输出 token / 密码 / 验证码 / 凭证内容** ✓

## 一、⭐⭐⭐⭐⭐ 真因链（⚠ 三步，全部实测）

| # | 事实 | 证据 |
|---|---|---|
| **1** | ⛔ **根路径的 OAuth 元数据 404** | `/.well-known/oauth-authorization-server` · `/.well-known/oauth-protected-resource` · `/.well-known/openid-configuration` ⇒ **三个都 404** |
| **2** | ⭐ **元数据其实在带前缀处** | ⭐ `https://www.pandaaiquant.com/openapi/v1/.well-known/oauth-authorization-server` ⇒ **HTTP 200** ✓（⭐ 且里面写明 `authorization_endpoint` = `…/openapi/v1/oauth/authorize`）|
| **3** | ⛔ **客户端发现失败 ⇒ 只能【猜】路径** | ⛔ **它猜成了根路径 `https://www.pandaaiquant.com/authorize`** ⇒ ⛔ **404 页面不存在** |

## 二、⭐⭐⭐ 对照实验（⚠ 同一个查询串，只换路径）

| URL | 结果 |
|---|---|
| ⛔ `https://www.pandaaiquant.com/authorize?<你的全部参数>` | ⛔ **HTTP 404** |
| ⭐ **`https://www.pandaaiquant.com/openapi/v1/oauth/authorize?<你的全部参数>`** | ⭐⭐ **HTTP 200** · ⭐ **`<title>巅峰交易者 · 全国期货模拟赛 · PandaAI × 大盘手网</title>`** ⇒ ⭐ **正是大赛授权页** ✓ |

⭐ **另两个端点也已验证**：
| 端点 | 结果 |
|---|---|
| `…/openapi/v1/oauth/token` | ⭐ **HTTP 400**（⚠ 用无效 code ⇒ **端点存在且在校验**）✓ |
| `…/openapi/v1/oauth/register` | ⭐ **HTTP 201**（⚠ 已实测，我们的 client 就是这里注册的）✓ |
| `…/openapi/v1/mcp`（无 token）| ⭐ **HTTP 401 `未授权，请先完成 OAuth 授权`** ⇒ ⭐ **端点活着** ✓ |

## 三、⭐⭐⭐⭐ 所以修法（⚠ 两条，建议都做）

### ⭐ 修法 A（**你手动做 · 立刻可用 · 30 秒**）
> ⭐ **第 1 步**：在**交互式终端**里启动（⚠ 这会在 `localhost:8765` 起回调监听）：
> ```
> claude mcp login panda-trade
> ```
> ⭐ **第 2 步**：⚠ 它给的 URL 会是**根路径（错的）** ⇒ ⭐ **你把 `/authorize` 改成 `/openapi/v1/oauth/authorize`**，其余参数（`client_id` / `code_challenge` / `state` / `redirect_uri` / `scope` / `resource`）**原样保留** ⇒ ⭐ **粘进浏览器** ✓
> ⭐ **第 3 步**：⭐ **登录 / MFA / 点授权同意** ⇒ ⭐ **回调回到本地 ⇒ 命令自己完成** ✓
>
> ⚠️ **注意**：⭐ **必须用命令【当次】给出的 `code_challenge` 和 `state`**（⚠ PKCE 校验器在命令进程里）⇒ ⛔ **不能直接复用你刚才贴给我的那条 URL**（⚠ 那个进程已经结束了）✓

### ⭐ 修法 B（**平台侧修 · 一劳永逸**）
> ⛔ **根因是发现路径不符 OAuth 标准** ⇒ ⭐ **平台二选一**：
> 1. ⭐ **在根路径也发布元数据**：`https://www.pandaaiquant.com/.well-known/oauth-authorization-server`（⚠ 内容与带前缀那份一致，`issuer` 仍为 `…/openapi/v1`）✓
> 2. ⭐ **或在 401 响应里带 `WWW-Authenticate: Bearer resource_metadata="https://www.pandaaiquant.com/openapi/v1/.well-known/oauth-authorization-server"`**（⚠ RFC 9728 的做法）⇒ ⭐ **客户端就能自动找到** ✓
>
> ⚠️ **顺便的建议**：⭐ **文档示例里的 `panda order … --json` 应删掉**（⚠ 实测 `panda order` 无此参数）✓

## 四、⭐⭐ CLI 侧状态（⚠ 不受影响 · 全部就绪）

| 项 | 值 |
|---|---|
| ⭐ CLI | ⭐ **`0.1.23`** = npm latest · ≥ 最低 `0.1.9` ✓ |
| ⭐ skill | ⭐ **`0.6.7` = 要求版本** ⇒ `upToDate: true` ✓ |
| ⭐ MCP 配置项 | ⭐ **`user` 作用域**（⚠ 从三个目录都可见）· URL 逐字正确 · **`Needs authentication`** |
| ⭐ `doctor` | ⭐ **`allOk: true`** · 交易通道 ✓ **账户 3394，可用 4,993,433.01** |
| ⭐ `mandate` | ⭐ `active` · `automatic` · **`direction=both`** · **`symbols=[]`（全部合约）** · 至 **2036-09-16** |
| ⭐ `meta.update` | ⭐ **`available=false`** ⇒ 无需更新 ✓ |
⇒ ⭐⭐ **即：⭐ 交易【不依赖 MCP】** ⇒ ⭐ **所以修法 A 不做也不影响交易** ✓

## 五、⭐ 一句话

> ⛔ **"页面不存在"不是我配错，也不是平台没实现 OAuth** ⇒
> ⭐ **是【元数据的标准发现路径 404】导致客户端把 `/authorize` 猜成了根路径** ✓
> ⭐ **正确路径是 `/openapi/v1/oauth/authorize`（我已实测它返回大赛授权页）** ✓
