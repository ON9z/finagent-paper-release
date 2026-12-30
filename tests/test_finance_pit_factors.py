# -*- coding: utf-8 -*-
"""`src/agent/finance_pit_factors.py` 的口径闸（丙 · A3 步骤 3）。

## 这个文件为什么必须存在

`finance_pit` 的三条口径，任何一条写错都**不会报错**，只会让因子整列静默失效或含义悄悄改变：

| 口径 | 写错的后果 | 本文件的哪条测试会红 |
|---|---|---|
| `code` 带 `.SZ`/`.SH` 后缀 | 与日频面板交集 = **0** ⇒ 整列 NaN | ① ② |
| 载荷含 `NaN`（非法 JSON） | 用 `is None` 判「有值」会把 NaN 算成有值 | ③ |
| `pubDate > as_of` | 用 pubDate 当可用日 = **前视** | ④ |
| 同一对多个快照 | 取最新 = 拿到**重述后**的数（值层面前视） | ⑤ |
| `sq_rev_yoy` 拿「上一行」而非**上年同季** | 变成环比，经济含义全变（且 Q4 缺口会让它错得更离谱） | ⑥ |
| 分母保护 | 负基数同比 / 极小营收放大 ⇒ 极值污染横截面 | ⑦ |

⚠ 每条都**喂已知坏样本**（准则 10：「拿已知会失败的样本喂一遍，它真的红了吗」），
⛔ 不是只断言「现在是对的」。
"""
from __future__ import annotations

import json
import sqlite3

import pandas as pd
import pytest

from src.agent import factor_library as fl
from src.agent import finance_pit_factors as F

_DDL = """
CREATE TABLE finance_pit (
    table_name TEXT NOT NULL, as_of TEXT NOT NULL, code TEXT NOT NULL,
    ingest_seq INTEGER NOT NULL DEFAULT 0, statDate TEXT, pubDate TEXT,
    payload_json TEXT NOT NULL, payload_hash TEXT NOT NULL DEFAULT '',
    ingest_ts TEXT NOT NULL DEFAULT '', source_version TEXT, schema_version TEXT,
    PRIMARY KEY (table_name, as_of, code, ingest_seq)
)
"""


def _row(table, as_of, code, statDate, pubDate, payload, seq=0):
    pj = payload if isinstance(payload, str) else json.dumps(payload)
    return (table, as_of, code, seq, statDate, pubDate, pj)


def _mkdb(rows):
    c = sqlite3.connect(":memory:")
    c.execute(_DDL)
    c.executemany(
        "INSERT INTO finance_pit (table_name, as_of, code, ingest_seq, statDate, pubDate, "
        "payload_json) VALUES (?,?,?,?,?,?,?)", rows)
    return c


# ⚠ 夹具必须服从**生产主键** `(table_name, as_of, code, ingest_seq)`：同一 (表, 快照, 代码) 只能有一行
#   ⇒ 不同报告期必须落在**不同 as_of**（这也正是生产形状：每个快照只返回该代码的**最新一期**）。
# 最小可算样本：000001.SZ 2024Q1 营收 10.0 亿 / 2023Q1 营收 8.0 亿 ⇒ 同比 +25.0
# ⚠ 金额必须用**真实量级（元）**：分母地板 1e6 元是生产口径，1000 元那种夹具会让「分母保护」
#   把好样本也置空 ⇒ 测试会绿得毫无意义（⚠ 2026-10-31 实测踩过）。
_BASE = [
    _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
         {"total_operating_revenue": 1.0e9, "sale_expense": 5.0e7}),
    _row("income", "2023-06-30", "000001.SZ", "2023-03-31", "2023-04-20",
         {"total_operating_revenue": 8.0e8, "sale_expense": 4.0e7}),
    _row("balance", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
         {"cash_equivalents": 3.0e8, "total_assets": 1.0e9}),
    _row("balance", "2023-06-30", "000001.SZ", "2023-03-31", "2023-04-20",
         {"cash_equivalents": 2.8e8, "total_assets": 9.0e8}),
]


