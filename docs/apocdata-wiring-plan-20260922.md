# 天启至数 ApocData 接线方案（2026-09-22 实测调研）

> 触发：`scripts/data_source_registry.py` 的 `tianqi_zhishu` 条目长期 `status="untested"`、
> `scripts=[]`（**未接线**），而用户 09-22 明示「**天启至数不要忘**」并给出文档地址。
> 本文是**实测调研**结论（不是读文档转述）。

---

## 一、⚠️ 先更正我自己的一个错判：**不需要凭据**

我先前报「接线卡在你手上（缺 key/端点）」——**错了**。

**实测**：`GET .../open/data/quote?symbol=000001&fields=symbol,name,close,pct_chg`
（**不带任何 Authorization 头**）⇒
```json
{"code":200,"success":true,"msg":"操作成功","data":{"symbol":"000001","name":"平安银行","close":11.7,"pct_chg":-0.2558}}
```
**OpenAPI 3.0.1 规格里 `securitySchemes` 为空、`security` 为 null** ⇒ **匿名可调。**
官方原文：「**免费体验额度，无需注册即可调用**；注册解锁更高额度」。

⚠ 文档示例里印了一个公开的 `tq_test_sk_free_*` 测试 key —— **那是它文档的示例、不是用户凭据**，
**不得写入任何文件/提交**（本文件也不记它的值）。

## 二、接入面（实测）

| 项 | 值 |
|---|---|
| **base URL** | `https://www.apocdata.com/api/blade-dataplatform/open/data` |
| **OpenAPI 3 规格** | 同路径 `/openapi.json`（52KB，**61 个端点**，「导入即用」） |
| 认证 | **匿名**（免费体验额度）；`Authorization: Bearer <key>` 为可选升级 |
| 只读性 | 官方：「**所有接口只读**」✔ |
| 安装包 | `github.com/ApocData/ApocData-skill`（`main` 分支，v2.0.5）含 `SKILL.md` / `install.ps1` |

## 三、⚠️ 三条会咬人的实测口径（比端点表更重要）

1. **`/quote` 与 `/quotes` 是「延迟 15min」** ⇒ **不能当实时行情**（交易路径不要用它）。
2. **`limit` 超限静默截断，不报错**（官方原文）⇒ **又一个「空满足」**：
   拿到的行数少于预期时**分不清「本来就没有」与「被截断了」**。
3. **传不存在的参数会被静默忽略**（实测：给 `/minute` 传 `start_date`/`trade_date`，
   两次都原样返回**今天**的数据，不报错）⇒ **参数错了不报错，只给错结果。**

## 四、分层（**决定能接什么**，官方原文）

### 四·一、免费档真实可访问性（**2026-09-22 逐个实测 61 个端点，不是读描述**）

⚠ **为什么不读描述**：我先按 openapi 的 `description` 关键词分类，把
`/announcement-tags` `/pledge` `/factor-values` 归进了「免费」—— **实测它们全部返回 403**。
**⇒ 描述里的措辞不可靠，本表**只认实调结果**。**

⚠ **为什么必须补参数再探**：`/ai-compare` 返的是 **400（缺 symbol1）而非 403（需专业版）**
⇒ **参数检查在分层检查之前** ⇒ 不带合法参数会分不清「缺参数」与「被分层挡」。

**✅ 免费档可用（34 个，实测 200）**
```
/announcements  /block-trade  /calendar      /concepts      /convertible-bonds  /cyq-perf
/daily          /dividend     /express       /factor-categories  /factors      /hk-hold
/hot-money      /hot-money-detail  /hot-rank /hsgt          /indexes            /ipo
/limit-step     /margin       /minute        /moneyflow     /profile/full       /quote
/quotes         /repurchase   /sector-flow   /share-float   /st                 /stock
/stocks         /survey       /suspend       /ths-boards
```

