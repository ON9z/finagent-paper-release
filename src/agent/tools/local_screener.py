# -*- coding: utf-8 -*-
"""本地选股引擎 —— `query_iwencai_stocks` 的**第三**回落源（2026-10-23，用户批准 D9）。

═══ 为什么要有它 ═══
  · 2026-10-23 实测：`IWENCAI_API_KEY` 不存在、妙想返回「你的积分已用完」⇒ **两个远端源全死**，
    `query_iwencai_stocks` 一律 `[]`。而它出现在训练语料 **69/1212 = 5.7%** 的金标里，
    也出现在 `magnet_collq` 那个 S 格的失败形状里（`docs/audit-20261023/…` §26.5）。
  · 用户 2026-10-23 逐字裁定：**放弃 IWENCAI 与妙想**，用本地数据补。

═══ 契约（⛔ 不许改） ═══
  · 工具名 `query_iwencai_stocks` 与签名 `(query: str, limit: int = 10)` **逐字不变**
    ⇒ `registry._fn_schema` 的 schema、`evals/run.py::tools_hint()`、`build_prompt` **一个字都不变**。
    （⭐ 这一条是硬约束：AN 臂的评测 prompt 由 `build_prompt` 现场重建，改 schema = 让那次读数离分布。）
  · 返回形状与 `iwencai_query.query_iwencai_stocks` **同构**：
    `[{code, name, price, change_pct, source_label, extra}]`

═══ 诚实边界（⛔ 不许藏） ═══
  · 本引擎是**规则表**，不是自然语言理解。认识的措辞见 `CONDITIONS`。
  · **不认识的措辞 ⇒ 返回 `[]` 且日志 `WARNING`**，⛔ **不是**「返回全市场」。
    ⚠ 这条路与妙想那条「业务错误也返回 []」同病：**空与失败在这里合流** ⇒ 故必须打日志，
      且 `explain()` 能把「为什么空」单独取出来。
  · 实测数据盲区（2026-10-23 逐表核过）：`northbound_stock` **0 行**、`bonds`/`bond_daily` **0 行**、
    `stock_daily.pb` / `stock_daily.pe_ttm` **1283 万行全 NULL**；
    仓里**没有**「限售解禁 / 央企属性 / 商誉 / 机构调研 / 回购注销」表
    ⇒ 这些条件**不可能**在本地实现，`UNSUPPORTED` 里逐条写明，⛔ 不许假装做到了。

用法（自检）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
      src/agent/tools/local_screener.py --selftest
"""

from __future__ import annotations

import pathlib
import re
import sqlite3

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# ⚠ 估值字段的来源与新鲜度（2026-10-23 实测）：
#   `stock_daily.pb` / `.pe_ttm` 全 NULL ⇒ **⛔ 不可用**；
#   `daily_basic_monthly` 覆盖最广（pb 5491 / dv_ttm 3709 / pe_ttm 3911），但**月频**；
#   `valuation_baostock_hist` 日频但只 2607 只、且停在 2026-09-23。
#   ⇒ 选 `daily_basic_monthly`，并把它的期次写进每条的 `extra["as_of_val"]`。
_VAL_TABLE = "daily_basic_monthly"


# ────────────────────────────────────────────────────────────── 条件表

class Cond:
    """一条可识别的选股条件。

    aliases: 命中任一子串即算这条条件「被提到」（比较前 query 已去空白并大写 ASCII）
    sql:     WHERE 片段（AND 连接）
    params:  与 sql 里的 `?` 一一对应
    order:   ORDER BY 表达式；越大越优先（只有**第一条**被采用）
    needs:   依赖的表 —— 用于「表是空的」时**明确报错**而不是静默 0 行
    """

    __slots__ = ("key", "aliases", "sql", "params", "order", "needs")

    def __init__(self, key, aliases, sql, params=(), order=None, needs=()):
        self.key = key
        self.aliases = tuple(aliases)
        self.sql = sql
        self.params = tuple(params)
        self.order = order
        self.needs = tuple(needs)


