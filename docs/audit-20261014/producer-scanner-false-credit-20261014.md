# 生产者扫描器的「假信用」亚型 · goal① 第七条族（2026-10-14）

> ⛔ 只读诊断 + 1 次**副本喂靶**。⛔ 未改 `scripts/freshness_sentinel.py`（既冻又被别人在飞改）。
> 触发：`test_no_producer_guard` 报 `llm_calls` 既命中又在假阴性清单里 —— 我顺着查规则①的**信用来源**。

## 0. 一句话

`find_producers` 规则①（接线本体）是**逐行子串**扫描 ⇒ **注释与字符串里的表名也算「有生产者」**。
实测 39 张 RULES 表里，**6 张的「有生产者」唯一证据来自规则①**；其中 **2 张的证据不是接线、是散文/读语句**
（`daily_briefings` = 一条 `SELECT`；`dragon_tiger` = 一个字典键 + 一条日志）。
⇒ ⭐ 与 `llm_calls` 那类**响亮的假阳性**互补：这是**静默的假信用** —— 写者若被删，哨兵**永不变红**。

⚠ **严重度（⛔ 别把它读成活的故障）**：这 2 张表的**真写者今天都在**（`briefing.py:511` ORM · `src/data/market/dragon_tiger.py`）
⇒ 本条是 **潜伏缺口，⛔ 不是当前的数据错误**。它的危害是**判据面**的：哨兵对「写者被删」这个事件**结构性失明**。

## 1. 规则① 的形状（实测，⛔ 非读注释）

`_scan_any(files, table, root)`：`for line in lines: if table in line: hits.append(...)` —— **纯子串**，不区分
注释 / 字符串 / 标识符。对两个本体文件逐 token 分类（Python **3.14.6**，f-string 已按 PEP 701 拆 `FSTRING_*`）：

| 文件 | ①命中的表 | 其中有 **NAME（标识符）** 的 | 其余全是 COMMENT/STRING/FSTRING |
|---|---|---|---|
| `src/agent/scheduler.py` | 9 | **0** | 9 |
| `src/web_server.py` | 17 | **2**（`futures_daily` · `limit_board_ladder`） | 15 |

⚠ **量具自曝**：我上一轮的分类器用 `tok.type == STRING` 抓字符串 ⇒ **漏掉全部 f-string**（3.14 把它们拆成
`FSTRING_MIDDLE`）。`llm_calls` 那处 `f"[llm_calls] …"` 因此被记成「只有 COMMENT」。**结论不变**（仍是不可执行文本），
但**这一版分类器会漏 f-string** —— 记在此（准则 25：我的量具自己就是一次截断视图）。

## 2. 逐表归属：谁靠规则①活着

对每张 RULES 表把 `find_producers` 的命中拆成 **①（本体，出现即算）** vs **②③（其余入口/一跳，必须写语句）**：

- ①**唯一**证据的表 = **6 张**
- ① 与 ②③ 都有 = 5 张 · 完全 0 命中 = 19 张（应 == 22 成员假阴性清单的子集）

6 张 ①-唯一表**逐行读原文**后的二次分类（⛔ 我第一版判「4 张全散文」是**过头**的 —— 见 §3）：

| 表 | ①命中原行 | 性质 | 信用成立？ |
|---|---|---|---|
| `limit_board_ladder` | `from src.data.market.limit_board_ladder import catchup as _catchup_ladder` | **import = 真接线** | ✅ |
| `limitup_pool_dtgc` | `"mairui_dtgc": ("src.data.market.limitup_pool_dtgc", "limitup_pool_dtgc", …)` | **可执行分派配置** | ✅ |
| `limitup_pool_zbgc` | 同上（派发表 tuple） | **可执行分派配置** | ✅ |
| `limitup_pool_mairui` | `"src.data.market.limitup_pool_mairui", "mairui涨停池",` + `"limitup_pool_mairui", "mairui_ztgc.log",` | **可执行分派配置** | ✅ |
| `dragon_tiger` | `if tresult["dragon_tiger"] > 0:` + `print(f"… 龙虎榜 {tresult['dragon_tiger']}只 …")` | **⚠ 字典键 + 日志**（真写者在 `src/data/market/dragon_tiger.py` 库模块） | ⛔ **假信用** |
| `daily_briefings` | `"SELECT llm_model, market_summary FROM daily_briefings WHERE date=? "` | **⚠ 读语句（读者）** | ⛔ **假信用** |