**🔒 被挡（18 个，403 且带明文套餐名）**
```
专业版: /ai-analyze  /ai-compare  /dragon-tiger  /event-calendar  /financial
        /forecast    /holder-number  /holders    /limit-list      /pledge   /tech-factor
量化版: /announcement-tags  /backtest  /correlation  /factor-values  /ranking  /tick  /volatility
```
⚠ **本条更正了我先前两条建议**：**`/limit-list` 是专业版**（我一度建议「接它，3 次/日」——**免费档调不了**）；
**`/dragon-tiger` 也是专业版**（我把它列进「我们已有、不该重复」时没说清这条）。

**🚫 `/news` → 410「接口已下线，新闻数据源不再对外提供」** —— 注册表里那「20 次新闻因子/日」的额度**无处可用**。

**❓ 未判（4-8 个）**：`/concept-stocks`(themeCode) `/cb-price-chg` `/hk-daily` `/index-daily`
`/ths-board-stocks`(tsCode) `/macro` `/macro/definition` `/macro/latest`(type)
—— 参数我没补对，**标「未判」，不冒充免费**。

### 四·二、⚠️ 免费档 `/announcements` **没有 AI 分析**

**实测返回的全部字段**（`includeContent=true`）：
```
ann_date · publish_time · source · title · category · content · url   (+ sentiment_corrected 偶现)
```
**⇒ 没有 AI 摘要、没有重要性、没有情感倾向。** 我先前把它写成「AI 摘要公告」是**错的**。

**✅ 但免费档给了 `content` = 公告全文（Markdown）** —— 例：
> 「## 平安银行股份有限公司投资者关系活动记录表 编号：… ☑ 特定对象调研 …」

**⇒ 结论：它给**原料**，AI 解析由我们自己做**（见 §七）。

### 四·三、对现有结论的更新

记忆 `finagent-minute-data-infeasible` 的「分钟线深历史不可行」**被印证并量化**：
`/minute` 官方原文「免费版：当日试用。专业版：仅当日数据。**量化版：最近30天。企业版：全量历史。**」
⇒ **连付费的量化版也只有 30 天**，全量历史**只给企业版**。

**另一条上限**：`/limit-step` 的 `limit` **最多 50，超限静默截断不报错**
⇒ 涨停多的一天**拿不全且看不出来**；`limit_board_ladder.py` 已把「取满 50」显式喊出来。

## 五、配额（硬约束，决定「怎么接」）

**每日 200 次 API + 2 QPS；每日 00:00 重置**（用户 2026-09-21 从其控制台提供）。
⚠ 注册表里写的「20 次**新闻因子**」对应的 **`/news` 端点已【已下线】** ⇒ 那半条额度**现在无处可用**。

**⇒ 200 次/日意味着「不可能全市场拉公告」**（5,000+ 只）。**必须选择性**：

| 方案 | 每日调用 | 适合 |
|---|---|---|
| **A. 全市场连板天梯** | **1** | `/limit-step` 一天一次，近乎免费，且**我们没有对应表** ✔ |
| **B. 持仓 + 候选池的公告** | ~50-150 | 只对**自选池/持仓**拉，`includeContent=false` 省 token |
| **C. 事件日历聚合** | **1** | `/event-calendar`（限售解禁/分红/停复牌…） |
| D. 全市场公告 | 5,000+ | ✘ **额度不允许，不做** |

## 六、与现有源的重叠（**别重复接**）

**已有对应表、不该重复拉**：`/dragon-tiger`（龙虎榜）· `/moneyflow`（资金流）·
`/margin`（两融）· `/daily`（日K）· `/macro`（宏观）· `/dividend`（分红）· `/index-daily`（指数）。

**我们完全没有、且免费可调的（真正的增量）**：
`/announcements`（**AI 摘要公告**）· `/limit-step`（连板天梯）· `/hot-money`+`/hot-money-detail`（游资）·
`/cyq-perf`（筹码）· `/survey`（机构调研）· `/hot-rank`（人气）· `/event-calendar`（事件日历）·
`/suspend`（停复牌）· `/st`（ST 状态）· `/factor-categories`（15 类 event_type）。

