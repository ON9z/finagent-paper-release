# 外部顾问答复 · domain=research · provider=deepseek · model=deepseek-v4-flash · 2026-10-13

> ⚠ 触发：外部顾问咨询（五步流程第 4 步）。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> # 咨询：外部顾问的「非 API key」接入通路（设计选择）
> 
> ## 背景（我的外部咨询机制）
> 我（一个自动化 agent）有一个「外部顾问」步骤：按议题**域**选顾问——
> - 交易实战 → **Qwen**
> - 金融专业分析/投研 → **DeepSeek**
> - 估值建模/财务分析/金融长文本/深度研报 → **Kimi**
> - 金融垂直增强(拉数据) → 妙想 MCP（已可用）
> 
> ## 实测到的问题（都已亲自跑过，非转述）
> 1. `.env` 里 **有** `DEEPSEEK_API_KEY`(35字符) 和 `QWEN_API_KEY`(**22字符**)，**没有** Kimi/Moonshot key。
> 2. 用 `QWEN_API_KEY` 打阿里 DashScope 兼容端点 —— **HTTP 401 Unauthorized**；换成国际端点 `dashscope-intl.aliyuncs.com` **也 401** ⇒ 判定是 **key 本身的问题**（不是端点、不是模型名）。
> 3. `DEEPSEEK_API_KEY` 实测可用（调用成功）。
> 4. 抓 `https://chat.qwen.ai/` —— 返回的是「**当前系统不支持 / 请下载 App**」的拦截页，**不是**聊天界面 ⇒ 网页端是 JS + 登录门禁的 SPA，纯 HTTP 抓不到可用的输入框。
> 5. 本机环境：Windows 11 + **RTX 4060 Laptop 8GB 显存**；**未安装** ollama / llama.cpp / vllm / LM Studio；HF 本地缓存只有 `Qwen2.5-3B-Instruct`。
> 6. 已挂载的 MCP 服务器：wigolo(网页)、mx-ds-mcp(东方财富妙想，**零 .env key 即可用**)、panda-trade、agentmemory。**没有** Qwen/Kimi 的 MCP。
> 
> ## 我的问题
> 在**不使用「有效的付费/自建 API key」**作为前提的情况下（例如：懒得申请、或额度受限、或想避开 key 管理），我要把 **Qwen（交易域）** 与 **Kimi（估值/长文本域）** 当作**稳定的顾问**用起来，现实可选的通路到底有哪些？
> 
> 请具体回答：
> 1. 逐条列出真实可行的「非 key」通路（例如：本地开源权重、网页 UI 自动化、免费额度/试用、开源代理层、HF Space/Inference、某些 MCP 服务器、OAuth 型接入 ……），**每条给出：可行性 + 代价 + 稳定性 + 有没有踩 ToS/风控的坑**。
> 2. **哪一条最稳、最省事**？给出你的排序与理由。
> 3. **有没有我上面没想到的低成本通路**？（尤其：Qwen 是否有对个人开发者长期免费的额度？Kimi 有没有免费的公开接入？有没有能「零 key」把某家模型当顾问调用的现成 MCP？）
> 4. 退一步：如果最终只有「本地开源模型」和「网页自动化」两条路，对**交易实战(Qwen)** 和 **估值/长文本(Kimi)** 这两个域，你分别建议哪条？为什么？
> 5. 给一段**可执行**的最小建议（我该先做什么）。
> 
> ## 约束
> - 我**不能**在命令行/日志里打印任何凭据值。
> - 我不做违反服务条款的事；风控/封号风险要如实说。
> - 本机显存只有 8GB，请按这个上限给本地方案。

---

## 顾问答复

先校准概念：**严格合法、稳定、长期、零 key 地调用原厂 Qwen/Kimi 托管模型，基本不存在。**  
Qwen/Kimi 的网页免费是给人用的；API 免费额度通常仍是 key。真正能走的只有：官方免费 key/试用、第三方免费模型聚合、本地开源替代、网页/客户端自动化（灰/违规风险）、公开逆向代理（强烈不建议）。

---

## 1. 真实可行通路逐条评估

