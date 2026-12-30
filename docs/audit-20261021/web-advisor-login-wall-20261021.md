# qwen / kimi 网页版顾问：**登录墙**（2026-10-21 18:1x 实测）

> 用户逐字要求：「qwen和kimi顾问用网页版」。本节记录**这条路今天走不通**的证据，
> 以及**替代通路**是哪一个 —— ⛔ 目的是不让下一个人把 DeepSeek 的答复读成 Kimi/Qwen 的回答。

## 1. 结论（一句话）

**两个站今天都要登录才允许发消息，而登录需要用户本人**（扫码 / 手机验证码 / 密码）⇒
我**不能**代登（⛔ 不许把凭据过我的手），所以网页版顾问通路**当下不可用**。

## 2. 逐条实测

| # | 动作 | 平台 | 结果 |
|---|---|---|---|
| 1 | `aside repl` 探针 | — | `ASIDE_ABSENT`（本机 win32，无 Aside） |
| 2 | 走 `$B`（gstack 自带 headless） | — | `browse.exe` 在，daemon `healthy` |
| 3 | 打开 `https://www.kimi.com/` | kimi | 页面可读，但顶栏是「**登录**」，非账号态 |
| 4 | 把 2140 字符题面 `fill` 进 `div.chat-input-editor`（Lexical） | kimi | **成功**：`n=2139 · nl=57`（与源文件 58 行一致） |
| 5 | 按 Enter 提交 | kimi | ⛔ **弹出登录框**（微信扫码 / 手机号验证码），消息**没发出**（输入框仍 2139 字符） |
| 6 | 改用附件上传（`input[type=file]`，`$B upload`） | kimi | ⛔ 页面回「**上传失败**」，chip 显示文件名但状态红 |
| 7 | 打开 `https://chat.qwen.ai/` | qwen | 顶栏「登录 / 注册」 |
| 8 | `fill` 进 `textarea.message-input-textarea` | qwen | **成功**：`value.length = 2139` |
| 9 | `press Enter` | qwen | ⛔ 弹「欢迎使用Qwen · 登录解锁…」模态框，会话为空（body 63 字符） |
| 10 | 关模态框后改点 `.send-button` | qwen | ⛔ 同一模态框再弹，会话仍空 |
| 11 | `cookie-import-browser chrome` | — | ⛔ **Chrome 未安装**（无 cookie 库） |
| 12 | `cookie-import-browser edge --domain chat.qwen.ai` | — | ⛔ `Cookie database is locked (Edge may be running)` |

## 3. 我**没有**做的事（写下来，免得被当成「试过了」）

- ⛔ 没有输入任何密码 / 验证码 / 扫码 —— 准则与 `/browse` 规则 4 都禁止凭据过我的手。
- ⛔ 没有去解密 Edge 的加密 cookie 库（那等于绕过用户会话边界）。
- ⛔ 没有为了让它能发而关掉用户的 Edge。
- ⛔ 没有开 `$B handoff`（会在用户桌面弹一个可见窗口；用户不在时只是挂着）。

## 4. 解除方法（任何一条都只需用户动一次手）

1. **有 Edge 会话时**：先关掉 Edge（或整个退出），再跑
   `~/.claude/skills/gstack/browse/dist/browse.exe cookie-import-browser edge --domain chat.qwen.ai`
   （kimi 同理换域名）；然后我把 `logs/tmp/_mc4/_advisor_send_qwen_kimi_20261021.md` 原样发进去
   （⚠ 本仓**没有**现成的网页版发送脚本 —— 今天是一次性手搓的 `$B fill` + `$B press Enter`，
   命令逐条记在 §2 的 4–10 行）。
2. **没有 Edge 会话时**：`$B handoff "登录 qwen / kimi"` ⇒ 在弹出的可见窗口里**你自己**登录 ⇒
   `$B resume`。之后我把 `logs/tmp/_mc4/_advisor_send_qwen_kimi_20261021.md`（4647 B / 2140 字符）原样发进去。
3. 或者：直接告诉我「用 QWEN_API_KEY 走 API」（`.env` 里有该键名）—— ⚠ 但这与「网页版」**不是同一个东西**
   （网页版模型 ≠ API 模型），所以⛔ 我不会自己换。

## 5. 替代通路用了什么

`docs/audit-20261021/deepseek-q1q2-threshold-cluster-20261021.md` —— **DeepSeek API**，头上已逐字标明
「这是替代通路的答复，⛔ 不是 Kimi / Qwen 网页版的回答」。
⚠ 因此：**这两个问题目前只有 1 个顾问作答**，Kimi（估值建模·长文本）与 Qwen（交易实战）的独立视角**仍然缺**。
