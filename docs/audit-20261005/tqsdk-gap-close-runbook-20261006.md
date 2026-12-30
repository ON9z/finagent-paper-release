# tqsdk 补数：一条命令 + 一条验收 SQL（2026-10-06）

> 对应顾问报告 `deepseek-tqsdk-free-tier-20261006.md` 停止线表的第 3 项 ✅「生成『一条命令 + 一条验收 SQL』交付」。
> 前两项 ✅（只读探针 / 脚本改成幂等+增量）见下方「代码面」一节。
>
> ## ⛔ 授权门（本页**不含**任何已执行的写操作）
>
> 下面命令**会写生产库**，我**未执行**，等你点名。点名请照顾问给的形式逐项给：
>
> ```
> 授权补数：futures_daily 78 品种 + futures_minute 全品种，窗口 2026-09-28~09-30，写两个库。
> ```
>
> ⚠ `market_data.db` / `minute_bars.db` 的写权限**不在** 2026-10-05 授权裁决覆盖面内
> （`authorization-ruling-20261005.md` §3 逐字：「写生产库（片 4 那 8 项之外）: ⛔**不变**」）。

---

## 0. 这次到底缺什么（一手实测，非推测）

| 表 | 库 | 缺的交易日 | 规模 | 判据 |
|---|---|---|---|---|
| `futures_daily` | `market_data.db` | 2026-09-28 / 09-29 / 09-30 | 77 个品种 × 3 天 | 见 §3 验收 SQL，**今天跑 = 77** |
| `futures_minute` | `minute_bars.db` | 同上 | 87 个品种 | 见 §4 验收 SQL，**今天跑 = 87** |

**为什么不是「78 × 3」**（顾问报告 ③ 逐字：「这是**上界**」）：
- 78 是「库里有行的品种数」的**上界**，真实缺口只能对齐**同一个 symbol 集合**。
- `LR`（CZCE）自 **2026-01-16** 起源侧就返回 0 行（两表同时停）⇒ 那是**源的状态**，
  ⛔ 不是我们的缺口，补数也补不出来。
- 只有 **10 个**品种（`src/data/market/futures_daily.py` 硬编码的那 10 个主连）
  有 09-28~09-30 —— 它们由 16:00 调度在跑 ⇒ **缺口实际是 87−10 = 77 个**。

**这不是事故，是欠账**：`src/data/market/overseas_macro.py:143` 只读 `au`/`ag`，
调度器 `scripts/agent/scheduler.py:107` 只拉那 10 个 ⇒ 多出来的 78 个品种当前**无消费方**。
⇒ 补它 = 补齐**未来**要用的历史，⛔ 不是在堵一个正在漏的洞。

---

## 1. 预检（只读，不写库）

```bash
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
  logs/tmp/_probe_tq_live_20261006.py
```

期望：`✅有数 87 | ⚪空 1 (LR) | ❌异常 0`（约 9 秒）。
⚠ 若「有数」显著低于 87，**先停下** —— 那是源侧变了，不是补数能解决的。

---

## 2. 一条命令（⚠ 写库）

```bash
# 日线：77 个品种 × 3 天（增量按区间，只从各品种 MAX(trade_date)-1 天拉起）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
  scripts/pull_all_futures.py

# 分钟线：只补缺口（复用已校准的 fetch_block / write_min）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
  scripts/_tq_min_gap_pull.py --limit 5     # 先 5 个冒烟
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
  scripts/_tq_min_gap_pull.py               # 冒烟绿了再全量
```

⚠⚠ **两条「顺手改动」会骗人（2026-10-06 一手实测，两条都别做）**