| 通路 | 可行性 | 代价 | 稳定性 | ToS/风控坑 |
|---|---|---|---|---|
| **官方免费额度/试用**：Qwen Model Studio/DashScope、Kimi/Moonshot、OpenRouter/SiliconFlow/HF/GitHub Models/Groq | 高，但需有效免费 key/token | 注册、实名/手机、限额、限流 | 中-高 | 合规；免费层常有限流，部分会拿数据训练，看条款 |
| **本地开源 Qwen**：Qwen2.5/3 7B-8B Q4，Ollama/llama.cpp | 高 | 安装、下载 4-6GB、电费、8GB 显存 | 高 | 合规，无风控，隐私最好 |
| **本地长文本替代**：Qwen2.5-7B-1M / GLM-4-9B-1M + RAG | 中 | 量化、上下文受限、慢 | 中-高 | 合规；但 8GB 跑不出 Kimi 级长文本 |
| **网页 UI 自动化**：Qwen Chat、Kimi 网页/客户端 | 中-低 | Playwright/Selenium、登录态、维护 DOM、验证码 | 低 | 很可能违反 ToS/反自动化；封号风险高 |
| **浏览器 MCP**：Playwright MCP + 已登录 Chrome profile | 中-低 | 配置复杂、session 维护 | 低 | 同上；不要打印 cookie/session |
| **公共 HF Space / Gradio API** | 中-低 | 排队、限流、模型不一定原版 | 低 | 看 Space 条款；prompt 可能被记录 |
| **第三方免费聚合**：OpenRouter、SiliconFlow、HF Inference、Groq、GitHub Models、Cloudflare Workers AI | 高，但需 key | 注册 key、限额、模型变动 | 中 | 合规；免费层限流/数据政策需读 |
| **开源代理层**：one-api、LiteLLM | 高 | 仍需上游 key，只简化管理 | 中 | 合规；多账号绕过会违规 |
| **公开逆向 API / gpt4free 类** | 低 | 安全风险、随时失效 | 极低 | 多数违反 ToS，可能泄露 prompt/凭据；不推荐 |
| **OAuth 型接入** | 对 Qwen/Kimi 基本没有官方 OAuth API | - | - | - |
| **MCP 服务器** | 社区 Qwen/Kimi MCP 多为 API wrapper，仍需 key；可自建 Ollama MCP；浏览器 MCP 可网页自动化但灰 | 中 | 中/低 | 看实现；官方零 key MCP 基本没有 |

补充：你的 `QWEN_API_KEY` 只有 22 字符，**不像 DashScope/Model Studio 的 `sk-...` 格式**。DashScope key 通常更长，且中国站/国际站 key 与端点要匹配。所以 401 大概率是 key 来源/类型不对，不是模型名问题。

---

## 2. 最稳、最省事排序

如果“免费 key”算可接受，排序是：

1. **官方免费额度/第三方免费聚合**  
   - Qwen：Model Studio/DashScope 新用户免费额度，或 OpenRouter/SiliconFlow 免费 Qwen。  
   - Kimi：Moonshot 试用额度，或 OpenRouter 上若当天有 `moonshotai/kimi-k2:free` 之类免费端点。  
   原因：合规、稳定、接入成本最低，代码几乎不用改。

2. **本地 Qwen + 现有 DeepSeek 兜底 Kimi 域**  
   你已有可用 DeepSeek key。Kimi 域不一定要 Kimi，DeepSeek 已能覆盖大量投研/长文本/估值分析。配合 Python 算 DCF，实际效果可能比折腾 Kimi 更好。

3. **本地 RAG + Qwen/GLM 长上下文模型**  
   适合长财报、研报。8GB 别硬塞整篇 100k 文本，切块检索后喂模型。

4. **人工低频使用 Kimi 网页**  
   人工复制粘贴，不自动化，风险低但费事。

5. **网页自动化 Kimi**  
   只在极度需要 Kimi 原模型、且你接受封号风险时考虑。不建议作为 agent 主通路。

6. **公开逆向代理**  
   不要用。

如果严格拒绝任何 key，排序变为：**本地 Qwen > 本地 RAG/长文本替代 > 人工网页 Kimi > 放弃 Kimi 原模型**。

