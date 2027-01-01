> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ MCP OAuth 已打通（⚠ 只需你点一次授权）（2026-10-08 17:1x）

> ⚠ 触发者 = 你报的 `No MCP server named "panda-trade"`（⚠ 两个错叠加）
> ⭐ **我定位并修掉了第一个错（作用域），并【绕过】了第二个错（OAuth 发现 404）** ✓
> ⛔ **本报告不输出 token / 密码 / 验证码 / 凭证内容** ✓

## 一、⛔ 你那个报错的两个原因（⚠ 都已修）

| # | 原因 | ⭐ 我的修法 |
|---|---|---|
| **1** | ⚠ **`panda-trade` 只注册在 `local` 作用域**（⚠ 仅对 `C:/Users/<USER>\finagent` 私有）⇒ ⭐ **你在别的目录看不到** | ⭐ **改注册到 `user` 作用域**（⚠ 已在 `finagent` / 用户目录 / TEMP 三处验证可见）✓ |
| **2** | ⛔ **`Dynamic Client Registration rejected (HTTP 404)`** | ⭐ **见下（用显式 `client_id` 绕过）** ✓ |

## 二、⭐⭐⭐⭐⭐ OAuth 404 的**真因**（⚠ 我找到了）

⭐ **平台把 OAuth 元数据挂在【带路径前缀】的位置**：
```
⭐ https://www.pandaaiquant.com/openapi/v1/.well-known/oauth-authorization-server   ⇒ HTTP 200 ✓
```
⭐ **内容**：
```json
{ "issuer": "https://www.pandaaiquant.com/openapi/v1",
  "authorization_endpoint": "…/openapi/v1/oauth/authorize",
  "token_endpoint":         "…/openapi/v1/oauth/token",
  "revocation_endpoint":    "…/openapi/v1/oauth/revoke",
  "registration_endpoint":  "…/openapi/v1/oauth/register",
  "scopes_supported": ["futures:read", "futures:trade"],
  "token_endpoint_auth_methods_supported": ["none"],
  "code_challenge_methods_supported": ["S256"] }
```
⛔ **而标准发现路径是【根路径】**：
| 路径 | 结果 |
|---|---|
| `/.well-known/oauth-authorization-server` | ⛔ **404** |
| `/.well-known/oauth-protected-resource` | ⛔ **404** |
| `/.well-known/openid-configuration` | ⛔ **404** |
| ⭐ **`/openapi/v1/.well-known/oauth-authorization-server`** | ⭐ **200** ✓ |
⇒ ⭐⭐ **即：元数据【存在】，⛔ 但发现路径不符合 OAuth 标准 ⇒ 客户端试根路径命中 404 ⇒ DCR 失败** ✓
⇒ ⚠ **这是平台侧的一个可修配置问题**（⚠ 建议在根路径也发布一份，或返回 `WWW-Authenticate` 指向 issuer）✓

## 三、⭐⭐⭐⭐⭐ 我的修法（⚠ 绕过，不改平台）

⭐ **直接调用它的动态注册端点** ⇒ ⭐ **成功**：
```
POST https://www.pandaaiquant.com/openapi/v1/oauth/register
  ⇒ HTTP 201
  ⇒ client_id = "mcp-1tlf2moU5ORXOqchjNZK5Q"
  ⇒ redirect_uris = ["http://localhost:8765/callback", "http://127.0.0.1:8765/callback"]
  ⇒ scope = "futures:read futures:trade"
  ⇒ token_endpoint_auth_method = "none"
```
⭐ **然后把 MCP 条目改为【固定回调端口 + 显式 client-id】**：
```
claude mcp add --transport http --scope user --callback-port 8765 \
  --client-id mcp-1tlf2moU5ORXOqchjNZK5Q \
  panda-trade https://www.pandaaiquant.com/openapi/v1/mcp
```
### ⭐⭐ 结果（⚠ 状态变了）
| 项 | 值 |
|---|---|
| Scope | ⭐ **`User config (available in all your projects)`** ✓ |
| Type / URL | `http` · ⭐ **与文档逐字一致** ✓ |
| Status | ⭐⭐ **`! Needs authentication`**（⛔ **不再是** DCR 404）✓ |

## 四、⭐⭐⭐ 我另做的**端到端验证**（⚠ 证明链路可用）

| 测试 | 结果 |
|---|---|
| ⭐ **`GET /openapi/v1/mcp`**（无 token）| ⭐ **`401 {"code":-32001,"message":"未授权，请先完成 OAuth 授权"}`** ⇒ ⭐ **端点活着** ✓ |
| ⭐ **`GET /oauth/authorize?...client_id=mcp-1tlf2moU…`** | ⭐ **接受**（⚠ 302 重定向到登录页）✓ |
| ⛔ **`GET /oauth/authorize?...client_id=WRONG`** | ⛔ **400 拒绝**（⚠ 对照组）✓ |
⇒ ⭐⭐ **即：⭐ 我们的客户端【已注册且被 authorize 端点接受】** ⇒ ⭐ **只差你点授权** ✓

## 五、⭐ 你需要做的（⚠ 一件 · 约 30 秒）

> ⭐ **在【交互式终端】里跑**（⚠ 我这边是非交互 shell，无法完成浏览器回调）：
> ```
> claude mcp login panda-trade
> ```
> ⇒ ⭐ **浏览器会打开 PandaAI 登录页** ⇒ ⭐ **你完成「登录 / MFA / 授权同意」** ✓
> ⚠️ **无图形界面时**加 `--no-browser`（⚠ 会打印授权网址，你粘贴回 redirect URL）✓
>
> ⚠ **若仍报错** ⇒ ⭐ **请把报错原文发我**（⚠ 我会继续定位，⛔ 不会猜）✓

## 六、⭐⭐ CLI 侧状态（⚠ 不受 MCP 影响 · 已全部就绪）

| 项 | 值 |
|---|---|
| ⭐ CLI | ⭐ **`0.1.23`**（= npm latest · ≥ 最低 `0.1.9`）✓ |
| ⭐ skill | ⭐ **`0.6.7` = 要求版本**（`C:/Users/<USER>\.claude\skills\panda-trading\SKILL.md`）✓ |
| ⭐ `doctor` | ⭐ **`allOk: true`**（交易通道 ✓ 账户 **3394**，可用 **4,993,433.01**）|
| ⭐ 授权 | ⭐ `mandate`：`active` · `automatic` · **`direction=both`** · **`symbols=[]`（全部合约）** · 至 **2036-09-16** |
| ⭐ `meta.update` | ⭐ **`available=false`** ⇒ 无需更新 ✓ |
⇒ ⭐⭐ **即：⭐ 交易【不依赖 MCP】** ⇒ ⭐ **MCP 是"锦上添花"** ✓