1. ⛔ **别给日线那条加 `--end 2026-09-30`** —— 它会变成**空操作**，打印「成功 1 / 失败 0」
   而看起来像已经交付了。
   判据在 `scripts/pull_all_futures.py:221` **逐字**：
   `if args.force or p[0] not in have or have[p[0]][1] < str(end - _dt.timedelta(days=7))`
   ⇒ 跳过判据比的是 **`end − 7 天`** ⇒ `end=09-30` ⇒ 阈值 **09-23** ⇒
   77 个 `MAX(trade_date)=09-24` 的品种（`'09-24' < '09-23'` **为假**）**全被跳过**。

   只读实测（`GROUP BY symbol` 取 `MAX(trade_date)`）：`09-24`→**77** · `09-30`→**10** · `01-16`→**1**（`LR`，源侧死品种）

   | `--end` | 阈值 | 会被选中 |
   |---|---|---|
   | `2026-09-30` | 09-23 | **1**（只有 `LR`）⇒ 空操作 |
   | 不传（默认 = 今天） | 今天 − 7d | **78** = 77 + `LR` ⇒ ⭐ 就是你要的 77 个 ✅ |

   ⇒ ⭐ **照原文跑**。⛔ 别把 `end` 设成「补数的最后一天」—— 那正好落进那 7 天余量里。

2. ⛔ **别改成 `--force --only <77 码>`** —— 那**更贵**，不是更安全。
   `_start_for`（`scripts/pull_all_futures.py:229-232`）逐字：`if args.force or sym not in have: return START`
   ⇒ 加 `--force` 会让这 77 个品种**从 `START = 2016-01-01` 重拉全史**；
   ⛔ 而**不加** `--force` 时走的才是 `MAX(trade_date) − 1 天` 增量（本次只需从 09-23 起）。
   ⚠ 本条是**订正**一条正在流传的说法（「`--force` 在此不增取数代价」，见 `docs/anchor/handoff/000526.md` ②）
   —— 按本行源码，那句**是错的**：`--force` 改的正是取数**起点**。

**退出码**（2026-10-06 新加，两者同口径）：

| 码 | 含义 |
|---|---|
| `0` | 干净 |
| `2` | 缺 `TQ_USER` / `TQ_PASSWORD` |
| `3` | **有异常** —— 取数抛异常，**或**库内本来有行的品种却取回 0 行 |

⭐ 判据是**双向**的：库内本来就空的品种取回空**不算异常**（新品种未挂牌），
⛔ 不是「看见空就报」。喂靶证据见 §5。

⚠ **想补历史中部空洞**（不是尾部）⇒ 必须 `pull_all_futures.py --force`：
增量只从 `MAX(trade_date)-1 天` 拉起，**看不到 2018 年缺的那一段**。

---

## 3. 验收 SQL · 日线（一条）

```sql
-- 判据: 节前最后一个已全量覆盖的交易日里的每个品种, 在 09-28/29/30 三天都要有行。
--   ✅ 修完必须 = 0 ；⛔ 若恒为 0 说明判据废了 —— 实测【修前 = 77】，见下。
WITH base AS (
    SELECT DISTINCT symbol FROM futures_daily WHERE trade_date = '2026-09-24'
)
SELECT COUNT(*) AS still_missing
FROM base s
WHERE (SELECT COUNT(*) FROM futures_daily x
       WHERE x.symbol = s.symbol
         AND x.trade_date IN ('2026-09-28','2026-09-29','2026-09-30')) < 3;
```

**实测（2026-10-06，只读连接 `mode=ro`）**：
- `base` 集合 = **87** 个品种；
- 上面这条现在返回 **77** ⇒ ⭐ **判据不是恒真**，它真的在检测缺口；
- 修完后必须变成 **0**。

## 4. 验收 SQL · 分钟线（一条）

```sql
-- 同口径, 但分钟线的「有行」按 ts 前缀判。
SELECT COUNT(*) AS still_missing
FROM (SELECT DISTINCT symbol FROM futures_minute
      WHERE substr(ts,1,10) = '2026-09-24') s
WHERE (SELECT COUNT(*) FROM futures_minute x
       WHERE x.symbol = s.symbol AND x.ts >= '2026-09-28') = 0;
```

