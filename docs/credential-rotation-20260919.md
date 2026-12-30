# 凭证重置指引（2026-09-19 · 对应 D0 / D13）

> **背景**：本会话发生**两次**凭证进入对话记录的事故（见下）。重置**必须你在控制台做** ——
> 本文件只查清**重置后要改哪些引用点**，以及**怎么验**。
> ⚠ **本文件不写任何密钥值**（只写位置与长度）。

---

## 事故复述（两次，都是「agent 把值打进了记录」）

| # | 谁 | 怎么泄的 | 泄了什么 |
|---|---|---|---|
| ① | `futures-cup-prep` | 取证时执行了 `cat ~/.pandaai/config.yaml` | **PandaAI JWT + uid** |
| ② | OSS 扫描 agent | 报告里直接印了 `./.env:8` 的值 | **DeepSeek API key 明文** |

**根因是 briefing，不是 agent**：我写「找凭证」任务时**没有前瞻性地禁止打印值**。
第一次事故后才补的规矩，**写不进已在跑的 brief**。⇒ 已入记忆 `work-style-secret-scan-brief`。

---

## ① D13 · DeepSeek key —— **要改 2 处**

| 顺序 | 位置 | 键名 | 现值长度 |
|---|---|---|---|
| 1 | **DeepSeek 开放平台**（platform.deepseek.com）→ API Keys → **新建 + 删除旧的** | — | — |
| 2 | `C:/Users/<USER>\finagent\.env` | `DEEPSEEK_API_KEY` | **35** |
| 3 | `C:/Users/<USER>\.claude\settings.json` | `ANTHROPIC_AUTH_TOKEN` | （仓库外，**别漏**）|

**⚠ 第 3 处最容易漏** —— 它在**仓库外**，不在任何 `git ls-files` 里，
所以「仓库干净」的扫描结论**不会**覆盖它。**它进了会话记录**（②那次），所以要一起换。

**验证**：
```bash
# 新 key 生效（不打印值）
python -c "import os;from dotenv import load_dotenv;load_dotenv();print('present' if os.getenv('DEEPSEEK_API_KEY') else 'MISSING')"
# 或跑一次最小 LLM 调用
```

## ② D0 · PandaAI token —— **只改 1 处**

| 顺序 | 位置 | 说明 |
|---|---|---|
| 1 | **PandaAI 官网**（pandaaiquant.com）→ 账户/安全 → **重置 token** | — |
| 2 | `C:/Users/<USER>\.pandaai\config.yaml`（498 B） | 覆盖为新 token |

**✅ 好消息**：**finagent 仓库代码对 PandaAI 凭据零引用**（实测 `grep -rn "pandaai\|PANDA" src/` 命中的
全是**记忆链接**，不是凭据读取）⇒ **仓库侧无需改动**，改完本地文件即可。

**⚠ 但要知道**：`~/.pandaai/config.yaml` 与 `~/.claude/settings.json` 都在**仓库外** ——
**公开 dotfiles / 截图 / 备份**会直接泄漏。D18/D26 那条「开源前排除什么」要一并考虑这一层。

---

## ③ 本文件**没做**的两件事（须你在控制台）

1. **重置本身** —— 我没有任何控制台权限，也不该有。
2. **确认旧 key 已失效** —— 重置后建议用旧值打一个端点，确认返回 401。

---

## ④ 重置完成后请回我一句，我会

1. **验证新值已就位**（只报「present / 长度」，**不打印值**）
2. **扫一遍仓库确认没别处引用旧值**（`git grep` + 历史）
3. 把 `D0/D13` 在 `docs/decisions-pending-20260919.md` 里划掉