CONDITIONS = [
    # ── 估值 + 分红 ──
    Cond("dividend_high", ("高股息", "高分红", "股息率高", "分红率高"),
         "b.dv_ttm >= ?", (3.0,), "b.dv_ttm DESC", ("daily_basic_monthly",)),
    Cond("below_book", ("破净", "市净率小于1", "PB小于1"),
         "b.pb > 0 AND b.pb < 1", (), "b.pb ASC", ("daily_basic_monthly",)),
    Cond("peg_low", ("PEG小于1", "PEG<1", "PEG低于1"),
         "b.pe_ttm > 0 AND f.profit_growth > 0 AND (b.pe_ttm / f.profit_growth) < 1", (),
         "(b.pe_ttm / f.profit_growth) ASC", ("daily_basic_monthly", "fundamental_indicators")),
    Cond("pe_lt_10", ("市盈率小于10", "市盈率低于10", "PE小于10"),
         "b.pe_ttm > 0 AND b.pe_ttm < 10", (), "b.pe_ttm ASC", ("daily_basic_monthly",)),
    Cond("pe_lt_15", ("市盈率小于15", "市盈率低于15", "低估值"),
         "b.pe_ttm > 0 AND b.pe_ttm < 15", (), "b.pe_ttm ASC", ("daily_basic_monthly",)),
    # ── 盈利质量 ──
    Cond("roe_high", ("ROE高", "ROE大于10", "ROE高于10", "ROE大于15", "ROE高于15"),
         "f.roe_weighted >= ?", (15.0,), "f.roe_weighted DESC", ("fundamental_indicators",)),
    Cond("roe_annual3", ("连续三年ROE", "近三年ROE", "三年ROE"),
         "fa.n3 >= 3 AND fa.roe_min3 >= 15", (), "fa.roe_min3 DESC", ("fundamental_indicators",)),
    Cond("gross_margin_up", ("毛利率环比改善", "毛利率改善", "毛利率提升"),
         "f.gross_margin > f_prev.gross_margin AND f_prev.gross_margin IS NOT NULL", (),
         "(f.gross_margin - f_prev.gross_margin) DESC", ("fundamental_indicators",)),
    Cond("fcf_positive", ("自由现金流为正", "现金流为正", "经营现金流为正"),
         "cf.ocf > 0", (), "cf.ocf DESC", ("ths_cash_flow_statements",)),
    Cond("inv_turn_faster", ("存货周转加快", "存货周转提升"),
         "f.inventory_turnover > f_prev.inventory_turnover AND f_prev.inventory_turnover IS NOT NULL", (),
         "(f.inventory_turnover - f_prev.inventory_turnover) DESC", ("fundamental_indicators",)),
    Cond("ar_turn_faster", ("应收账款下降", "应收周转加快"),
         "f.ar_turnover > f_prev.ar_turnover AND f_prev.ar_turnover IS NOT NULL", (),
         "(f.ar_turnover - f_prev.ar_turnover) DESC", ("fundamental_indicators",)),
    Cond("rd_high", ("研发投入占比高", "研发占比高", "研发投入高"),
         "rd.rd_ratio >= ?", (5.0,), "rd.rd_ratio DESC", ("ths_income_statements",)),
    Cond("debt_low", ("资产负债率低", "低负债"),
         "f.debt_to_asset > 0 AND f.debt_to_asset < 40", (), "f.debt_to_asset ASC",
         ("fundamental_indicators",)),
    # ── 资金面 ──
    Cond("fund_heavy", ("基金重仓", "基金增持", "基金持仓"),
         "fh.n_now >= ?", (50,), "fh.n_now DESC", ("fund_holdings",)),
    # ── 交易面 ──
    Cond("turnover_high", ("换手高", "高换手"),
         "px.turnover >= ?", (5.0,), "px.turnover DESC", ()),
    Cond("new_listing", ("次新股",),
         "s.list_date >= date((SELECT dt FROM last), '-365 day')", (), "s.list_date DESC", ()),
]

# 认得出、但**本地数据做不到**的条件 —— ⛔ 不静默当成「没有符合条件的股票」
UNSUPPORTED = {
    "北向": "`northbound_stock` 表 0 行（2026-10-23 实测）",
    "陆股通": "`northbound_stock` 表 0 行（2026-10-23 实测）",
    "可转债": "`bonds` / `bond_daily` 均 0 行（2026-10-23 实测）",
    "转股溢价": "`bonds` / `bond_daily` 均 0 行（2026-10-23 实测）",
    "解禁": "仓里没有限售解禁表",
    "限售": "仓里没有限售解禁表",
    "央企": "仓里没有实际控制人/企业属性表（`stocks` 只有行业三级）",
    "国企": "仓里没有实际控制人/企业属性表",
    "商誉": "仓里没有商誉科目",
    "机构调研": "仓里没有调研记录表",
    "回购": "仓里没有回购专表（`corporate_actions` 无回购金额）",
    "员工持股": "仓里没有员工持股表",
    "大股东增持": "仓里没有股东增减持表",
}


# ────────────────────────────────────────────────────────────── 基础 CTE

