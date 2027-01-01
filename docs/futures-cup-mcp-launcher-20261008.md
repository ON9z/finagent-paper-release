> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐ MCP 授权启动器（⚠ 一条命令，自动改路径 + 开浏览器）（2026-10-08 17:0x）

> ⚠ 触发者 = 你连续两次卡在 `Authentication timeout`
> ⭐ **我把"手速"这一步自动化了** ⇒ ⭐ 你只需跑一条命令 ✓
> ⛔ **本器不读取/不打印/不转发任何 token、授权码、密码** ✓

## 一、⛔ 为什么你会连续超时（⚠ 根因回顾）

```
⛔ claude mcp login 打印的 URL = https://www.pandaaiquant.com/authorize?…   ⇒ 404 页面不存在
⭐ 正确路径                    = https://www.pandaaiquant.com/openapi/v1/oauth/authorize?…  ⇒ 200 ✓
```
⚠ **而 `state` / `code_challenge` 每次运行都不同**（⚠ PKCE 校验器在命令进程里）⇒
⛔ **所以人工"抄参数 + 改路径"必然容易超时** ✓

## 二、⭐⭐⭐⭐ 我的解法：启动器脚本

⭐ **`scripts/panda_mcp_login_fix.py`** —— 它做三件事：
```
⭐ ① 启动 `claude mcp login panda-trade --no-browser`
⭐ ② 实时抓它的授权 URL ⇒ ⭐ **把 `/authorize?` 换成 `/openapi/v1/oauth/authorize?`**
⭐ ③ ⭐ **自动用默认浏览器打开改好的 URL** ⇒ 你把终端留给"粘授权码"
```

### ⭐⭐ 你要做的（⚠ 一条命令 · 约 1 分钟）
> ⭐ **在你自己的终端里跑**（⚠ 必须是交互式的，因为要粘授权码）：
> ```
> "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 C:/Users/<USER>\finagent\scripts\panda_mcp_login_fix.py
> ```
> ⇒ ⭐ **浏览器会自动弹出【正确的大赛授权页】**（⚠ 标题应为「巅峰交易者 · 全国期货模拟赛」）
> ⇒ ⭐ **登录 → MFA → 点授权同意**
> ⇒ ⚠️ 若浏览器报「**无法访问此网站**」= ⭐ **正常**（回调监听在命令进程里）
> ⭐ **把地址栏那条 URL（含 `code=`）复制，粘回终端** = 完成 ✓

## 三、⚠️ 我验证到哪一步了（⚠ 照实）

| 层 | 状态 |
|---|---|
| ⭐ **URL 改写逻辑** | ⭐ **✅ 单元验证通过**（⚠ 实测：改后含 `openapi/v1/oauth/authorize`，且 `code_challenge` / `state` 等**全部保留**）✓ |
| ⭐ **目标端点可达** | ⭐ **✅ 已实测**：`…/openapi/v1/oauth/authorize` ⇒ **HTTP 200**（⚠ 标题「巅峰交易者 · 全国期货模拟赛 · PandaAI × 大盘手网」）✓ |
| ⛔ **端到端授权** | ⛔ **未验证** —— ⚠ **我这边是【非交互 shell】** ⇒ ⛔ **做不了浏览器登录 + 粘授权码** ⇒ ⭐ **必须你来跑** ✓ |

## 四、⭐⭐ 一个"顺带"的重要发现（⚠ 与交易相关）

⭐ 本轮 `positions` 的 `meta.update` 里：⭐ **`cli.checkStatus = "failed"`**（⚠ 而 `latestVersion` 仍是 `0.1.23` ⇒ ⚠ **版本检查网络失败**）✓
⇒ ⭐ **按文档要求**：⭐ **检查失败时【不能声称已是最新版】** ⇒ ⚠️ **我照实报告：CLI 版本检查本轮失败** ✓
⭐ 而 `skill.checkStatus = "ok"` · `skill.currentVersion = 0.6.7` = `latestVersion` ⇒ ⭐ **skill 确认是最新** ✓

## 五、⭐⭐ 交易侧状态（⚠ 与 MCP 无关）

| 项 | 值 |
|---|---|
| ⭐ **探测** | ⭐ **`2026-10-08T17:01:14 verdict=up ok=5/5`**（⚠ 又一次全绿）|
| ⚠️ **持仓** | `BU2701.SHF` 多头 1 手 · 开仓 **4689** · 现价 **4725** · ⭐ **浮盈 +360** |
| ⛔ **`close-all`** | ⛔ **`交易会话或完整持仓尚未就绪`**（⚠ 非交易时段）|
| ⛔ **`settlements`** | ⛔ **`比赛排名服务暂时不可用：选手不存在`** ⇒ ⚠️ **平台"比赛注册"仍未完成** |
| ⭐ **账户** | `ready:true` · 可用 **4,993,433.01** · `mandate` 有效至 2036-09-16 |
⇒ ⭐ **即：夜盘 21:00 是下一个平仓/建仓窗口** ✓

## 六、⭐ 若你不想跑（⚠ 同样成立）

⛔ **MCP 不是交易的前置条件** ⇒ ⭐ **Ctrl+C 放下即可** ✓
| 能力 | 途径 |
|---|---|
| 下单 / 平仓 / 撤单 / 清仓 / 移仓 | ⭐ **CLI（已就绪）** |
| 行情 / 账户 / 持仓 / 委托 / 成交 / 排名 | ⭐ **CLI（已就绪）** |
| 交易规范（skill） | ⭐ **`0.6.7` 已装并 upToDate** |
⇒ ⭐ **MCP 只是把同样的能力接进 Claude Code 的对话里** ✓