def _panel(rows=None):
    return F.load_pit_panel(_mkdb(rows if rows is not None else _BASE), log=lambda *_: None)


def _get(panel, code, rd):
    r = panel[(panel["code"] == code) & (panel["report_date"] == rd)]
    assert len(r) == 1, "⛔ (code=%r, report_date=%r) 命中了 %d 行" % (code, rd, len(r))
    return r.iloc[0]


# ── ① ⭐ code 后缀：留后缀 ⇒ 与日频面板交集 0（整列静默 NaN）────────────────
def test_code_suffix_is_stripped():
    p = _panel()
    assert set(p["code"]) == {"000001"}, "⛔ code 没 strip ⇒ 与日频面板 join 全落空"
    assert "000001.SZ" not in set(p["code"])


# ── ② ⚠ 反例喂靶：不 strip 时交集真的是 0（证明 ① 这条闸不是恒真）────────────
def test_unstripped_keys_would_miss_the_daily_panel():
    p_raw = _panel()
    # 日频面板的 code 是裸 6 位（实测 stock_daily / fundamental_indicators 都是）
    daily_codes = {"000001", "600519"}
    assert set(p_raw["code"]) & daily_codes == {"000001"}
    # 若不清洗，交集为空 —— 这就是「不报错、整列 NaN」的形状
    assert set({"000001.SZ"} & daily_codes) == set()


# ── ③ ⚠ NaN 不是「有值」：载荷里的 NaN 必须落成缺失，⛔ 不能变成 0 ────────────
def test_nan_in_payload_stays_missing_not_zero():
    rows = [
        # ⚠ 裸 NaN（上游 json.dumps 默认 allow_nan=True 的产物）—— 非法 JSON，json.loads 能吃
        _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
             '{"total_operating_revenue": 1.0e9, "sale_expense": NaN}'),
        _row("income", "2023-06-30", "000001.SZ", "2023-03-31", "2023-04-20",
             '{"total_operating_revenue": 8.0e8, "sale_expense": 4.0e7}'),
    ]
    p = _panel(rows)
    r = _get(p, "000001", "2024-03-31")
    assert pd.isna(r["fpit_sale_exp_ratio"]), "⛔ NaN 被当成 0（或某个数）算进费用率了"
    assert not pd.isna(r["fpit_sq_rev_yoy"]), "⛔ 营收是好的，同比不该丢"
    # ⚠ 前提（准则 06）：这条断言在「把 NaN 当 0」的实现下必须为假
    assert not (r["fpit_sale_exp_ratio"] == 0)


# ── ④ ⚠ pubDate > as_of ⇒ 必须当场炸（否则就是前视）───────────────────────
def test_pubdate_after_asof_is_refused():
    rows = [
        _row("income", "2024-03-31", "000001.SZ", "2024-03-31", "2024-04-20",  # ← 晚于快照日
             {"total_operating_revenue": 1.0e9, "sale_expense": 5.0e7}),
    ]
    with pytest.raises(AssertionError, match="pubDate > as_of"):
        F.load_pit_panel(_mkdb(rows), log=lambda *_: None)
    # ⚠ 对照：把 pubDate 改回合法，同一份数据必须能过（证明上面炸的是那条断言，不是别的原因）
    rows[0] = _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
                   {"total_operating_revenue": 1.0e9, "sale_expense": 5.0e7})
    assert len(F.load_pit_panel(_mkdb(rows), log=lambda *_: None)) == 1   # 只有 income 一侧


# ── ⑤ ⭐ 同一对多个快照 ⇒ 取【最早】那一份（取最新 = 拿到重述后的数）──────────
def test_earliest_snapshot_wins():
    rows = [
        _row("balance", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
             {"cash_equivalents": 3.0e8, "total_assets": 1.0e9}),        # 首见：30.0%
        _row("balance", "2024-09-30", "000001.SZ", "2024-03-31", "2024-04-20",
             {"cash_equivalents": 9.99e8, "total_assets": 1.0e9}),        # 后来的版本：99.9%
    ]
    r = _get(_panel(rows), "000001", "2024-03-31")
    assert abs(r["fpit_cash_ratio"] - 30.0) < 1e-9, \
        "⛔ 取了后来的快照（= 重述值）⇒ 值层面有前视"


