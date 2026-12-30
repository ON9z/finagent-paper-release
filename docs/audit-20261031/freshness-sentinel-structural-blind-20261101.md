# 新鲜度哨兵的结构性盲区：**它的「全库」是靠 6 个列名枚举出来的**

- 发现时刻：2026-11-01 09:1x（`date` 实读 09:06:52 起本段 · 09:10:51 写本件）
- 怎么发现的：给 `analyst_rating` / `fundamental_indicators` / `news_articles` 写缺陷件时，
  先问了一句「**那 1727 行的新鲜度哨兵为什么没报？**」（准则 19：先读对象自己声明的规矩）
- 性质：**测量 + 判定**（⛔ 未改哨兵 · ⛔ 未改库 · 探针只读 `mode=ro`）

---

## 1. 它自己声明的规矩（逐字，`scripts/freshness_sentinel.py`）

存在理由（`:4`）：

> `数据新鲜度哨兵（只读）—— 「表停更 X 天」必须由脚本说出来，不靠人偶然发现。`

判据的正面（`:1446` 注释）：

> `# 这是本哨兵**判据的正面**（WHY 见 dated_tables 上方）：沉默必须是不可能的。`

`--strict` 的口径（`:1679`）：

> `# --strict = 「**全库每一张有日期列的非空表都已被判定**」。UNCLASSIFIED 也让它红`

⭐ **三条都要求「全库」。** 所以下面的问题不是「它该不该管这几张表」——
是「**它说的『全库』到底覆盖了什么**」。

## 2. 机制：`dated_tables()` 只认 6 个**名字**（读码，逐字）

```python
# scripts/freshness_sentinel.py:1171
DATE_COL_CANDIDATES = ("date", "trade_date", "day", "dt", "timestamp", "ts")

def _table_date_col(conn, table):        # :1180
    """这张表的日期列（按 DATE_COL_CANDIDATES 优先级）→ None = 没有日期列。"""
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info(...)")]
    low = {str(c).lower(): c for c in cols}
    for cand in DATE_COL_CANDIDATES:
        if cand in low:
            return low[cand]
    return None                          # ← 一个候选名都没中 ⇒ 判「没有日期列」
```

`dated_tables()`（`:1202`）用它逐表判定；而 `evaluate()` 里那张
「**默认拒绝**：不在分类表里 ⇒ UNCLASSIFIED」的表（`:1446-1448`）**遍历的正是 `dated_tables()`**。

⭐ 我核过这一点是**唯一通路**（准则 07）：全文 4 处 `sqlite_master`，其中只有 `:1206`
是枚举全库表名，`:1146/:1153/:1175` 是注释与引号函数 ⇒ **不存在第二条枚举**。

⇒ 于是一张时间轴叫 `report_date` / `publish_time` / `publish_date` / `end_date` / `pub_date`
的表，**在 `dated_tables()` 里根本不出现** ⇒ 它**结构上不可能**进入
`fails` / `unclassified` / `empty_dated` 任何一桶。

⭐⭐ 关键：**「没被枚举到」和「一切正常」在输出里同形** ——
这正是它自己在 `:1153` 立项要防的那种沉默，只不过这次沉默发生在**枚举层**，不是判定层。

## 3. 实测量（`logs/tmp/_mc4/_sentinel_blind_20261101.py` · **rc=0 · 四判据全过**）

探针**直接 import 哨兵自己的** `_table_date_col()` / `dated_tables()`
（准则：探针必须用被评对象自己的构造器，⛔ 不另写一把尺子）。

```
A4 对照：哨兵 dated_tables() = 69 · 它自己 JSON 报 69          ⇒ 一致（同一个库/同一时点）
A1 正面（已知好样本**必须**被看见）：
   stock_daily  → 'date'   PASS
   block_trades → 'date'   PASS          ← 若这条红，说明本探针接错了对象
A2 背面（已知坏样本**必须**看不见）：
   fundamental_indicators → None  PASS      analyst_rating → None  PASS
   news_articles          → None  PASS      policy_events  → None  PASS
   holder_number          → None  PASS      ← 若任一返回列名 ⇒ 本件结论翻转
A3 规模：全库 113 张表，其中「列名像日期、哨兵一个都不认、且非空」= **28 张**
```

