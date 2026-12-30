# DeepSeek Search / Fetch 接口面（实测订正）— 2026-11-05 13:3x

> 本文修正我 13:1x 写下的一条**错误结论**。全部内容有探针，
> 客户端落在 `logs/tmp/_mc4/_ds_web_20261105.py`（可复跑）。
> ⛔ 未读 `DEEPSEEK_API_KEY` 的值；全程只打 `key_len = 35`。

---

## §0 一句话

**平台【有】Search 和 Fetch 接口**，路径是 `/v1/tools/search` 与 `/v1/tools/fetch`。
我此前探了 `/v1/search`、`/v1/fetch` 四个 404，就写下「平台不提供，Fetch 我自己建」——
**那句是错的**，⛔ 不许留档。

---

## §1 ⚠ 我是怎么错的（准则 19 的又一面）

我探的路径：

| 我探的 | 结果 |
|---|---|
| `GET  /v1/models` | 200 |
| `POST /v1/search` | **404** |
| `POST /search` | **404** |
| `POST /v1/fetch` | **404** |
| `POST /v1/web_search` | **404** |
| `POST /v1/chat/completions` `tools:[{"type":"web_search"}]` | **422** `unknown variant web_search, expected function` |
| `POST /anthropic/v1/messages` `tools:[{"type":"web_fetch_20250910"}]` | **422**（枚举只列 `web_search_20250305` / `web_search_20260209`） |

⇒ 我把「**这四个 URL 不存在**」读成了「**这个平台没有这个能力**」。

⚠ 而真路径只差一段：`/v1/**tools/**search`。我**从没探过带 `/tools/` 的路径**。

⭐ **判据（写下来备查）**：
> 下「平台没有 X」之前，必须去读**它自己声明的**接口清单（官方文档 / `/openapi.json` / 文档站）。
> ⛔ 「我猜的路径返回 404」只证明**我猜错了**，⛔ 不证明**它没有**。

这条与 `work-style-declared-defect-from-a-grep-window` 同族：
一个**窗口**（我探过的那几个 URL）的空结果，被我读成了**全集**的空结果。

⚠ 同一轮里我还犯过两次同型错误（`FINDING-GOLD-CARDINALITY-CENSUS-20261105.md §1`）——
**这一轮已经是第三次**「把采样当普查」。

---

## §2 正确的接口面（官方文档 + 当场探针双证）

文档：`https://api-docs.deepseek.com/zh-cn/guides/search/`（抓取实测 200，58,240 B）
标题：**网页搜索与抓取 | DeepSeek API Docs**

### 2.1 Search

```
POST https://api.deepseek.com/v1/tools/search
{"query": "...", "count": 10, "ori_question": "...", "localization": "...", "need_content": false}
```

| 字段 | 类型 | 必填 | 默认 | 说明 |
|---|---|---|---|---|
| `query` | string | 是 | — | 1–128 Unicode 字符，不能全空白；支持下方搜索语法 |
| `count` | int | 否 | 10 | 1–50 |
| `ori_question` | string | 否 | — | 触发搜索的原始问题，帮助理解意图 |
| `localization` | string | 否 | `""` | 用于优先返回本地化结果的 IP |
| `need_content` | bool | 否 | **false** | ⚠ false 时 `content` **恒为空串** |

响应：`{"results": [{title, site_name, site_icon, authority, rerank_score, date, url, summary, snippet, content}]}`

搜索语法（原样传给搜索服务）：
`site:` · `-site:` · `-词` · `-"短语"` · `"精确短语"` · `lang:zh,en` · `after:2025[-01-01]`

### 2.2 Fetch