# ── ⑤b ⭐ 可用日 = pubDate + **1 自然日**（与 `_load_qfq` 既有基本面同一条约定）──────
def test_avail_date_is_pubdate_plus_one_day():
    """⚠ 盘后公告 ⇒ 次一自然日才可查。⚠ 实测（2026-10-31 喂靶）**少了这条闸**：
    把 `+1 天` 删掉，本文件其余 9 条**全绿** —— 这正是「闸不在它该在的位置」的形状。"""
    p = _panel()
    r = _get(p, "000001", "2024-03-31")
    assert r["avail_date"] == "2024-04-21", \
        "⛔ 可用日不是 pubDate(2024-04-20)+1 ⇒ 当日的公告当天就被用上了（前视）"
    # ⚠ 前提（准则 06）：这条断言在「不加 1 天」的实现下必须为假
    assert r["avail_date"] != "2024-04-20"


# ── ⑥ ⭐ 同比必须比【上年同季】，⛔ 不是比上一行 ──────────────────────────────
def test_yoy_uses_same_quarter_last_year_not_previous_row():
    rows = [
        _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
             {"total_operating_revenue": 1.0e9, "sale_expense": 5.0e7}),
        # ⚠ 2023-12-31 插在中间：若实现取「上一行」，就会拿它当基数（900）⇒ +11.1% 而不是 +25.0%
        _row("income", "2024-03-31", "000001.SZ", "2023-12-31", "2024-01-20",
             {"total_operating_revenue": 9.0e8, "sale_expense": 4.5e7}),
        _row("income", "2023-06-30", "000001.SZ", "2023-03-31", "2023-04-20",
             {"total_operating_revenue": 8.0e8, "sale_expense": 4.0e7}),
    ]
    r = _get(_panel(rows), "000001", "2024-03-31")
    assert abs(r["fpit_sq_rev_yoy"] - 25.0) < 1e-9, \
        "⛔ 同比基数不是「上年同季」（拿到 %r）" % r["fpit_sq_rev_yoy"]
    assert abs(r["fpit_sq_rev_yoy"] - 11.11) > 1.0, "⛔ 这正是「拿上一行」会给出的值"


# ── ⑦ ⚠ 分母保护：负基数同比 / 极小营收 / 极小总资产 ⇒ NaN，⛔ 不填 0 ────────
def test_denominator_guards():
    rows = [
        # 上年同季营收为负 ⇒ 同比无经济意义
        _row("income", "2024-06-30", "000002.SZ", "2024-03-31", "2024-04-20",
             {"total_operating_revenue": 1.0e8, "sale_expense": 1.0e7}),
        _row("income", "2023-06-30", "000002.SZ", "2023-03-31", "2023-04-20",
             {"total_operating_revenue": -5.0e7, "sale_expense": 1.0e7}),
        # 营收过小（< 1e6 元）⇒ 费用率放大到无意义
        _row("income", "2024-06-30", "000003.SZ", "2024-03-31", "2024-04-20",
             {"total_operating_revenue": 5.0e5, "sale_expense": 5.0e5}),
        # 总资产过小 ⇒ 现金比例无意义
        _row("balance", "2024-06-30", "000003.SZ", "2024-03-31", "2024-04-20",
             {"cash_equivalents": 1.0, "total_assets": 10.0}),
    ]
    p = _panel(rows)
    assert pd.isna(_get(p, "000002", "2024-03-31")["fpit_sq_rev_yoy"]), "⛔ 负基数算出了同比"
    assert pd.isna(_get(p, "000003", "2024-03-31")["fpit_sale_exp_ratio"]), "⛔ 过小分母没被拦"
    assert pd.isna(_get(p, "000003", "2024-03-31")["fpit_cash_ratio"]), "⛔ 过小总资产没被拦"