⭐ **双向**（准则 05）：`A1` 防「它什么都看不见」，`A2` 防「它其实看得见」。
两条同时过，「盲区」这一判才站得住；任一条换成单边都会恒真。

## 4. 这 28 张里，真正是「数据时间轴」的那几张（读数 2026-11-01）

⚠ **口径（准则 29）**：28 是**候选集**，⛔ 不是「28 个缺陷」——
里面混着**进度账本**（`_*_progress`）、**状态机**（`observation_deadzone_*`）、
**审计字段**（`updated_at`）。判一张表是不是缺陷，仍要单独看「源端有没有新数据」。

| 表 | 时间轴列 | max（2026-11-01 实读） | 判 |
|---|---|---|---|
| `analyst_rating` | `report_date` | **2026-09-08**（54 天） | ⛔ 已单独立件（无入口） |
| `fundamental_indicators` | `report_date` | **2026-06-30**（124 天） | ⛔ 已单独立件（`already_done` 冻住） |
| `news_articles` | `publish_time` | 2026-10-30（新鲜） | ⛔ 缺陷在**值**（235 行 1718/1785），不在停更 |
| `policy_events` | `publish_date` | 2026-10-30（新鲜） | ⛔ 同上，是继承 |
| `finance_pit` | `as_of` / `statDate` | as_of **2026-09-30** · statDate 2026-06-30 | ⚠ **未定，见 §5** |
| `funds` | `updated_at` | **2026-07-28**（96 天） | ⚠ 候选，未判 |
| `exec_events` | `event_date` | 2026-10-15 | ⚠ 事件驱动，未判 |
| `holder_number` | `ann_date` / `end_date` | 2026-09-12 / **20270630** | ⚠ `end_date` 是**未来值**，见 §6 |
| `ths_balance_sheets` / `ths_cash_flow_statements` / `ths_income_statements` | `report_date_ms`（**整数毫秒**） | 2026-09-01 / 2026-09-01 / 2026-09-14（各仅 1 行） | ⚠ 未判；主体在 2026-08 |
| `futures_ranking_pull_progress` | `cursor_date` | **2027-08-27** | ⛔ **期货，按用户口径不碰，只登记** |

⇒ ⭐ **今天靠偶然挖到的三处，100% 在这个盲区里**（`analyst_rating` / `fundamental_indicators` / `news_articles`
—— 以及连带发现的 `policy_events`）。这不是巧合：**它们的共同点就是时间轴换了名字**。

## 5. `finance_pit`：**我判它是设计口径，⛔ 不是缺陷**（并且这说明「盲区」比「停更」更该先修）

```
finance_pit 759,976 行 · as_of 阶梯（尾 4 档）：
  as_of=2026-09-30 → 22,085 行 · 5,522 只 · max(statDate)=2026-06-30
  as_of=2026-06-30 → 22,016 行 · 5,504 只 · max(statDate)=2026-03-31
  as_of=2025-12-31 → 21,889 行 · 5,477 只 · max(statDate)=2025-09-30
```
⭐ 形状是「**as_of 那一档装的是它当时已知的上一期**」⇒ `as_of=2026-09-30` 装 Q2 是**对的**。
下一档 as_of 是季末 `2026-12-31`（**还没到**）⇒ 今天看不到 Q3 **符合这个阶梯**。
⚠ **所以我 §4 表里给它标「未定」而不是「停更」**：判它是不是缺陷要先读 `finance_pit_ingest.py`
的 as_of 取值规则 —— ⛔ 本件没读，**标未核**（准则 08）。

## 6. 顺带量到的两个「未来日期」（⛔ 只登记）

```
holder_number.end_date          max = '20270630'          （另有 3 行 '1900-09-28' 一类哨兵值）
futures_ranking_pull_progress.cursor_date max = '2027-08-27'
```
⭐ 这两处是**方向相反**的同族问题：`news_articles` 那 235 行是**过去**的伪日期，
这两处是**未来**的伪日期。⚠ 一个未来日期**不会**被 `>= cutoff` 丢行（它恒真），
但它会**污染 `MAX()`** —— 即：**任何「按 max(col) 判断新鲜度」的消费者，都会被它骗成「很新鲜」**。
⇒ 这正是把未来值纳入普查的理由（我原来的普查只看 `< 1990`，`> 2035` 那条一度是死条件）。
⛔ `futures_ranking_pull_progress` 属期货，按用户口径**不碰**；`holder_number` 只登记。