**实测**：现在返回 **87**（3.6 秒）⇒ 非恒真；修完后必须 **0**。

---

## 5. 代码面（本次三处 ✅ 的落地，均已提交前验证）

| 文件 | 改了什么 |
|---|---|
| `scripts/pull_all_futures.py` | ① `_SCHEMA` 补漏掉的 `src` 列（原在**全新库**上会 `no such column: src`）② `datetime` 量纲注释订正（纳秒，⛔ 非秒）③ `main()` 增量按区间 + 失败出声 + 退出码 |
| `src/data/market/futures_daily.py` | 异常与空结果**分开计**；异常**不写库**；`main()` 退出码；落地模块 docstring `:32` 早已写下的那条要求 |
| `scripts/_tq_min_gap_pull.py` | 同上一类：异常不写库；既有品种取回空 ⇒ 红；`✅ 完成` 不再在异常时出现 |
| `scripts/pull_all_futures_minute.py` | 同上（块级）；另加**品种级**双向判据（新符号空 = 正常） |

⭐ **为什么一次改四个文件**（准则 23「这条判据该用在几处」）：
这四处的病灶是**同一个类** —— `rows = []` 同时被用作「源抛异常」和「源说这段没有数据」，
两者在下游**同形**。只修日线那条（也是你实际要跑的那条）就是
准则 17 说的「半个修复」：把看得见的噪声换成看不见的污染。

**喂靶证据**（准则 10：拿已知坏样本喂一遍，证明它真的会红）：
- `logs/tmp/_feed_futures_loudfail.py` ⇒ **11 项断言全过**（坏样本红 / 好样本绿双向夹逼）
- `logs/tmp/_feed_min_gap_loudfail.py` ⇒ **6 项断言全过**（同上）

**未覆盖的方向（如实写）**：本组守卫管的是「失败 vs 空」，⛔ **不管**「取回来的行数偏少」
（部分截断）。后者由既有的 `incomplete_symbols()`（续跑判据，修于 09-17 `#127`）覆盖。

---

## 6. 遗留给下一轮的（⛔ 本页不处理）

1. **把补数并入 16:00 job** —— 顾问停止线表列为「⛔ 等点名」，且属机制面。
2. **`freshness_sentinel` 对 `futures_daily` 只看表级** —— ⚠ 订正（2026-10-06）：
   本条初稿写「它**声称**守护逐品种的新鲜度」—— ⛔ **那句话是我加给它的，它自己没这么声明**
   （`scripts/freshness_sentinel.py:106` 该行的理由栏逐字只有 `"futures_daily 16:00"`
   = 生产者名，⛔ 不含覆盖范围的声明）。按「存在≠有意」的判据，⛔ 不许把意图挂到没写意图的地方。
   ⭐ 改按它**自己的**话记：消费循环在 `scripts/freshness_sentinel.py:1243`
   （`for name, col, tol, why in RULES:`）只比**表级** `MAX(date)`；
   而它**自己**在 `:1351` 逐字写着这个形状的后果 ——
   「⚠ 必要性：上面的 RULES 只比 `MAX(date)` ⇒ 「只写了 1/3 宇宙」时 `lag=0` 一切正常」
   ⇒ 随后 `:1352+` 补了一道**同日行数比**的完整性闸（W29）。
   ⚠ **而那道闸只接了 `stock_daily_qfq` 一张表**（走权威 `_check_qfq_completeness.py`）
   ⇒ `futures_daily` 不在其中 ⇒ 87 个品种集体停更时它**看不见**（10 个还在更，表级 MAX 就新鲜）。
   ⚠ 结论强度：这是**读源码 + 读它自己的注释**得到的（⛔ 我没有喂靶跑过「87 品种停更 ⇒ 哨兵静默」）。
   若日后要动它，判据见既有教训「一条判据该用在哪几处，枚举了吗」。
3. **`LR`（CZCE）自 2026-01-16 起源侧为空** —— 未核是「合约不活跃」还是「源侧改口径」。