# ── ⑧ ⭐ 落地面：`F.COLUMNS` 的每一列都进了 FACTORS / 方向表 / raw_columns（准则 09 接线≠生效）──
#   ⚠ 2026-10-31 第二批把本循环从「三条硬编码」改成遍历 `F.COLUMNS` —— 新增列**自动**被这条闸覆盖，
#     ⛔ 不是每条新因子再来改一次测试（那正是「守卫跟不上新增」的形状）。
def test_all_factors_are_registered_everywhere():
    for name in F.COLUMNS:
        assert name in fl.FACTORS, "⛔ %r 不在 FACTORS" % name
        assert name in fl.FACTOR_DIRECTION, "⛔ %r 缺方向登记（会静默默认 high）" % name
        assert fl.FACTORS[name]["inputs"] == [name]
    assert fl.check_direction_complete() == []
    contract = {c["name"] for c in fl.raw_columns()}
    for name in F.COLUMNS:
        assert name in contract, "⛔ %r 不在 raw_columns() 的数据字典里" % name


# ── ⑧b ⭐ `sq_rev_yoy` 与 `revenue_growth` 同源 ⇒ 必须【真的】登记进非独立表 ──────────
def test_sq_rev_yoy_is_registered_non_independent():
    """⚠ 2026-10-31 订正：勘察报告曾据 **Pearson 0.289** 判它是「新增信息」，被实测推翻
    （日频面板 Spearman 0.859 · 逐日 top-10% 名单重合 77.2% · Q1 Pearson 恒等 1.0000）。
    回测按**排名**选股 ⇒ 判据必须是排序重合，⛔ 不是 Pearson。

    ⚠ 这条闸防的是「只在 docstring 里写着『按同源处理』，而 `independent_factor_count()`
    照旧把它算成 +1」—— **一条不在自动通路上的断言 = 不存在**。"""
    assert "fpit_sq_rev_yoy" in fl.NON_INDEPENDENT_FACTORS, \
        "⛔ 已证与 revenue_growth 同序，却没登记进 NON_INDEPENDENT_FACTORS ⇒ DSR 的 n_trials 多算 1"
    ref, why = fl.NON_INDEPENDENT_FACTORS["fpit_sq_rev_yoy"]
    assert ref == "revenue_growth"
    assert "0.8587" in why or "77.2" in why, "⛔ 依据里没带实测数 ⇒ 将来无法复核"
    # ⚠ 反例喂靶（准则 06/10）：把它拿掉，`independent_factor_count` 必须**变** —— 证明这条不是恒真
    # ⚠ 2026-10-31：原来断言 `== len(FACTORS) - 3`（硬编码「非独立恰好 3 条」）。第二批登记
    #   `fpit_sq_np_yoy -> profit_growth` 后该绝对值就不成立了 —— 而它测的**本来不是**那个绝对数，
    #   是「pop 掉一条必须让计数 +1」。⇒ 改成**相对口径**，保住反喂靶的意义（⛔ 不是放宽断言）。
    n_before = fl.independent_factor_count()
    saved = fl.NON_INDEPENDENT_FACTORS.pop("fpit_sq_rev_yoy")
    try:
        assert fl.independent_factor_count() == n_before + 1, \
            "⛔ 拿掉一条非独立登记后独立假设数没变 ⇒ 这条反喂靶是恒真的"
    finally:
        fl.NON_INDEPENDENT_FACTORS["fpit_sq_rev_yoy"] = saved
    # 另两列**没有**既有对应物 ⇒ ⛔ 不许为了压 DSR 门槛把它们也塞进来
    for name in ("fpit_sale_exp_ratio", "fpit_cash_ratio"):
        assert name not in fl.NON_INDEPENDENT_FACTORS, \
            "⛔ %r 被无依据地登记成非独立 —— 那会让 DSR 门槛偏低" % name