## 7. 为什么这条比单个缺陷更重要

`analyst_rating`（54 天）· `fundamental_indicators`（124 天）· `news_articles`（235 行）
是**三个独立缺陷**，修法是三份不同的活。但它们**共享同一个「为什么没人发现」**：

| | 单个缺陷的修法 | 本条的修法 |
|---|---|---|
| 治的是 | 那一张表 | **整个「换了名字的时间轴」这一类** |
| 再发一次会不会被发现 | 不会（同类新表一样看不见） | 会（枚举层补上就都进默认拒绝） |
| 成本 | 三次 | 一次 + 逐张定性 |

⭐ 与准则 17（半个修复比没有修复更误导）同形：**只补那三张表的分类，等于把「看得见的三个」修好，
而把「看不见的一整类」留在原地** —— 而且**每一次修完都会让哨兵的绿看起来更可信**。

## 8. 修法（⛔ 未施加 —— 改生产脚本，须用户点名）

| 方案 | 做法 | 判据（可证伪） | 风险 |
|---|---|---|---|
| **A（推荐）** | `DATE_COL_CANDIDATES` **只加不改**：追加 `report_date` `pub_date` `publish_time` `publish_date` `ann_date` `end_date` `statdate` `as_of` `cursor_date` `report_date_ms` | 加完 `dated_tables()` 必须 **69 → ≥ 90**；且 §3 的 A2 那 5 张**全部变成非 None** | ⚠ 一加就会**一次性冒出 ~28 条 UNCLASSIFIED** ⇒ 噪声洪峰。而 `--strict` 的 N8 分档（`1=旧债 / 3=新增`）会把它们全算「新增」⇒ rc=3 |
| **B（更稳）** | 不动 `DATE_COL_CANDIDATES`，另加一张**显式轴登记表**（表名→时间轴列），只登记数据类表 | 登记表里每张表必须**逐张**附「源端 cadence」；未登记且有时间轴的表 ⇒ 报 `UNREGISTERED` | ⚠ 又是一张要人维护的名单（准则 13：准入 ≠ 清理） |
| C | 不动 | 无 | 同类新表**继续**与「正常」同形 |

⚠ **A 的噪声洪峰不是缺点，是它本来该暴露的量** —— 但必须**先有 §4 那种逐张定性**再开，
否则会用「先关掉再说」收场（正是它 `:22` 自己写的那种失败：「哨兵第一天就变成噪声源，
然后所有人学会忽略它 —— 那比没有哨兵更坏」）。

⭐ **A 与 B 不互斥**：A 保证「不漏」，B 保证「不洪峰」。**先 B 兜住已知，再 A 打开默认拒绝。**

## 9. 怎么算我错

| 我可能错在 | 怎么查 | 不成立意味着什么 |
|---|---|---|
| `dated_tables()` 不是唯一枚举 | 全文 `sqlite_master` 只有 `:1206` 一处枚举（已核） | 若有第二条 ⇒ 盲区结论作废 |
| 6 个名字之外，哨兵另有补列逻辑 | 重跑 `_sentinel_blind_20261101.py` 的 A2 | 若有 ⇒ 本件翻转 |
| 28 张里多数不是数据表 | §4 已逐张列 read-out | 数会缩，但「三处今天挖到的全在盲区」不随数变 |
| 哨兵好久没跑 | 本次 rc=0 且 A4 与它自己 JSON 对得上（69=69） | 若它本来就没人跑 ⇒ 那是**另一个**缺陷，两件都要立 |

⚠ 本件的探针**只认列名**（和哨兵同一个假设面）⇒ 若某表的时间轴叫 `pt` / `period` / `m`，
**本件同样看不见**（准则 24：grep 只在你猜对了词时有效）。
⛔ 别把 28 读成「全库只有 28 张不可见的表」。
