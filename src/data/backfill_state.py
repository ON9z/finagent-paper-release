# -*- coding: utf-8 -*-
"""日线补拉的**状态机**（账本 `#127`② 的成员 / 用户裁决 `A-4` 的**第一步**）。

## 为什么要有这个东西

`_daily_backfill_progress.last_date` 这一列**同时**兼职三件事：日期、进度、错误码。
而跳过判据是 `WHERE last_date >= ?`（**字符串序**）⇒ ⭐ 任何非日期值都排在
任何 ISO 日期**之后** ⇒ 一律被当成「比 recent 更新」= **已完成**。

⚠ 那只是**症状**。真问题在**语义**：那一列**没有区分**下面这些完全不同的情形 ——
「还没取过」「取了但失败了」「源端明说没有」「已经取到了」「标的不存在了」。
⇒ ⭐ **用户 2026-09-26 的裁决（`A-4`）= 先把状态机定义出来，再抽样重跑**
（⛔ 不一次 6000 个）。

## 状态集：五个系统态 + 一个「分不出来」的裁决态

⭐ 用户点名的是**四个「不是正常完成」的态**（未取 / 失败 / 确无 / 已作废）
—— ⚠ 而**正常完成那个态必须单列**，否则「未取」没有对偶（⛔ 一个只有异常的
状态机连「正常」都定义不了）。

| 态 | 中文 | 含义 | 重试？ |
|---|---|---|---|
| `PENDING` | 未取 | 表里**没有这一行** ⇒ 从没取过（或上次失败后没写行） | ✅ 下一轮就取 |
| `FAILED` | 失败 | 取过，**但我们【不知道】答案**（网络/解析/形状错） | ✅ 要重试 |
| `CONFIRMED_EMPTY` | 确无 | ⭐ 源端**明说**没有数据（`raw.startswith("null")`） | ⏸ 不必重试 |
| `FETCHED` | 已取到 | `last_date` 是一个**日期**（ISO 或紧凑 `YYYYMMDD`） | ⏸ 按新鲜度 |
| `RETIRED` | 已作废 | 标的**不在宇宙里**了（退市/代码失效） | ⛔ 永不重试 |
| ⚠ `LEGACY_AMBIGUOUS` | **分不出来** | ⭐ 见下 —— 这是**存量数据**的裁决态，⛔ 不是一个系统态 | ⚠ 待抽样 |

## ⭐⭐ `LEGACY_AMBIGUOUS`：为什么它必须单列（本模块的**核心**）

**已取证的事实**（⛔ 不是推断，读的是真·改前版 `4686b76:scripts/backfill_daily.py`）：

- 改前 `fetch_sina_daily` 有**四处**失败路径都 `return []`（`:54/57/61/63`）；
- 改前调用方 `:211` 是 `else:` ⇒ ⭐ **「失败返回 `[]`」与「源端明说没有返回 `[]`」
  落进同一个 `else`** ⇒ 两者**都写 `"empty"`**。

⇒ ⭐ **那 6027 行「失败」与「确无」在表内【不可区分】**，因为写它们的那版代码
**把两件相反的事合并成了同一个标记**。

⚠ 所以**两种折叠都是错的**，且**各有实测反例**：

- ⛔ 折成 `CONFIRMED_EMPTY`（「没数据」）⇒ ⭐ **实测可证伪**：6027 个里有
  **969 个在 `stock_daily` 里【有】日线数据**（同库、另一张表）⇒ 那只股票**显然有数据**
  ⇒ 对它而言「确无」是**假的**。
- ⛔ 折成 `FAILED`（「都该重试」）⇒ ⚠ 那就等于**替用户做了那个运维决定**
  （6000+ 标的的重拉），而用户明写那是**要裁的**。

⇒ ⭐ **本模块【拒绝】替它选一边**，而是把「分不出来」**做成一个可查的输出**
（本仓「第三态」：降级 + 出声 + 人工确认，⛔ 不是二选一）。

## ⭐ 一个**单向**的证据能把一部分 `LEGACY_AMBIGUOUS` 变成 `FAILED`

`bars_elsewhere=True`（同一 code 在 `stock_daily` 里有行）⇒ ⭐ **那只股票有日线数据**
⇒ 「源端明说没有」**被证伪** ⇒ 它只可能是 `FAILED`。✅

⚠⚠ **但它是【单向】的，必须照实说**：
`bars_elsewhere=False` ⇒ **什么都不能推出** —— 那只说明**我们自己还没取到**，
⛔ **不等于「世上没有」**。⇒ ⚠ 这正是本仓「代理量会**双向错**」那条的形状：
只许用它把 `AMBIGUOUS` **升**成 `FAILED`，⛔ **不许**用它把 `AMBIGUOUS` 降成 `CONFIRMED_EMPTY`。

## ⚠ 「已作废」当前**一个成员都没有**，而且**结构上到不了**

⭐ 实测（2026-09-26，只读）：进度表 **6560 行全部在宇宙内**（`market_data.db` 的
`stocks` 表有 **8617** 个 code ⇒ 它是**超集**）。
⇒ ⚠ `RETIRED` **今天不可达** —— ⛔ 它现在的地位是**为将来准备的**，
**不构成任何守卫**（本仓审计契约：某类为 0 必须写「**无对象/不适用 + 理由**」，
⛔ 不许让一个恒空的类看起来像个在工作中的闸门）。
"""
from __future__ import annotations

import re
import sqlite3