## 七、公告 AI 解析 —— **用自己的资产自建**（用户 2026-09-22 定调）

**⚠ 先认一件事**：我发现「我们缺 AI 解析公告」时，第一反应是**去借 ApocData 的 AI（付费档）**,
**而不是先看我们手上有什么**。用户点破：「**既然我们缺，为什么不早说？用妙想 MCP + DeepSeek 主，
本地模型（前提：训练/蒸馏成功）辅助。**」

**⇒ 正确设计（分层，各用其长）：**

| 层 | 谁 | 为什么 |
|---|---|---|
| **原料** | ApocData 免费 `/announcements` 的 **`content`（全文 Markdown）** | **免费档给原料不给分析** —— 正好够用 |
| **主体（语义）** | **DeepSeek API** | 重要性/情感/类型/摘要 = **语义判断** |
| **辅助（机械）** | **本地 `qwen2.5-3b-instruct`** | **L2 实测（2026-09-22）**：本地 3B 在**格式/结构化**类基本胜任（`format` 5/6、`tool_call` 7/10），**语义类明显掉**（`classify` 5/8、`extract` 6/8）。⇒ **让它做分块/字段抽取/格式化，不做重要性判断** |
| **旁证** | **妙想 MCP (`mx-ds-mcp`)** | 已有的 MCP，自带 A股数据端点 ⇒ 交叉核对/补充 |
| **长期** | 蒸馏出的领域模型 | **L3，前提是 L2 显示「本地小模型明显不够」**（L2 结论：**部分支持** —— 结构化够、语义不够） |

**⚠ 与 L2 结论的衔接**：L2 的结论是「**格式层下沉本地、语义层留 DeepSeek**」，而公告解析
**恰好是「语义为主 + 格式为辅」** ⇒ **短期就该以 DeepSeek 为主**，本地模型只做预处理。
**⇒ 这不需要等蒸馏成功；蒸馏成功只是把「格式那一半」再省一点。**

**配额**：`/announcements` 走 200 次/日 ⇒ **只能选择性拉**（先只覆盖持仓 + 猎豹候选池，
`includeContent=true` 拿全文），**不可能全市场**。

## 八、建议的第一步（**未执行**）

1. **`/limit-step` —— 最小、最干净的第一步**：**1 次/日**、免费、**我们没有对应表**、
   写入一张新表（`limit_board_ladder`），并**接进 `source_quota` 计数器**（今天刚建的）。
2. 再评估 `/announcements` 的选择性方案（先只覆盖持仓 + 猎豹候选池）。
3. **`/quote` 不进交易路径**（延迟 15min）；**`/minute` 不当历史源**（免费只有当日）。

## 八、未核项

- **免费额度的确切数字**：官方只说「免费体验额度」，**未给数字**；注册表的「200/日」是
  **用户从其控制台读的**（可能是注册后额度，**不是匿名额度**）⇒ **匿名实际上限未测**。
- `/announcements` 的 **AI 摘要/重要性/情感** 字段**在匿名额度下是否返回**：本次探测
  只看到 `sentiment_corrected` 一个标记字段，**摘要正文未出现**（可能需 `includeContent` 或更高档）
  ⇒ **未核，下一次拉样例时确认**。

---

## 九、每日计划（2026-09-22 晚 **实测重订** —— 更正 §五/§六 两处错误）

> ⚠ **先认两处错**（都在本文件上半部分，读的时候别被带跑）：
> 1. **§六 把 `/event-calendar` 列进「免费可调的真正增量」⇒ 错**。实测 **HTTP 200 但 body
>    `code: 403`**「该接口需要 专业版 套餐及以上」。同类的 `/dragon-tiger` 也是 403。
> 2. **§五 成本表里的「每日调用」列全是估的（都写 1）**，本次逐个实测，两处估错（见下表）。
>
> ⚠ **分层判据本身也要更正**：被挡端点返回的是 **HTTP 200 + body `code:403`**，不是 HTTP 4xx
> ⇒ **只看 HTTP 状态会把被挡的当成可用**。判定必须读 body 的 `code`
> （缺参才是 HTTP 400；可用是 HTTP 200 + `code:200`）。先前那批「61 端点逐个实测」的判定口径
> **与此不一致，结论需按此口径复验**。