# ── ⑨ ⚠ 没有 finance_pit 表 ⇒ 显式「没跑」，⛔ 不静默返回空并当通过 ───────────
def test_missing_table_is_announced_not_silent():
    msgs = []
    p = F.load_pit_panel(sqlite3.connect(":memory:"), log=msgs.append)
    assert p.empty and list(p.columns) == ["code", "report_date", "avail_date", *F.COLUMNS]
    blob = "\n".join(msgs)
    assert "没跑" in blob and "不是「通过」" in blob, \
        "⛔ 表不存在时没告警 ⇒ 「没跑」会被读成「通过」。实得：%r" % msgs


# ── ⑩ 第二批（2026-10-31）：8 个比率列的**逐条定义**必须算得出预期值 ────────────
#   ⚠ 这条闸的判据不是「非空」，是**等于按定义手算的那个数** —— 非空只能证明「有值」，
#     证明不了「是同一个式子」（分母用错一列、符号取反、门槛漏掉都会照样非空）。
def test_second_batch_ratios_match_their_definitions():
    rows = [
        _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20", {
            "total_operating_revenue": 1.0e9, "sale_expense": 5.0e7,
            "financial_expense": 2.0e7,          # F4 = 2.0%
            "investment_income": 1.0e7,          # F5 = 100×1e7/|2e8| = 5.0%
            "total_profit": 2.0e8, "operating_profit": 1.9e8,   # F6 = 5.0%
            "np_parent_company_owners": 1.6e8,
            "operating_cost": 6.0e8,             # F9 = 91.25×1e8/6e8
        }),
        _row("balance", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20", {
            "cash_equivalents": 3.0e8, "total_assets": 1.0e9,
            "total_current_assets": 4.0e8, "total_current_liability": 2.0e8,  # F8 = 20.0%
            "accounts_payable": 1.0e8, "intangible_assets": 5.0e7,            # F10 = 5.0%
        }),
        _row("cash_flow", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20", {
            "net_invest_cash_flow": -1.0e8,      # F11 = -10.0%
            "net_finance_cash_flow": 5.0e7,      # F12 = +5.0%
        }),
    ]
    r = _get(_panel(rows), "000001", "2024-03-31")
    expected = {
        "fpit_sale_exp_ratio": 5.0,
        "fpit_fin_exp_ratio": 2.0,
        "fpit_inv_income_dep": 5.0,
        "fpit_nonop_dep": 5.0,
        "fpit_cash_ratio": 30.0,
        "fpit_wc_ratio": 20.0,
        "fpit_ap_days": 91.25 * 1.0e8 / 6.0e8,
        "fpit_intang_ratio": 5.0,
        "fpit_icf_ratio": -10.0,
        "fpit_ncf_ratio": 5.0,
    }
    for name, want in expected.items():
        got = r[name]
        assert not pd.isna(got), "⛔ %s 是 NaN（某张表没接进来，或分母保护误杀）" % name
        assert abs(float(got) - want) < 1e-9, "⛔ %s = %r, 按定义应为 %r" % (name, got, want)


# ── ⑪ F2 必须与 F1 同一条「上年同季」口径（⛔ 不是上一行 / 不是上一季）────────────
def test_sq_np_yoy_uses_same_quarter_last_year():
    rows = [
        _row("income", "2024-06-30", "000001.SZ", "2024-03-31", "2024-04-20",
             {"np_parent_company_owners": 1.0e8}),
        # 若实现取「上一行」，会拿它当基数 ⇒ −88.9%，而不是 +25.0%
        _row("income", "2024-03-31", "000001.SZ", "2023-12-31", "2024-01-20",
             {"np_parent_company_owners": 9.0e8}),
        _row("income", "2023-06-30", "000001.SZ", "2023-03-31", "2023-04-20",
             {"np_parent_company_owners": 8.0e7}),
    ]
    r = _get(_panel(rows), "000001", "2024-03-31")
    assert abs(r["fpit_sq_np_yoy"] - 25.0) < 1e-9, \
        "⛔ 归母同比基数不是「上年同季」（拿到 %r）" % r["fpit_sq_np_yoy"]
    assert abs(r["fpit_sq_np_yoy"] - (-88.89)) > 1.0, "⛔ 这正是「拿上一行」会给出的值"


