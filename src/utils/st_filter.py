# -*- coding: utf-8 -*-
"""ST 判定的**单一事实源**（总账 `#201` 的落点）。

## 为什么有这一个模块
`stocks` 表上那个 ST 列**从不填充**（实测 8629 行：`=0` 7713 / `NULL` 916 / `>=1` **0** 行，
`COUNT(DISTINCT)=1`，`MAX=0`）⇒ 拿它判「排除 ST」**一次都没生效过**。

⚠ 更贵的副作用：`那个列 = 0` 在 SQL 里**会剔掉 NULL 行**（`NULL = 0` 非真）⇒
现过滤器把 916 行 NULL 顺手排掉了，其中只有 **3** 行真的过得了选池的其它条件。

⇒ ⭐ 全仓一律用**名字前缀**判 ST（这正是 `attribution.py` / `dividend_lowvol_selector.py`
早就各自写过一遍的那个写法；本模块把那份重复收成一处）。

## 口径（⛔ 别各写各的）
`*ST` / `ST` / `SST` / `S*ST` 四个**前缀**。⚠ 不是 `name LIKE '%ST%'`（那是另一套口径，实测 324 行，
含 6 行「ST 出现在名字中间」的）—— 本仓 `factor_backtester` 原先用宽版，已随本模块统一。

⚠ 实测两臂差异（`docs/audit-20261007/slice2-recon-20261008.md` §3）：
选池宇宙 `3890 -> 3814`（−79 只 ST 名 +3 只 NULL 非 ST 名）；活跃池 top60 只差 **1** 只。

## ⭐ 时点维度 `as_of` 与 `limited_pit`（2026-10-09，用户逐字裁「#201 as_of+limited_pit 做」）
⚠ **名字前缀判的是【现在】。** 拿它倒推历史 ⇒ **前视 + 幸存者偏差**（ST 是**时间区间**属性：
会摘帽、会退市、代码可能复用）。⭐ 所以时点判定必须能返回「**判不了**」这个第三态。

```python
is_st_name(name)                  # 现行：无 as_of 维度（= 判「现在」），⇒ True/False
is_st_by_name(name, as_of=None)   # 时点：⇒ True / False / UNKNOWN
is_st(symbol,  as_of=None)        # 时点 + 查当前名字快照 ⇒ True / False / UNKNOWN
```

⭐ **`UNKNOWN` 是 `None`，⛔ 不是 `False`** —— `False` 的意思是「**判过了，它不是 ST**」，
两者语义相反；混用 = 把「不知道」静默改写成「不是」。调用方拿到 `UNKNOWN` **必须显式选**：
排除 / 保留 / 或**标 `LIMITED_PIT`**。

⚠ **本模块没有历史 ST 源**（仓里也没有 ⇒ `#112`）。所以 `as_of < 今天` 一律 `UNKNOWN`，
⛔ 不猜。回测若仍用当前前缀 ⇒ **结果必须带 `LIMITED_PIT` 标记**（`factor_backtester._finalize`
已接线），⛔ 不得声称「历史 ST 准确」—— 这是顾问 2026-09-28 给的正解形状。
"""
from __future__ import annotations

from datetime import date as _date
from datetime import datetime as _datetime

# ⚠ 前缀元组：⭐ 顺序无关，`startswith` 收 tuple 即可
ST_PREFIXES: tuple[str, ...] = ("*ST", "ST", "SST", "S*ST")

# ⭐ 「判不了」的显式哨兵。⛔ 不许写成 `False`（见模块头：两者语义相反）
UNKNOWN: None = None

# ⭐ 回测结果上的标记键与说明（单一事实源；⛔ 别在消费方再写一份字面量）
LIMITED_PIT = "limited_pit"
LIMITED_PIT_NOTE = (
    "ST 判定用【当前】名字前缀（st_filter.is_st_name）倒推历史 ⇒ 前视/幸存者偏差 ⇒ "
    "本结果仅为 limited_pit，⛔ 不得声称历史 ST 准确。历史 ST 真值源见总账 #112。"
)

# ⚠ 只用于 `is_st()` 的当前名字快照查询（⛔ 不在 import 期连库）
STOCKS_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def is_st_name(name: str | None) -> bool:
    """**现行** ST 判定（Python 侧，无时点维度 = 判「现在」）。`None`/空串 ⇒ `False`。

    ⚠ 判**历史**时点 ⛔ 别用它 —— 用 `is_st_by_name(name, as_of=...)`（它会给 `UNKNOWN`）。
    """
    if not name:
        return False
    return name.startswith(ST_PREFIXES)


def _as_date(x) -> _date | None:
    """`date` / `datetime` / `'YYYY-MM-DD'` / `'YYYY-MM-DD HH:MM[:SS]'` ⇒ `date`；⛔ 其余 ⇒ `None`。"""
    if x is None:
        return None
    if isinstance(x, _datetime):
        return x.date()
    if isinstance(x, _date):
        return x
    if isinstance(x, str):
        s = x.strip()
        if not s:
            return None
        try:
            return _date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def is_st_by_name(name: str | None, as_of=None, *, today: _date | None = None) -> bool | None:
    """**时点** ST 判定（纯函数）。⇒ `True` / `False` / `UNKNOWN`。

    · `as_of` 为 `None` 或 **>= 今天** ⇒ 当前名字快照**就是**该时点的值 ⇒ 走 `is_st_name` ⇒ `bool`
    · `as_of` **< 今天** ⇒ ⛔ 仓里没有历史 ST 名单（`#112`）⇒ **`UNKNOWN`**（⛔ 不猜）
    · `as_of` 是个**解析不了**的串 ⇒ `UNKNOWN`（⚠ 判不了 ≠ 不是）
    """
    d = _as_date(as_of)
    if as_of is not None and d is None:
        return UNKNOWN                      # 解析不了 ⇒ 判不了
    ref = today or _date.today()
    if d is not None and d < ref:
        return UNKNOWN                      # 历史时点，无源
    return is_st_name(name)


def is_st(symbol: str, as_of=None, *, name: str | None = None,
          db_path: str | None = None, today: _date | None = None) -> bool | None:
    """顾问给的形状 `is_st(symbol, as_of)`：取**当前**名字快照后做时点判定。

    `name` 可显式传入（调用方常已持有 ⇒ 免一次查询）；不给则查 `stocks` 表。
    ⚠ 查询失败 / 查不到该 code ⇒ `UNKNOWN`（⛔ 不返回 `False`：那是把「不知道」写成「不是」）。
    """
    if name is None:
        import sqlite3
        try:
            conn = sqlite3.connect("file:%s?mode=ro" % (db_path or STOCKS_DB), uri=True)
            try:
                row = conn.execute(
                    "SELECT name FROM stocks WHERE code=?", (str(symbol),)).fetchone()
            finally:
                conn.close()
        except Exception:
            return UNKNOWN
        if row is None:
            return UNKNOWN
        name = row[0]
    return is_st_by_name(name, as_of, today=today)


# ⭐ SQL 侧的同一口径（表别名固定用 `s`，与全仓 `JOIN stocks s` 一致）
# ⚠ 用法：`... WHERE sd.date=? AND " + SQL_NOT_ST_NAME + " AND ..."`
SQL_NOT_ST_NAME = (
    "NOT (s.name LIKE 'ST%' OR s.name LIKE '*ST%' OR s.name LIKE 'SST%'"
    " OR s.name LIKE 'S*ST%')"
)