---

## 3. 你可能没想到的低成本通路

- **Qwen 长期免费？**  
  Qwen Chat 网页免费，但不是 API。Model Studio/DashScope 通常有**新用户免费额度**，不是长期无限。OpenRouter/SiliconFlow 常有免费小 Qwen，但限流且会变。真正长期免费的是**本地开源 Qwen 权重**。

- **Kimi 免费公开接入？**  
  Kimi 网页/App 对人免费；API 一般试用/付费。Kimi K2 类开放权重即使有，8GB 也跑不动，只能走云端免费端点。若 OpenRouter/SiliconFlow/HF 当天有免费 Kimi 端点，可用，但仍需免费 key。

- **零 key MCP？**  
  没有官方零 key Qwen/Kimi MCP。`mx-ds-mcp` 是金融数据，不是 LLM。你可以自建一个 **Ollama MCP**，暴露本地 Qwen 为 MCP tool，这是零外部 key 且最稳的 MCP 方案。

- **长文本替代：Gemini 免费层**  
  Google AI Studio/Gemini API 有免费层，长上下文，官方，需 key。它可部分替代 Kimi 的长文本能力。

- **免费聚合**  
  OpenRouter、SiliconFlow、HF Inference、Groq、GitHub Models、Cloudflare Workers AI 都有免费层，适合找 Qwen/其他替代模型。Kimi 不一定常驻，需当天查模型列表。

---

## 4. 只剩“本地开源”和“网页自动化”时，怎么选？

**交易实战 Qwen：选本地 Qwen。**  
理由：交易域需要低延迟、反复调用、可能含持仓/策略敏感信息。8GB 可跑 Qwen2.5-7B/8B Q4，接 `panda-trade`/`mx-ds-mcp` 做数据增强足够。网页自动化 Qwen 风控高、延迟高、封号会断供。

**估值/长文本 Kimi：严格合规选本地 RAG + 长上下文小模型；若必须 Kimi 原模型，只能人工/低频网页，不建议自动化。**  
理由：8GB 本地跑不出 Kimi 级长文本。更现实的是：财报 PDF 切块 → embedding 检索 → 喂 Qwen2.5-7B/GLM-4-9B-1M。估值计算交给 Python/Excel，不交给 LLM。若你接受 ToS/封号风险，网页 Kimi 能力更接近，但只能人工监督、低频，不能当稳定 agent 通路。

---

## 5. 最小可执行建议

1. **先决定：是否接受免费 key。**  
   若接受：Qwen 去阿里云 Model Studio 重新申请对应区域的 key；Kimi 去 Moonshot 或 OpenRouter 找免费 Kimi 端点。  
   若不接受：走本地。

2. **Qwen 本地兜底，最稳最省事：**
```powershell
winget install Ollama.Ollama
ollama pull qwen2.5:7b
ollama run qwen2.5:7b
```
本地 OpenAI 兼容端点：`http://localhost:11434/v1`，key 可填 `ollama`。然后写一个简单 MCP wrapper，暴露 `ask_qwen_local`。

3. **Kimi 域先用你已有的 DeepSeek 兜底。**  
   DeepSeek 已可用，先让它覆盖估值/长文本/投研。估值计算用 Python，不要全靠 LLM。

4. **长文本做 RAG，不要硬塞。**  
   用 `bge-small-zh` 之类做 embedding，检索 top-k 段落，再喂本地 Qwen 或 DeepSeek。

5. **凭据安全：**
   - 不要 `cat .env`、`echo $env:KEY`、`set`、`env`。
   - 只检查长度：
```powershell
$k=$env:QWEN_API_KEY
if($k){ "Qwen key set, length=$($k.Length)" } else { "Qwen key missing" }
```
   - 所有调用只从环境变量读 key，不打印 key。

**最终一句话：**  
如果目标是稳定解决问题，别死磕“零 key 原厂 Qwen/Kimi”。最省事是：Qwen 用官方免费 key 或本地 Qwen，Kimi 域先用现有 DeepSeek + RAG 兜底；网页自动化只适合人工低频，不适合作为 agent 主通路。