```
POST https://api.deepseek.com/v1/tools/fetch
{"url": "https://..."}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `url` | string | 是 | 长度 ≤ 8192，必须含 host 的 HTTP/HTTPS，⛔ 不能带用户名/密码 |

响应：`{"title": "...", "content": "# ... Markdown 正文"}`

### 2.3 计费与限速（⚠ 这两条决定了怎么用它）

| | 计费 | QPS（账号级） |
|---|---|---|
| Search | **5 元 / 1000 次成功请求** | **100** |
| Fetch | **5 元 / 1000 次成功请求** | **25**（另按目标域名限速） |

- **按请求次数计费，⛔ 不按 token、⛔ 不按结果条数** ⇒ `count` 调大不加钱。
- **只有成功才计费**：Search 要 `results` 非空、Fetch 要抓到正文。
- 失败 / 无结果 / 超时 **不计费**。
- ⚠ Fetch 的 QPS 25 远低于 Search 100 ⇒ **批量抓页要排队**，别并发打。

### 2.4 错误码语义（⚠ 404 有两层意思）

| 码 | 含义 |
|---|---|
| 400 | 请求头/体不合法、字段值无效 |
| 401 | Key 缺失或无效 |
| 402 | 余额不足 |
| 403 | **Fetch 被安全策略拒绝** |
| **404** | **Fetch 没拿到可用正文** —— URL 不可用 / 站点策略拦 / 目标站报错 / 内容类型不支持 / **页面没有可提取的 Markdown 正文** |
| 408 / 413 | 读超时 / 请求体过大 |
| 429 | 超 QPS |
| 500 / 504 | 服务端错 / 下游超时 |

⭐ ⇒ **Fetch 的 404 ⛔ 不等于「页面不存在」**。它把五种情况压进同一个码里。
⇒ 引用时必须写「Fetch 返回 404（语义 = 未取到可提取正文）」，⛔ 不许写成「该页不存在」。

---

## §3 与我已建的 `ask()` 是什么关系（两条通路，⛔ 别混）

| | 原生 `POST /v1/tools/search` | server-side `web_search` 工具（`/anthropic/v1/messages`） |
|---|---|---|
| 形状 | 一条 query 进 → 结构化结果出 | 模型自己**改写查询、多轮检索、再写答案** |
| 可复现 | ✅ 同 query 同参数 | ⚠ 模型会改写，查询不固定 |
| 适合 | **取证**（要 citation、要逐条 URL） | **综合答复**（要一段成文） |

⚠ 实测 `ask()` 一次会改写并跑 **6–8 次查询**、拿回 **40–50 条结果**
（`usage.server_tool_use.web_search_requests = 8`）——
⇒ **按次计费**，一次 `ask()` 在服务端侧就是 8 次计费请求。⛔ 别在循环里无脑调。

---

## §4 已用它做成的第一件事：9 个 arXiv 号独立核验

⛔ 模型给的编号只是**候选**。核验走**原生 Fetch** 抓 `arxiv.org/abs/<id>`，
断言「**页上印的 arXiv 号 == 我查的那个号**」（⚠ 只核「这个号存在」不够 —— 见 §5）。

| arXiv | 页上编号 | 提交日 | 标题（页上原文） | 作者（前 4） |
|---|---|---|---|---|
| `2201.11903` | 2201.11903 ✅ | 2022/01/28 | Chain-of-Thought Prompting Elicits Reasoning in Large Language Models | Wei, Wang, Schuurmans, Bosma |
| `2212.08410` | 2212.08410 ✅ | 2022/12/16 | Teaching Small Language Models to Reason | Magister, Mallinson, Adamek, Malmi |
| `2212.10001` | 2212.10001 ✅ | 2022/12/20 | **Towards Understanding Chain-of-Thought Prompting: An Empirical Study of What Matters** | **Wang, Boshi**; Min, Deng, Shen |
| `2305.02301` | 2305.02301 ✅ | 2023/05/03 | Distilling Step-by-Step! … | Hsieh, Li, Yeh, Nakhost |
| `2305.20050` | 2305.20050 ✅ | 2023/05/31 | Let's Verify Step by Step | Lightman, Kosaraju, Burda, Edwards |
| `2211.14275` | 2211.14275 ✅ | 2022/11/25 | Solving math word problems with process- and outcome-based feedback | Uesato + 8 |
| `2406.14511` | 2406.14511 ✅ | 2024/06/20 | Investigating Mysteries of CoT-Augmented Distillation | Wadhwa, Amir, Wallace |
| `2607.22629` | 2607.22629 ✅ | 2026/06/18 | Masked **Self**-Distillation: Internalizing the Chain-of-Thought … | Kalwar, Palod, Pavuluri, Kambhampati |
| `2502.12143` | 2502.12143 ✅ | 2025/02/17 | Small Models Struggle to Learn from Strong Reasoners | Li, Yue, Xu, Jiang |
| `2502.18001` | 2502.18001 ✅ | 2025/02/25 | Unveiling the Key Factors for Distilling Chain-of-Thought Reasoning | Chen, Sun, Guo, Zhang |

**10 / 10 核对通过**（`logs/tmp/_mc4/_arxiv_verify_20261105.json`）。

---

## §5 ⚠ 核验抓到的**两处模型转述错误**（⭐ 这就是为什么不能直接引用）

| 模型说的 | 页上实际 | 性质 |
|---|---|---|
| `2212.10001` = Ho 等《Large Language Models Are Reasoning Teachers》 | **Wang, Boshi《Towards Understanding CoT Prompting》** | **张冠李戴**（编号真、内容错） |
| `2607.22629` = "Masked **Distillation**" | "Masked **Self**-Distillation" | 漏词 |

⇒ ⭐ **「编号存在」与「编号指的是那篇」是两个断言**。
只核前者会得到一个**看起来很干净**的假结论。
⇒ 本仓已在 `work-style-citation-check-has-three-axes` 记过同族教训；本件补上**第四轴**：
**编号 → 页面的映射**也要核。

---

## §6 ⛔ 本件不做的

- ⛔ 不把「平台有接口」写成「文献已查全」。接口可用 ≠ 覆盖充分。
- ⛔ 不用 server-side `ask()` 的任何结论进文档 —— 只许用**原生 Search + Fetch 能逐条复现**的。
- ⛔ 不改任何生产代码（`src/agent/llm_client.py` 未动）。
- ⛔ 不把本节写进任何自动守卫。

---

## §7 复跑

```
# 1) 接口面
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ds_web_20261105.py search "query" 5
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ds_web_20261105.py fetch  https://arxiv.org/abs/2211.14275

# 2) arXiv 核验（默认 5 个，也可传任意号）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ds_web_20261105.py verify

# 3) 服务端综合检索（⚠ 一次 = 6~8 次计费请求）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_ds_web_20261105.py ask "问题"
```

⚠ `logs/tmp/_mc4/_ds_search_20261105.py` 仍在，但它只走 `/chat/completions`（无检索），
**保留作凭据查找的公共件**（`find_env()` 被本件复用）。
