# -*- coding: utf-8 -*-
"""mairui(麦蕊智数)`hslt/zbgc` **炸板池**采集 → `limitup_pool_zbgc` 表。

## 为什么接它（2026-09-19 立项，用户 2026-10-01 授权）

⭐ 它与 `ztgc` 的 `zbc>0` 行**互斥、不冗余**（09-19 取证逐字）：
`ztgc` 收的是「**收盘封住**」的票（其中 `zbc>0` = 中途打开过又封回）；
`zbgc` 收的是「**打开且收盘没封回**」的票 ⇒ 两者合起来才是**完整的 6 年炸板宇宙**。
⇒ 服务研究项 **C7「炸板次数 break_count 样本墙」**（原判「不能回测 6 年」的原因就是
东财 `limitup_pool_daily` 只留约 1 个月, 实测 20 个交易日）与
**B21「炸板 +0.39% / 连板炸板 +1.54%（断板反包=抄底）」**（该结论目前只有约 1 个月样本）。
⇒ 出处：`docs/evidence-20260919-capped-sources.md` §1.3 / §8 的 `P-b`。

## 口径

- 端点 `https://api.mairuiapi.com/hslt/zbgc/{yyyy-MM-dd}/{lic}`，返回 **JSON 数组**（直接 list）。
- 历史自 **2020-01-02** 起（实测该日 n=22；另测 2020-06-02 n=29 · 2023-01-04 n=18 · 2026-09-16 n=11）；
  全量回补 ≈ **3.3 天配额**（⚠ 2026-10-01 实测 1,636 个交易日 ⇒ 3.3 = 1636/500；⭐ 该数会随日历增长）。
- 字段（09-19 探针记录）：`dm mc p ztp zf cje lt zsz hs zs tj fbt zbc`
  —— ⚠ **无 `zj`**（炸板池不给封单资金）。
- ⭐⭐ **字段表已于 2026-10-01 用 `--probe` 复核（一手）**：源端实际 15 个键 ——
  `cje dm fbt hs hy lt mc p tj zbc zdf zf zs zsz ztp`
  ⇒ ⭐ 结论两条：① **已登记列一个不缺**（`[核对] 期望列整列未出现=[]`）；
  ② **多出两个未登记的键**：`hy`(行业) 与 `zdf`(涨跌幅)。
  ⇒ 处置：**`hy` 已补进本表**（⭐ 它不可从已落数据重建、且 `dtgc` 早就在存 `hy` ⇒ 该补）；
  ⚠ `zdf` **有意不补** —— 同一 payload 里 `zf` 就是当日涨跌幅（二者实测都 ≈5.58%），
  且 `stock_daily`/`qd` 另可算 ⇒ ⭐ 按「可无损推导的列可丢」丢弃 ✓
  ⇒ ⭐ 这两句就是「字段表会腐烂」的现场：**抄来的清单漏了 2 个键，而只有真探针能发现** ✓
- ⚠ **`ztp`(涨停价) / `zs` 两个字段的语义本窗口未核** ⇒ `zs` 在表注释里标了「语义未定, 不得进因子」。
- ⚠ **`dm` 源端会带 `sh/sz` 前缀**（一手实测见 `mairui_pool_common.normalize_dm` 的注释）
  ⇒ 落库前一律归一成 6 位。
- 反爬：**每日配额型**（500/天, 跨进程共享; 429 无 `Retry-After` = 当日封死）⇒ 1 req/s 节流 +
  非 404 的 HTTP 错**即停** + 幂等续跑；⛔ **不做指数退避**（对配额型封禁无用）。详见引擎 docstring。

## 用法

    python -m src.data.market.limitup_pool_zbgc --dry-run --days 30   # 只出计划(⛔ 不发请求/不写库)
    python -m src.data.market.limitup_pool_zbgc --probe               # 1 次请求探形状(⛔ 不写库)
    python -m src.data.market.limitup_pool_zbgc --limit 400           # 真回补(幂等续跑)

⚠ 与 `dtgc` 采集器**共享** 500 次/天 的池子 ⇒ 两个都跑时合计别超额度（引擎会按当日账本
自动把每批截到剩余额度, 但仍以 429 即停兜底）。

观察层 record-only, 不写账本/不 place_order(⛔ 与交易路径无任何耦合)。
⛔ 本次**未接线** `scheduler.py` / `web_server.py`（Lead 复核后再挂）。
"""

from __future__ import annotations

import os
import sys

# ⚠ 先修 sys.path 再 import `src.*`：本模块既要能被 `-m` 拉起, 也要能**直接当脚本跑**
#   （`limit_board_ladder.py:44` 同款手法; 本仓踩过「脚本目录下 `No module named 'src'`」）。
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from src.data.market import mairui_pool_common as _c  # noqa: E402

_DDL = """
CREATE TABLE IF NOT EXISTS limitup_pool_zbgc (
    trade_date   TEXT NOT NULL,      -- 交易日 'YYYY-MM-DD'
    dm           TEXT NOT NULL,      -- 股票代码(已归一: 无 sh/sz 前缀的 6 位)
    mc           TEXT,               -- 名称
    p            REAL,               -- 现价
    ztp          REAL,               -- 涨停价(⚠ 字段名来自 09-19 记录, 本窗口未复核)
    zf           REAL,               -- 涨跌幅%(源端符号/口径未核 ⇒ 原样存)
    cje          REAL,               -- 成交额(元)
    lt           REAL,               -- 流通市值(元)
    zsz          REAL,               -- 总市值(元)
    hs           REAL,               -- 换手%
    zs           REAL,               -- ⚠ 语义未定(09-19 记录) ⇒ 不得进因子
    tj           TEXT,               -- 连板统计 '3/3'
    fbt          TEXT,               -- 首次封板时间 'HHMMSS'(已归一, 源端跨年变过格式)
    zbc          INTEGER,            -- 炸板次数
    hy           TEXT,               -- 行业(⭐ 2026-10-01 由 --probe 实测新增: 源端确有 hy)
    collected_at TEXT,
    PRIMARY KEY (trade_date, dm)
)
"""

SPEC = _c.PoolSpec(
    pool="zbgc",
    table="limitup_pool_zbgc",
    label="炸板池",
    ddl=_DDL,
    serves="C7 炸板样本墙(与 ztgc 的 zbc>0 互斥) / B21 炸板与断板反包",
    fields=(
        ("dm", "text"), ("mc", "text"), ("p", "float"), ("ztp", "float"),
        ("zf", "float"), ("cje", "float"), ("lt", "float"), ("zsz", "float"),
        ("hs", "float"), ("zs", "float"), ("tj", "text"), ("fbt", "time"),
        ("zbc", "int"), ("hy", "text"),
    ),
)


def update(**kw) -> dict:
    """回补(见引擎 `update`)。`dry_run=True` ⇒ ⛔ 不发请求/不写库/不记配额/不拿锁。"""
    return _c.update(SPEC, **kw)


def probe(date: str | None = None) -> dict:
    """1 次请求探形状(⛔ 不写库)。"""
    return _c.probe(SPEC, date)


def main(argv=None) -> int:
    return _c.main(SPEC, argv)


if __name__ == "__main__":
    sys.exit(main())