# ── ⑫ F2 的负基数保护：上年同季归母净利 ≤0 ⇒ NaN（⛔ 不填 0/不取绝对值）────────
def test_sq_np_yoy_negative_base_is_nan():
    rows = [
        _row("income", "2024-06-30", "000002.SZ", "2024-03-31", "2024-04-20",
             {"np_parent_company_owners": 1.0e8}),
        _row("income", "2023-06-30", "000002.SZ", "2023-03-31", "2023-04-20",
             {"np_parent_company_owners": -8.0e7}),
    ]
    r = _get(_panel(rows), "000002", "2024-03-31")
    assert pd.isna(r["fpit_sq_np_yoy"]), "⛔ 负基数算出了「同比」（会静默翻转排序方向）"
    assert not (r["fpit_sq_np_yoy"] == 0)


# ── ⑬ F13 SUE：公式必须等于「(eps_t−eps_{t−4})/std(4 个同季差分)」，且有两条地板 ──
def test_sue_formula_and_floors():
    # 2021Q1 的 t−4..t−16 = 2020Q1 / 2019Q1 / 2018Q1 / 2017Q1
    eps = {"2021-03-31": 1.5, "2020-03-31": 1.0, "2019-03-31": 0.8,
           "2018-03-31": 0.6, "2017-03-31": 0.5}
    # ⚠ PIT 不变量要求 `pubDate <= as_of`（这条夹具第一次写错，被模块自己的断言当场拦下 —— 正是它该做的）。
    # ⚠ 主键 (table_name, as_of, code, ingest_seq) 唯一 ⇒ 同一 as_of 下用不同的 ingest_seq 区分报告期。
    rows = [_row("indicator", "2021-07-01", "000001.SZ", sd, "2021-05-01",
                 {"eps": v}, seq=i) for i, (sd, v) in enumerate(eps.items())]
    r = _get(_panel(rows), "000001", "2021-03-31")
    diffs = [0.5, 0.2, 0.2, 0.1]           # e_t−e_{t−4}, e_{t−4}−e_{t−8}, ...
    import statistics as _st
    want = 0.5 / _st.stdev(diffs)
    assert abs(float(r["fpit_sue"]) - want) < 1e-9, \
        "⛔ SUE = %r, 按定义应为 %r（分母是 4 个同季差分的样本标准差）" % (r["fpit_sue"], want)

    # 地板①：四个差分全为 0 ⇒ σ=0 < 0.01 ⇒ NaN
    flat = {"2021-03-31": 1.0, "2020-03-31": 1.0, "2019-03-31": 1.0,
            "2018-03-31": 1.0, "2017-03-31": 1.0}
    rows_flat = [_row("indicator", "2021-07-01", "000003.SZ", sd, "2021-05-01",
                      {"eps": v}, seq=i) for i, (sd, v) in enumerate(flat.items())]
    assert pd.isna(_get(_panel(rows_flat), "000003", "2021-03-31")["fpit_sue"]), \
        "⛔ σ=0 时算出了 SUE（分母塌成 0 会产出天文数字）"

    # 地板②：只有 t / t−4 两点 ⇒ 1 个差分 < 3 ⇒ NaN
    rows_two = [_row("indicator", "2021-07-01", "000004.SZ", sd, "2021-05-01",
                     {"eps": v}, seq=i)
                for i, (sd, v) in enumerate({"2021-03-31": 1.5, "2020-03-31": 1.0}.items())]
    assert pd.isna(_get(_panel(rows_two), "000004", "2021-03-31")["fpit_sue"]), \
        "⛔ 只有 1 个同季差分也算出了 SUE（应至少 3 个）"