### 九·一、实测的调用形态（决定「配额够不够」，不是估的）

| 端点 | 免费? | **调用形态（实测）** | 上限（实测 `limit` 行为） | 结论 |
|---|---|---|---|---|
| `/limit-step` | ✅ code 200 | **整表一次** | 上限 50（今日 24 只连板） | ✔ 已接 19:00 |
| `/announcements` | ✅ code 200 | **逐股**（必须传 `symbol`） | 单股 ~5 条 | 见下 |
| `/hot-rank` | ✅ code 200 | 整表一次 | **硬上限 50**（`limit=100/500` 都只给 50） | ⚠ **与 `observation_ths_hot` 重复，不接** |
| `/suspend` | ✅ code 200 | 整表一次 | **恒 20 行，`limit` 被完全忽略** | ❌ 20 行不可能是全市场停复牌 ⇒ 语义不明，**不接** |
| `/st` | ✅ | **逐股**（缺 `symbol` ⇒ HTTP 400） | — | ❌ 全市场 = 5000+ 次，**配额不允许** |
| `/event-calendar` | ❌ **403 专业版** | — | — | ❌ |
| `/dragon-tiger` | ❌ **403 专业版** | — | — | ❌（已有自有源） |

### 九·二、`/announcements` 的两个硬事实（都实测）

1. **没有全市场模式**：`ann_date` / `date` / `start_date+end_date` / `trade_date` 四种写法
   **全部 HTTP 400**（缺必填参数 `symbol`）⇒ **只能逐股，1 股 1 次**。
2. **正文参数的驼峰拼写是硬要求**：
   - `include_content=true` ⇒ **不给 `content`**（**静默忽略** —— 同 §三 记的「传错参数静默忽略」）
   - **`includeContent=true`** ⇒ `content` 出现 ✅
   ⇒ 默认字段：`ann_date, publish_time, source, title, category, url, sentiment_corrected`；
   带 `includeContent` 才多出 **`content`（公告全文）**。

### 九·三、每日计划（在 200 次/日 + 2 QPS 下）

| 时段 | 项 | 调用/日 | 落表 | 状态 |
|---|---|---|---|---|
| 19:00 | `/limit-step` 连板天梯 | **1** | `limit_board_ladder` | ✅ 已接（`81dcb27` 后排的 `limit_board`，待重启生效） |
| 19:10 | `/announcements` **当日 pre_gate_signals ∪ limitup_pool_daily**，**元数据模式**（⚠ **不开 `includeContent`**，理由见下） | **79**（09-22 实测，已剔 7 只 ETF；硬上限 150） | `apocdata_announcements` | ✅ 已建（`announcements_apocdata.py` + 调度 19:10 + 哨兵；待重启生效） |

**⚠⚠ 21:00 实测推翻了我本表原来的写法（`includeContent=true`）—— 量错了维度**
全量池子 86 只开正文 ⇒ **86 只全部 429**：
> `公告PDF日配额已用尽（免费版 2 篇/天）。升级到专业版享无限查看。`

⇒ **「公告正文」走的是独立配额（免费版 2 篇/天），与通用的 200 次/日 是两回事。**
我先前只测了「`includeContent` 能不能给正文」（能），**没测它每天能给几篇** —— 而后者才是约束。
⇒ **默认改为只取元数据**（title/url/category，走 200/日 配额）。实测 **80/86 成功、写入 400 行**。
⇒ 已加**硬闸**：`with_content=True` 且池子 >2 只时**响亮拒绝**（自证：全量池 ⇒ 拒绝、0 行）。

