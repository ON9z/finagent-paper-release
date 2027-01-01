> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# 清理记录（2026-10-08 17:3x）

> ⚠ 触发者 = 我留下的侦察残留（⚠ 不该留着）

| # | 项 | 处置 |
|---|---|---|
| **1** | ⛔ mock-panda（⚠ 侦察用 mock OAuth）| ⭐ **已从 user 作用域移除** |
| **2** | ⛔ 本地监听 8877（mock 服务器）| ⭐ **已关** |
| **3** | ⛔ 本地监听 8897/8898（OAuth 代理）| ⭐ **已关**（⚠ 已证明 token 请求走真域名 ⇒ 它拦不到）|
| **4** | ⭐ panda-trade（MCP 配置项）| ⭐ **保留** —— user 作用域 · URL 逐字正确 · client_id 已注册 ⇒ ⭐ **平台修好发现路径后可直接用** |
| **5** | ⭐ 脚本 oauth_probe.py · oauth_mock.py · oauth_proxy.py · oauth_autoproxy.py · panda_mcp_login_fix.py | ⭐ **保留**（⚠ 只读工具 · ⛔ 不自动运行 · ⚠ 需要时可复用）|

## ⭐ 为什么保留这些脚本
⭐ **MCP 的失败原因是【客户端丢路径前缀】**（⚠ 已用 Claude Code 日志确证）⇒
⚠ **若平台在根路径加一行 302 别名，问题立刻消失** ⇒ ⭐ **这些脚本就成了无用的历史** ✓
⚠ **而若将来需要在本地做 OAuth 中继，它们可复用** ✓