# ── 五个系统态 + 一个裁决态（⚠ 字符串就是对外契约，⛔ 别改字面值）──────
PENDING = "pending"                    # 未取
FAILED = "failed"                      # 失败
CONFIRMED_EMPTY = "confirmed_empty"     # 确无
FETCHED = "fetched"                    # 已取到
RETIRED = "retired"                    # 已作废
LEGACY_AMBIGUOUS = "legacy_ambiguous"  # ⭐ 分不出来（存量数据）

ALL_STATES = (PENDING, FAILED, CONFIRMED_EMPTY, FETCHED, RETIRED, LEGACY_AMBIGUOUS)

#: ⚠ 改前那版写进 `last_date` 的两个字面量（`4686b76` 里一处 `"empty"`、一处 `"unknown"`）。
#: ⭐ 实测真库 `_daily_backfill_progress` **恰好只有三种取值**：
#:      `'empty'`    × **6027**  ·  `'20260807'` × **532**  ·  `'20260729'` × **1**（共 6560 行）
#: ⇒ ⚠ 前两种紧凑日期是**本脚本自己**写的（`bars[-1]["date"]` 是 `YYYYMMDD` 紧凑形）。
LEGACY_EMPTY_MARKS = ("empty", "unknown", "")

#: 日期形状：ISO（`2026-09-26…`）或紧凑（`20260807`）。
#: ⚠ **必须两种都认** —— 我曾只认 ISO，实测那一列**三种格式并存** ⇒ 只认 ISO 会把
#: 「已完成」从 6560 判成 **0** = 一次全量重拉（⚠ 已撤回，见 `#127`）。
_DATE_RE = re.compile(r"^\d{4}-?\d{2}-?\d{2}")


def looks_like_date(v: str) -> bool:
    """`last_date` 是不是一个**日期**（ISO 或紧凑 `YYYYMMDD`，可带时分秒尾巴）。

    ⚠ 只判**形状**，⛔ 不判这日期合不合法 —— 那一列的历史值没那么干净，
    而本函数的用途是「**它是不是一个日期**」，⛔ 不是「它是不是一个**好**日期」。
    """
    return bool(_DATE_RE.match(str(v or "").strip()))


def classify(
    last_date,
    *,
    in_universe: bool = True,
    bars_elsewhere: bool = False,
    has_row: bool = True,
) -> str:
    """把一个进度行分到 `ALL_STATES` 里的**恰好一个**态上。

    参数
    ----
    last_date       : 进度表 `last_date` 列的值（`None` 表示空值）
    in_universe     : ⭐ 这个 code 还在 `stocks` 宇宙里吗（`False` ⇒ 已作废）
    bars_elsewhere  : ⭐ **独立**证据：同一 code 在 `stock_daily` 里**有行**吗
                      （⚠ 只有 `True` 有意义 —— 见模块 docstring 的★单向★那段）
    has_row         : 表里**有没有这一行**（`False` ⇒ 从未取过）

    ⚠ 优先序（**有意的**，且被测）：
      ① ⛔ 不在宇宙里 ⇒ `RETIRED`（压过一切 —— 它解释了「为什么没有数据」）
      ② 没有行        ⇒ `PENDING`
      ③ 是日期        ⇒ `FETCHED`
      ④ 老标记 + 有独立证据 ⇒ `FAILED`（⭐ 可证伪「确无」）
      ⑤ 老标记        ⇒ `LEGACY_AMBIGUOUS`（⚠ ⛔ 不折进任何一边）
      ⑥ 其它怪值      ⇒ `LEGACY_AMBIGUOUS`（⚠ 也是「分不出来」，⛔ 不是 `PENDING`：
                         **有行**说明**写过**东西，而「写过」≠「没取过」）
    """
    if not in_universe:
        return RETIRED
    if not has_row:
        return PENDING
    v = "" if last_date is None else str(last_date).strip()
    if looks_like_date(v):
        return FETCHED
    if v in LEGACY_EMPTY_MARKS or not v:
        return FAILED if bars_elsewhere else LEGACY_AMBIGUOUS
    return LEGACY_AMBIGUOUS


# ── 消费者：只读普查（⭐ 它也是第二步「抽样」的选样入口）────────────────
_SQL = """
SELECT p.code, p.last_date,
       EXISTS(SELECT 1 FROM stock_daily s WHERE s.code = p.code) AS bars_elsewhere
FROM _daily_backfill_progress p
"""


def census(db_path, *, universe: set | None = None) -> dict:
    """⭐ **只读**普查：把进度表每一行分到某个态，返回 `{态: 条数}`。

    ⚠ 本函数**只读**（`mode=ro`），⛔ 不写、不建表、不建索引。
    ⚠ `universe=None` 表示**没给宇宙** ⇒ ⭐ 那就**判不了**「已作废」，
    此时 `in_universe` 一律按 `True` 传 —— ⚠ 但**返回值里会显式带上
    `"__universe_provided__": False`**，⛔ 不让「没查」与「查了、是 0」看起来一样
    （本仓：静默失败与正常不可区分 = 最坏的一种）。
    """
    out = {s: 0 for s in ALL_STATES}
    out["__universe_provided__"] = universe is not None
    out["__total__"] = 0
    c = sqlite3.connect("file:%s?mode=ro" % str(db_path).replace("\\", "/"), uri=True)
    try:
        for code, last_date, bars_elsewhere in c.execute(_SQL):
            st = classify(
                last_date,
                in_universe=(universe is None or code in universe),
                bars_elsewhere=bool(bars_elsewhere),
            )
            out[st] += 1
            out["__total__"] += 1
    except sqlite3.OperationalError:
        # ⚠ 表不存在 ⇒ 返回**全 0 且 total=0**，由调用方看 `__total__` 区分
        #   （⛔ 不抛异常 —— 普查工具不该成为新的故障点）
        pass
    finally:
        c.close()
    return out