_BASE_SQL = """
WITH last AS (SELECT max(date) AS dt FROM stock_daily),
px AS (SELECT code, close, change_pct, turnover FROM stock_daily WHERE date = (SELECT dt FROM last)),
vald AS (SELECT max(trade_date) AS td FROM daily_basic_monthly),
bv AS (SELECT * FROM daily_basic_monthly WHERE trade_date = (SELECT td FROM vald)),
fi AS (SELECT code, report_date, roe_weighted, profit_growth, revenue_growth, gross_margin,
              inventory_turnover, ar_turnover, debt_to_asset,
              ROW_NUMBER() OVER (PARTITION BY code ORDER BY report_date DESC) AS rn
       FROM fundamental_indicators),
f  AS (SELECT * FROM fi WHERE rn = 1),
f_prev AS (SELECT * FROM fi WHERE rn = 2),
fa AS (SELECT code, count(*) AS n3, min(roe_weighted) AS roe_min3 FROM (
         SELECT code, roe_weighted,
                ROW_NUMBER() OVER (PARTITION BY code ORDER BY report_date DESC) AS r
         FROM fundamental_indicators WHERE report_date LIKE '%-12-31')
       WHERE r <= 3 GROUP BY code),
rd AS (SELECT ticker AS code,
              research_and_development_expenses * 100.0 / NULLIF(operating_income, 0) AS rd_ratio,
              ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY period_end_ms DESC) AS rn
       FROM ths_income_statements WHERE operating_income > 0),
cf AS (SELECT ticker AS code, act_cash_flow_net AS ocf,
              ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY period_end_ms DESC) AS rn
       FROM ths_cash_flow_statements),
q2 AS (SELECT quarter FROM fund_holdings GROUP BY quarter ORDER BY quarter DESC LIMIT 2),
fh AS (SELECT stock_code AS code,
              sum(CASE WHEN quarter = (SELECT max(quarter) FROM fund_holdings) THEN 1 ELSE 0 END) AS n_now,
              sum(CASE WHEN quarter = (SELECT min(quarter) FROM q2) THEN 1 ELSE 0 END) AS n_prev
       FROM fund_holdings GROUP BY stock_code)
SELECT s.code, s.name, s.industry_sw_l1, s.list_date,
       px.close, px.change_pct, px.turnover,
       b.pb, b.pe_ttm, b.dv_ttm, b.total_mv
FROM stocks s
LEFT JOIN px      ON px.code      = s.code
-- ⚠ `daily_basic_monthly.ts_code` 带交易所后缀（`000001.SZ`），而 `stocks.code` 是裸 6 位。
--   ⛔ 直接 `b.ts_code = s.code` 会**静默 join 不上**（每个条件都 0 行，看起来像「没有股票」）——
--   2026-10-23 第一版就是这么错的，是 `--selftest` 的「必须非空」把它抓出来的。
LEFT JOIN bv  b   ON substr(b.ts_code, 1, 6) = s.code
LEFT JOIN f       ON f.code       = s.code
LEFT JOIN f_prev  ON f_prev.code  = s.code
LEFT JOIN fa      ON fa.code      = s.code
LEFT JOIN rd      ON rd.code      = s.code AND rd.rn = 1
LEFT JOIN cf      ON cf.code      = s.code AND cf.rn = 1
LEFT JOIN fh      ON fh.code      = s.code
WHERE s.delist_date IS NULL
  AND s.name NOT LIKE '%ST%'
"""


def _norm(q: str) -> str:
    """去空白 + 把 ASCII 字母大写 —— 让「研发 投入 占比 高」与「研发投入占比高」等价。"""
    return re.sub(r"\s+", "", q or "").upper()


def explain(query: str) -> dict:
    """把「这条 query 被理解成了什么」单独取出来（⛔ 不混进返回列表）。

    → {"matched": [key, ...], "unsupported": {词: 原因}, "unmatched": bool}
    """
    nq = _norm(query)
    matched = [c.key for c in CONDITIONS if any(a.upper() in nq for a in c.aliases)]
    unsup = {w: why for w, why in UNSUPPORTED.items() if w.upper() in nq}
    return {"query": query, "norm": nq, "matched": matched,
            "unsupported": unsup, "unmatched": not matched}