## 3. ⚠ 我自己的订正（准则 19/25）

我上一句说这 6 张里「4 张 ①命中**全是散文**」。**逐行读原文后作废**：`limitup_pool_dtgc` /
`limitup_pool_zbgc` / `limitup_pool_mairui` 的命中原行是 **派发表里的字符串字面量**（可执行配置，调度器会消费），
⛔ 不是散文。⇒ 真·假信用是 **2 张**，不是 4 张。**判据的单位（token 类型）粗于事实的单位（这行是不是接线）**
⇒ 我只能输出**候选**，必须逐行读原文才能判（准则 29）。

## 4. 喂靶自证（准则 10 · 副本上做，⛔ 不动工作树）

`daily_briefings` 的真写者 = **ORM**（`src/agent/briefing.py:511 s.add(DailyBriefing(…)`，模型
`src/data/storage/models.py:738 __tablename__="daily_briefings"`）；**全仓无一条字面 `INSERT INTO daily_briefings`**。

在**临时副本**里把本体文件那个 `daily_briefings` 字串抹掉：

```
原树 find_producers('daily_briefings') = ['src/web_server.py:514']      ← 那是一条 SELECT
副本（抹掉该行表名）                    = []                            ← 塌到 0
```

⇒ **唯一撑住「有生产者」的，是一次读查询。** 而 `test_no_producer_guard` 的闭包是
`set(_PRODUCER_EXPECTED) == hits | fn` 且 `not (hits & fn)`；`daily_briefings` **不在**假阴性清单（实测 in FN=False）。

⭐ **推论（机制推断，依据 = `llm_calls` 已复现的那条红）**：若那位 ORM 写者被删/改名（或那条 SELECT 被改成
参数化查询），`daily_briefings` 会掉出 `hits`、又不补进 `fn` ⇒ **闭包断言变红**。即：**哨兵今天对这张表的
「有生产者」判定，借的是一个读者的字符串。**

## 5. ⚠ 显而易见的修法被这道闸【自己】禁止

直觉修法 = 「把 `daily_briefings`/`dragon_tiger` 补进 `PRODUCER_SCAN_FALSE_NEGATIVE`」（清单的立意正是
「写者在库模块、入口只 import ⇒ 扫描器看不见」）。**不行**：`test_no_producer_guard` 断言
`not (hits & fn)` —— 一张**已被命中**的表**不许**同时在假阴性清单里（这正是 `llm_calls` 那条红的原文）。

⇒ 剩下两条路，**都是机制改动**：
- (a) 收紧规则①：只认「非注释行」—— ⚠ 实测**不够**：`daily_briefings` 的 SELECT 与 `dragon_tiger` 的字典键
  都是**代码行**，收紧到「非注释」**照样放过**；收紧到「非读语句」则脆且会误伤。
- (b) 引入第三态清单（「①命中但信用是读/散文」）—— ⛔ 新增机制。

⇒ **两条都在冻结面内** ⇒ 本条**归待裁**，⛔ 本段不动。

## 6. 待裁（可复制短句）

```
批准把 scripts/freshness_sentinel.py 规则①的信用分为三态：真接线（import/派发表）· 读语句 · 散文/日志——
后两态不再计入「有生产者」，并同步 daily_briefings(ORM 写者) 与 dragon_tiger(库模块写者) 到假阴性清单。
```

## 7. ⛔ 不做 / 未核

- ⛔ 不改 `scripts/freshness_sentinel.py`（冻件 + 别人在飞改；同时改会撞同一文件）。
- ⛔ 不删 `llm_calls` 的假阴性条目（那条命中来自散文，删它 = 掩盖扫描器缺陷）。
- ✅ **`dragon_tiger` 亦已副本喂靶**（2026-10-14 补跑）：原树 `['src/web_server.py:3801',':3802']` → 副本抹掉那个
  字典键+日志后 **`[]`** ⇒ 两处假信用**同形状、均已自证**（不是同一条通路上的重复计数）。
- ⚠ **未核**：本节只覆盖了 RULES 的 39 张表；`NO_PRODUCER` 名单（另一域）**未查**是否也有假信用。
