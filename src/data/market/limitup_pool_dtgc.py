# -*- coding: utf-8 -*-
"""mairui(麦蕊智数)`hslt/dtgc` **跌停池**采集 → `limitup_pool_dtgc` 表。

## 为什么接它（2026-09-19 立项，用户 2026-10-01 授权）

它带的 `zj` = **跌停封单资金**，⭐ **全项目没有第二个源**（东财 / THS / tushare 都没有跌停封单额）
⇒ 它把研究项 **B6「恐慌反弹（买恐慌 > 空亢奋）」** 从「跌停 z>2」这个**价格**代理
升级为「**跌停封单厚度**」这个可条件化的**独立**变量（现有口径完全没有这一维）。
⇒ 出处：`docs/evidence-20260919-capped-sources.md` §1.2 / §8 的 `P-b`。
⚠ 配额已付但未用：mairui 免费档 500 次/天，此前只用了 `ztgc` 一个端点。

## 口径

- 端点 `https://api.mairuiapi.com/hslt/dtgc/{yyyy-MM-dd}/{lic}`，返回 **JSON 数组**（直接 list）。
- 历史自 **2020-01-02** 起（与 `ztgc` 同族桶深）；全量回补 ≈ **3.3 天配额**
  （⚠ 2026-10-01 实测 `index_daily` 计 1,636 个交易日 ⇒ 3.3 = 1636/500；⭐ 这个数**会随日历增长**,
  要现值就现跑: `SELECT COUNT(DISTINCT date) FROM index_daily WHERE date>='2020-01-01'`）。
- ⭐ **字段（2026-10-01 本窗口 `--probe` 一手实测，`2026-09-30` n=9）**：
  `dm mc p zf cje lt zsz pe hs lbc lbt zj fba zbc` + ⭐ **`hy`(行业)**。
  ⚠ 09-19 的探针记录**漏了 `hy`**（是 `[核对] 未登记的键=['hy']` 那行把它抓出来的）⇒
  本表的 `hy` 列是**实测新增**，⛔ 不是从兄弟表抄的。
  ⚠ `zj/cje/lt/zsz` 单位是**元**（mairui 端点单位**不统一**，改单位前先做恒等式验）。
  ⚠ `zf` 一手实测为**负值**（`-10.04`，跌停池的应有符号）⇒ ⛔ 别当涨幅用。
- ⚠ **`dm` 源端会带 `sh/sz` 前缀**（一手实测：库里兄弟表 2020-2024 的行全是 8 位带前缀，
  而 2026-09-30 的实测样本已是 6 位）⇒ 本采集器**落库前一律归一**成 6 位
  （`stock_daily.code` 的格式），见 `mairui_pool_common.normalize_dm`。⛔ 不归一就会 join 不上，且**静默**。
- ⚠ **两条已知的源端异常**（照抄 09-19 取证，本窗口未复核）：
  ① **2020-01-02 `zj`=297.8 亿**（`zj/lt`=8.78 = 878% 流通市值, 物理不可能）—— 抽样看是**孤例**,
     但**未逐日普查** ⇒ ⭐ **使用前先过滤 `zj/lt > 1`**（本表只如实存, 不在采集侧删数）。
  ② **`fba` 语义未定**（`fba/zj` 与 `fba/lt` 都不恒定 ⇒ 不能当「封板额」）⇒ ⛔ **不得进因子**。
- 反爬：**每日配额型**（500/天, 跨进程共享; 429 无 `Retry-After` = 当日封死）⇒ 1 req/s 节流 +
  非 404 的 HTTP 错**即停** + 幂等续跑；⛔ **不做指数退避**（对配额型封禁无用）。详见引擎 docstring。

## 用法

    python -m src.data.market.limitup_pool_dtgc --dry-run --days 30   # 只出计划(⛔ 不发请求/不写库)
    python -m src.data.market.limitup_pool_dtgc --probe               # 1 次请求探形状(⛔ 不写库)
    python -m src.data.market.limitup_pool_dtgc --limit 400           # 真回补(幂等续跑)

⚠ 与 `zbgc` 采集器**共享** 500 次/天 的池子 ⇒ 两个都跑时合计别超额度（引擎会按当日账本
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
CREATE TABLE IF NOT EXISTS limitup_pool_dtgc (
    trade_date   TEXT NOT NULL,      -- 交易日 'YYYY-MM-DD'
    dm           TEXT NOT NULL,      -- 股票代码(已归一: 无 sh/sz 前缀的 6 位)
    mc           TEXT,               -- 名称
    p            REAL,               -- 现价
    zf           REAL,               -- 跌幅%(⭐ 一手实测 2026-09-30 为负 -10.04 ⇒ ⛔ 别当涨幅用)
    cje          REAL,               -- 成交额(元)
    lt           REAL,               -- 流通市值(元)
    zsz          REAL,               -- 总市值(元)
    pe           REAL,               -- 市盈率(源端口径未核; 实测有负值)
    hs           REAL,               -- 换手%
    lbc          INTEGER,            -- 连板数(跌停侧 = 连续跌停数; 语义照源端原样)
    lbt          TEXT,               -- 最后封板时间 'HHMMSS'(已归一, 源端跨年变过格式)
    zj           REAL,               -- 跌停封单资金(元) ← 关键维度(B6); ⚠ 用时过滤 zj/lt>1
    fba          REAL,               -- ⚠ 语义未定(09-19 记录) ⇒ 不得进因子
    zbc          INTEGER,            -- 炸板次数
    hy           TEXT,               -- 行业(⭐ 2026-10-01 探针实测新增: 09-19 记录漏了它)
    collected_at TEXT,
    PRIMARY KEY (trade_date, dm)
)
"""

SPEC = _c.PoolSpec(
    pool="dtgc",
    table="limitup_pool_dtgc",
    label="跌停池",
    ddl=_DDL,
    serves="B6 恐慌反弹(跌停封单厚度 zj) / B21 反向规避的跌停侧",
    fields=(
        ("dm", "text"), ("mc", "text"), ("p", "float"), ("zf", "float"),
        ("cje", "float"), ("lt", "float"), ("zsz", "float"), ("pe", "float"),
        ("hs", "float"), ("lbc", "int"), ("lbt", "time"), ("zj", "float"),
        ("fba", "float"), ("zbc", "int"), ("hy", "text"),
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