**正文从哪来 —— 用户 2026-09-22 晚选 B，已实施**
⚠ **`pdftotext` 不在系统 PATH 上**（实测：干净环境 `shutil.which` → `None`）—— 它来自
**Git for Windows 附带的 mingw64**，只有 Git Bash 会注入那条 PATH
⇒ 按常规写法会在「我测通过、调度里失败」。已**硬编码绝对路径 + 找不到就响亮失败**
（同 `watchdog.bat` 对 `py-spy`）。⚠ 该依赖是脆的，真丢了就装 `pypdf` 兜底，别静默降级。
**实测**：32/34 成功、157,992 字；2 篇失败是**扫描件没有文字层**（pdftotext 固有限制，需 OCR）。
**消费者（避免「买菜不做饭」）**：`digest()` → 挂进 `briefing.py` 的
`generate_morning_briefing`（复用既有「系统固化，非 LLM 生成」追加机制）。
（下表保留三方案对照，供归档）

| 方案 | 来源 | 覆盖 | 代价 |
|---|---|---|---|
| A | ApocData `includeContent` | **2 篇/天** | 无新依赖，覆盖极小 |
| **B ✅ 已实施** | **自己抓 `url`** —— 实测 `static.cninfo.com.cn` **直接可抓**（HTTP 200、真 PDF）、**不耗 ApocData 配额** | 池子全覆盖（实测 32/34 成功） | ✅ **零安装**：本机已有 `pdftotext`，抽中文财报**完美**（96KB PDF → 3,324 字干净中文） |
| C | 只要元数据 | 全覆盖 | 无（但正文永远缺失） |

⚠ ApocData 那 2 篇/天的价值正是**它替我们做了 PDF→文本**（拿到的 `content` 是已抽好的 13 万字符）。
⚠ 另：**ETF 在 `/announcements` 上恒 HTTP 400**（实测 513120/515880/588170）⇒ 池子已剔除非股票代码，
**并响亮报出剔除数**。
| — | 其余免费端点 | 0 | — | ❌ 逐条理由见九·一 |
| **合计** | | **≤151**（<200 上限） | | |

**⚠ 池子定义的更正（实测）**：原文写的「持仓 + 猎豹候选池」**两个都不行** ——
两账户今日**均空仓**（`sim_positions`/`exec_positions` 各 0 行）；而**猎豹候选池是内存态、
没有表**（`/hunter-pool` skill 自述），独立盘后进程**取不到**。
⇒ 改用**有表的**池子：**`pre_gate_signals` ∪ `limitup_pool_daily`（当日）** = 「系统当天真正
关注过的股票」。09-22 实测 **23 ∪ 63 = 86 只**（正常日 `pre_gate_signals` 可达 318 ⇒ 并集或达
~350 ⇒ **上限真的会生效**）。

**⚠ 三条设计约束（从实测直接推出来）**
1. **池子必须封顶**：逐股 ⇒ 池子大小 = 配额消耗。建议**持仓 ∪ 猎豹候选池**，并**硬编码日上限**
   （如 ≤150），超出即截断**并响亮报数**（不许静默）。
2. **`includeContent` 是唯一正确拼写** —— 写错不报错、只是没有正文。
3. **AI 解析层是这一项的真正消费者**（用户 09-22 定调：**DeepSeek 主 + 本地模型辅 + 妙想旁证**）
   ⇒ **只建采集器不建解析层 = 「买菜不做饭」**（本项目已命名的反模式）
   ⇒ 采集器与解析层**要么一起上，要么先别上**。

### 九·四、仍未核
- **匿名额度与账户额度是不是同一个池**：注册表里的 200/日来自用户控制台读数；本次探测的
  十几次匿名调用后控制台是否同步扣减，**未核**。⇒ 保守做法：**我们自己发的每一次都记账**
  （`src/utils/source_quota.py`），账本当下界用。