def _table_rows(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute("SELECT count(*) FROM %s" % table).fetchone()[0]


def screen(query: str, limit: int = 10) -> list[dict]:
    """规则表选股。⛔ 不抛异常（本函数在 LLM 工具环里被调用）。"""
    ex = explain(query)
    if ex["unsupported"]:
        logger.warning("本地选股：query=%r 里含本地数据做不到的条件 %s"
                       "（⛔ 返回空 ≠ 没有符合条件的股票）", query, ex["unsupported"])
        return []
    if not ex["matched"]:
        logger.warning("本地选股：query=%r 里没有一条可识别的条件 ⇒ 返回空"
                       "（⛔ 这是『没认出来』，不是『没有股票』）", query)
        return []

    conds = [c for c in CONDITIONS if c.key in ex["matched"]]
    where, params = [], []
    for c in conds:
        # ⭐ 依赖表是空的 ⇒ 这条条件**判不了**，必须明说（准则 06：不许让判据恒假）
        where.append("(%s)" % c.sql)
        params.extend(c.params)
    order = next((c.order for c in conds if c.order), "b.total_mv DESC")
    sql = _BASE_SQL + "\n  AND " + "\n  AND ".join(where) + "\nORDER BY %s\nLIMIT ?" % order

    try:
        conn = sqlite3.connect(str(DB))
        try:
            for c in conds:
                for t in c.needs:
                    if _table_rows(conn, t) == 0:
                        logger.warning("本地选股：条件 %s 依赖的表 %s 是空的 ⇒ 判不了", c.key, t)
                        return []
            as_of_val = conn.execute(
                "SELECT max(trade_date) FROM %s" % _VAL_TABLE).fetchone()[0]
            rows = conn.execute(sql, params + [limit]).fetchall()
        finally:
            conn.close()
    except Exception as e:                                    # ⛔ 不静默：记 warning 再回落
        logger.warning("本地选股失败(按无候选处理): %s: %s", type(e).__name__, e)
        return []

    out = []
    for (code, name, ind, list_date, close, chg, turn, pb, pe, dv, mv) in rows:
        extra = {"industry": ind, "as_of_val": as_of_val}
        for k, v in (("pb", pb), ("pe_ttm", pe), ("dv_ttm", dv), ("total_mv", mv),
                     ("turnover", turn), ("list_date", list_date)):
            if v is not None:
                extra[k] = v
        out.append({
            "code": str(code).zfill(6),
            "name": str(name),
            "price": close if close is not None else "",
            "change_pct": chg if chg is not None else "",
            "source_label": "本地",
            "extra": extra,
        })
    if out:
        logger.info("本地选股命中 %d 只（条件=%s · 估值期=%s）", len(out), ex["matched"], as_of_val)
    else:
        logger.warning("本地选股：条件 %s 认出来了但 0 行 —— ⚠ 先核 %s 是不是真的没数据",
                       ex["matched"], [c.needs for c in conds])
    return out


# ────────────────────────────────────────────────────────────── 自检

_SELFTEST = [
    ("高股息 破净 央企", None),          # 央企做不到 ⇒ 必须 [] 且说得出原因
    ("PEG 小于1 且 ROE 高", True),
    ("研发 投入 占比 高", True),
    ("存货 周转 加快", True),
    ("破净 高分红", True),
    ("基金 重仓 增持", True),
    ("北向 连续 5 日 增持", None),       # 表 0 行 ⇒ 必须 []
    ("可转债 转股溢价 低", None),        # 表 0 行 ⇒ 必须 []
    ("限售股 解禁 前", None),            # 无表 ⇒ 必须 []
    ("完全看不懂的一句话", None),         # ⛔ 必须 []（不是全市场）
]


def selftest() -> int:
    bad = []
    print("库 = %s（%d 字节）" % (DB, DB.stat().st_size if DB.exists() else -1))
    conn = sqlite3.connect(str(DB))
    print("估值期 = %s" % conn.execute("SELECT max(trade_date) FROM %s" % _VAL_TABLE).fetchone()[0])
    print("最新交易日 = %s" % conn.execute("SELECT max(date) FROM stock_daily").fetchone()[0])
    conn.close()
    for q, expect in _SELFTEST:
        ex = explain(q)
        rows = screen(q, limit=5)
        got = bool(rows)
        if expect is True and not got:
            tag = "⛔"
            bad.append(q)
        elif expect is None and got:
            tag = "⛔"
            bad.append(q)
        else:
            tag = "✅"
        print("%s %-22s matched=%-22s unsup=%-1d ⇒ %d 行 %s"
              % (tag, q, ",".join(ex["matched"]) or "-", len(ex["unsupported"]),
                 len(rows), ("· " + rows[0]["code"] + " " + rows[0]["name"]) if rows else ""))
    # ⭐ 双向夹逼：5 条必须非空、5 条必须空；**并且**空的那 5 条各自说得出原因
    reason_ok = all(explain(q)["unmatched"] or explain(q)["unsupported"] for q, e in _SELFTEST if e is None)
    print("\n空的 %d 条都能说出原因: %s"
          % (sum(1 for _, e in _SELFTEST if e is None), "✅" if reason_ok else "⛔"))
    if bad or not reason_ok:
        print("⛔ 自检失败: %s" % bad)
        return 2
    print("✅ 自检双向通过：%d 条认得且出数 · %d 条认得/认不得但说得出原因"
          % (sum(1 for _, e in _SELFTEST if e is True), sum(1 for _, e in _SELFTEST if e is None)))
    return 0


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    print(__doc__)
