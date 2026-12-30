# -*- coding: utf-8 -*-
"""`finance_pit` 派生因子（丙：用 PIT 载荷里**独有**的科目造新因子，⛔ 不是替换既有入参）。

## 这文件为什么存在（A3 步骤 3 · 用户 2026-10-31 裁决「乙丙都做」的**丙**）

`finance_pit`（zzshare 43 个 as-of 快照，760k 行 EAV）里有 127 个键，其中 **70 个
`fundamental_indicators`（既有 29 列的来源）里根本没有**。丙 = 拿这些独有科目造**新因子**，
并把它们钉在**同一套点-in-time 口径**上（`pubDate + 1 自然日`，与 `_load_qfq` 既有基本面 join 同源）。

本文件只做**一件**事：把报告期层面的派生量算成一张长表
`(code, report_date, avail_date, *COLUMNS)`，交给 `factor_backtester._asof_join_fundamental`
前向填充到日频面板。⛔ 本文件**不**碰行情、**不**做横截面处理、**不**写库。

## 因子清单（定义逐条可复核）

2026-10-31 首批落地 **3 个**（F1/F3/F7）；同日第二批落地**其余 10 个**（F2/F4/F5/F6/F8/F9/F10/F11/F12/F13），
共 **13 个**。编号沿用勘察报告 `docs/audit-20261031/A3-bing-new-factor-candidates-20261031.md` §3。

| 列 | 报告编号 | 定义 | 单位 |
|---|---|---|---|
| `fpit_sq_rev_yoy` | F1 | `100 × (TR_t / TR_{t−4} − 1)`，`TR = total_operating_revenue`（**单季**） | % |
| `fpit_sq_np_yoy` | F2 | `100 × (PA_t − PA_{t−4}) / PA_{t−4}`，`PA = np_parent_company_owners`（**单季**） | % |
| `fpit_sale_exp_ratio` | F3 | `100 × sale_expense_t / TR_t` | % |
| `fpit_fin_exp_ratio` | F4 | `100 × financial_expense_t / TR_t`（**保留符号**） | % |
| `fpit_inv_income_dep` | F5 | `100 × investment_income_t / |total_profit_t|`（门槛见下） | % |
| `fpit_nonop_dep` | F6 | `100 × (total_profit_t − operating_profit_t) / |total_profit_t|`（同一门槛） | % |
| `fpit_cash_ratio` | F7 | `100 × cash_equivalents_t / total_assets_t` | % |
| `fpit_wc_ratio` | F8 | `100 × (total_current_assets_t − total_current_liability_t) / total_assets_t` | % |
| `fpit_ap_days` | F9 | `91.25 × accounts_payable_t / operating_cost_t` | 天 |
| `fpit_intang_ratio` | F10 | `100 × intangible_assets_t / total_assets_t` | % |
| `fpit_icf_ratio` | F11 | `100 × net_invest_cash_flow_t / total_assets_t` | % |
| `fpit_ncf_ratio` | F12 | `100 × net_finance_cash_flow_t / total_assets_t` | % |
| `fpit_sue` | F13 | `(eps_t − eps_{t−4}) / σ`，`σ = std(eps_{t−4k} − eps_{t−8−4k}, k=0..3)` | 倍 |

⚠ F9 是**唯一**单位不是 % 的列（天）。⚠ F2 与 F1 同用「上年同季」配对，⛔ 不是 YTD 差分。

### 口径依据（全部**实测**，不是转述 —— 2026-10-31 现跑，见同报告）

1. **`income`/`cash_flow` 的金额是【单季】，⛔ 不是 YTD 累计。**
   两条独立证法：
   - 600519 2024：`TR` = 464.85 / 369.66 / 396.71 亿（Q1/Q2/Q3）——**不单调**；YTD 必然单调。
   - 2024 年三季齐全的 5,080 只里，`TR(Q1)<TR(Q2)<TR(Q3)` 严格递增 = **1,614 (31.8%)**；
     单季的零假设约 16.7%，YTD 口径必然 ≈100%。⇒ 单季。
   ⭐ 2026-10-31 第二批又对 **`indicator.eps`** 单独复核（本文件 F13 的新入参）：
   3,000 只 × 2018–2024 的 Q1/Q2/Q3 三点齐全样本 **16,930** 组，`eps` 严格递增
   **3,695 (21.8%)** —— 单季的零假设 16.7%、YTD 必然 ≈100% ⇒ **`eps` 也是单季**，⛔ 不是 YTD 每股收益。
2. **`pubDate` 是真实披露日，且 `pubDate ≤ as_of` 恒成立**（实测 190,009+195,123 行 **0 违例**）。
   与 `fundamental_indicators.pub_date`（另一条通路、另一家源）对拍 **146,647/146,649 完全相同**
   （另 2 条差 >3 天：`001376` 2021-03-31 与 `301232` 2020-06-30，均为上市前补披露；用 pit 的更晚日期 = 保守）。
   ⭐ 第二批扩到 4 张表后**重测 pubDate 是否仍同值**（这决定「可用日」会不会因并表而漂）：
   `income` vs `balance` 共同键 151,058 / vs `cash_flow` 149,442 / vs `indicator` 149,442，
   **三者 100.000% 逐字相同，0 条更晚、0 条更早** ⇒ 合并 4 表**不改变**首批 3 列的可用日。
   ⚠ 四个 `pubDate` 仍按「取最晚者」实现（见 `_max_pubdate`）：今天同值是**实测**、⛔ 不是契约，
   将来某张表的披露日若分岔，取最晚 = 保守方向。
3. **`code` 带交易所后缀**（`000001.SZ` / `600519.SH`），全仓其它表是裸 6 位 ⇒ **必须 strip**。
   ⚠ 这条是**静默全错**的经典形状：不 strip 时交集 = **0**，因子整列 NaN，而脚本不报错。
4. **⛔ 没有北交所**：`finance_pit` 只有 SH 2,452 + SZ 3,069 = 5,521 只，`.BJ` 后缀 **0 行**。
   ⚠ **但今天这不成问题**（实测，⛔ 不是推断）：本仓的价格面板 `stock_daily` 代码首位只有
   **0/1/3/5/6**，**根本不含 8/4/9 开头的北交所** ⇒ 13 列在现有回测宇宙里不会因缺 BJ 而少一行。
   ⚠ 未来若把 BJ 接进价格面板，这些列在 BJ 上会是 NaN（要么补 pit 的 BJ，要么显式剔除）。
5. **Q4/年报结构性缺失**：API 每个 `as_of` 只返回「最新一期」⇒ 年报只有在 **3 月底前就披露**的
   才会被 3 月快照抓到（实测每年约 700–1,100 只 vs Q1–Q3 各约 5,100 只，Q4 仅占 `sq_rev_yoy` 的 **5.26%**）。
   ⇒ `sq_rev_yoy` / `sq_np_yoy` / `sue` 实质是 **Q1–Q3 因子**；点存量类（`sale_exp_ratio` / `cash_ratio` /
   `fin_exp_ratio` / `inv_income_dep` / `nonop_dep` / `wc_ratio` / `intang_ratio` / `icf_ratio` / `ncf_ratio` /
   `ap_days`）在「年报季」里沿用 Q3 值（陈旧 3 个月，⛔ 不是前视）。
   ⚠ 本条**未**用 `ths_balance_sheets` / `fundamental_indicators` 反补 —— 那是下一步（见报告 §5.2）。
6. **载荷含 `NaN`（非法 JSON）**：`json_valid(payload_json)` 判 0 的行占 **99%+**，而值其实都在
   （本机 SQLite 3.45 走 JSON5 能吃）。⇒ 用 `json.loads` 解析，且**判「有值」必须用 `pd.isna()`**
   —— `v is not None and v != ""` 会把 `NaN` 当成有值（实测因此把 145,066 报成 151,141）。
   详见 `_read()` 的 docstring。
7. **⛔ 不要用 `indicator.inc_net_profit_annual` 当「同比」。** 2026-10-31 实测（n=85,878）：
   它与**环比**（本季 vs 上一季，`net_profit`）Pearson **0.998058**、与 YTD 同比 r=0.75 量级
   ⇒ 该字段是**环比**（本仓记忆 `[[work-style-...]]` 同一条结论的独立复现）。
   同理 `indicator.inc_net_profit_year_on_year` 实测 ≈ **单季同比（`net_profit`，含少数股东）**
   （r=0.992986），⛔ 不是**归母**口径（与归母单季同比只有 r=0.948170）⇒ 不能拿来替代 `fpit_sq_np_yoy`。

### 第二批新增列的**取值口径**（每条都能从代码读回）

- **F4 `fin_exp_ratio`**：**保留符号**（负值 = 净利息收入），⛔ 不取绝对值；分母 ≤ 1e6 元置 NaN。
- **F5/F6**：分母门槛 `|total_profit| > 0.01 × total_assets`（且 `total_assets > 1e6`）。⛔ 不填 0。
- **F8**：`total_current_assets` 与 `total_current_liability` **任一缺失 → NaN**（银行/非银不披露该划分）。
- **F9**：分母用 **`operating_cost`**（营业成本），⛔ 不用 `total_operating_cost`（后者混入费用，口径不干净）。
- **F13 SUE**：`eps` 单季；需要 `t, t−4, …, t−16` 五点，**至少 3 个同季差分**；`σ < 0.01 元 → NaN`
  （`σ` 为**样本标准差** ddof=1）；`eps_t` 或 `eps_{t−4}` 缺失 → NaN。
  ⇒ 起点**实测**（⛔ 不是推算）：2026-10-31 在生产库上跑本模块，`fpit_sue` 的**第一个非空报告期 = 2018-09-30**
  （2018Q1/Q2 = 0 · 2018Q3 = 1,383 · 2018Q4 = 423）⇒ `indicator.eps` 的实际起点约 2014Q3。
  ⚠ 勘察报告 §3 当时写「最早约 2020Q1」，是按「eps 从 2016 起」推算的 —— **已被这次实测推翻**。
  故 `factor_library.AVAILABLE_SINCE["finance_pit_sue"]` 登记为 **2018-09-30**（⛔ 不是 2020-01-01）。

### 分母保护（⚠ 与既有库的约定一致：不做横截面 winsorize）

- 同比类（F1/F2）：基数必须 **> 0** 且有值（负/零基数下「同比」无经济意义）。
- 比率类：分母 **≤ 1e6 元 → 置 NaN**（⛔ 不用 0 填）。
- ⛔ **不做 1%/99% winsorize**：本仓回测按**横截面排名**选股，排名对单调变换不变 ⇒ 掐尾只改极值不改判决，
  却会把「真实的重组式暴增」抹成普通值。⚠ 若将来改用均值/OLS 类口径，这条必须重新考虑。
- ⛔ **不做行业中性化**：报告 §3 对多数候选写的是「强需要行业中性化」。这不是本模块该做的 ——
  中性化会**改变横截面排名**，那是回测口径的决定，必须在回测脚本里显式声明并留痕。
  本模块只提供**原始比率**；⚠ 未做中性化 ⇒ 直接全市场排名会混入行业效应（各列按行业量级差见 `FACTORS` 描述）。

### 同一 `(code, statDate)` 出现在多个快照里 ⇒ 取【最早那个快照】

- `income` 151,141 对 **0 个多版本**（payload_hash 全同）；`balance` 153,301 对里 **91 对**有 2–3 个版本。
- 取**最早**快照 = 「**首次捕获到的**那一版」= 最接近 as-published；取最新 = 拿到重述后的数
  ⇒ 那 91 对会带**值层面**的前视。⚠ 残余 91/153,301 = 0.06%，已记在报告 §5.9，本文件不假装已消除。
"""
from __future__ import annotations

import json
import sqlite3
import statistics

import pandas as pd

# 十三个因子列名 = 落进日频面板的列名 = `factor_library` 因子 `inputs` 里引的名字。
# ⚠ 顺序即面板列顺序；`load_pit_panel` 的返回列固定为 (code, report_date, avail_date, *COLUMNS)。
COLUMNS = (
    "fpit_sq_rev_yoy",       # F1
    "fpit_sq_np_yoy",        # F2
    "fpit_sale_exp_ratio",   # F3
    "fpit_fin_exp_ratio",    # F4
    "fpit_inv_income_dep",   # F5
    "fpit_nonop_dep",        # F6
    "fpit_cash_ratio",       # F7
    "fpit_wc_ratio",         # F8
    "fpit_ap_days",          # F9
    "fpit_intang_ratio",     # F10
    "fpit_icf_ratio",        # F11
    "fpit_ncf_ratio",        # F12
    "fpit_sue",              # F13
)

# 分母绝对下限（元）。低于它按「分母失效」置 NaN，⛔ 不填 0。
_MIN_DENOM_YUAN = 1e6

# F5/F6 的利润门槛：`|total_profit|` 必须超过总资产的 1%，否则占比爆到无意义。
_MIN_PROFIT_TO_ASSETS = 0.01

# F13 的 σ 地板（元/股）：低于它 SUE 分母近似 0 ⇒ 置 NaN，⛔ 不产出天文数字。
_MIN_SUE_SIGMA = 0.01

# 每张表要解析的键（⛔ 不 `SELECT *`：只取用得上的，控制内存）。
_KEYS = {
    "income": ("total_operating_revenue", "sale_expense", "np_parent_company_owners",
               "financial_expense", "investment_income", "total_profit",
               "operating_profit", "operating_cost"),
    "balance": ("cash_equivalents", "total_assets", "total_current_assets",
                "total_current_liability", "accounts_payable", "intangible_assets"),
    "cash_flow": ("net_invest_cash_flow", "net_finance_cash_flow"),
    "indicator": ("eps",),
}

# 报告期只可能是这四个月末。F13 的季度移位按它算（⛔ 不用「减 3 个月」的字符串技巧）。
_Q_END = ("03-31", "06-30", "09-30", "12-31")


def _shift_quarters(sd: str, k: int) -> str:
    """报告期字符串**往前**移 k 个季度（k≥0）。`2024-06-30, k=4 -> 2023-06-30`。"""
    total = int(sd[:4]) * 4 + _Q_END.index(sd[5:]) - k
    return "%04d-%s" % (total // 4, _Q_END[total % 4])


def _read(conn: sqlite3.Connection, table: str, log=print) -> pd.DataFrame:
    """取一张表的全部快照行（只解析 `_KEYS[table]` 里的键），按 (code, statDate, as_of) 升序。

    ## ⚠⚠ 为什么用 Python `json.loads` 而**不**用 SQL 的 `json_extract`

    `finance_pit` 的载荷里**含 `NaN`**（上游 `json.dumps` 默认 `allow_nan=True` 写出裸 `NaN`），
    而 `NaN` **不是合法 JSON**。实测（2026-10-31，本机 SQLite **3.45.1**）：

    | 量 | 实测 |
    |---|---|
    | income 载荷 `json_valid = 0` | **188,524 / 190,009 (99.2%)** |
    | balance 载荷 `json_valid = 0` | **194,053 / 195,123 (99.4%)** |
    | 同上但 `json_valid(x, 6)`（JSON5 标志） | **= 1** ⇒ 载荷本身是合法 **JSON5** |
    | `json_extract` 在含 `NaN` 的载荷上取值 | **正常返回**（3.45.1 走 JSON5 解析器） |

    ⇒ ⭐ 在本机两条通路**读数完全一致**（income 首快照 `sale_expense` 非空 = **145,066**，两条都是）。
    ⛔ 所以本节**不主张**「SQL 那条路会静默返 NULL」—— 那是**我没验证就写下的推断**，实测已推翻。
    仍然选 Python 路的理由只有一条：`json_extract` 能吃 `NaN` 是 **SQLite ≥ 3.42 的 JSON5 扩展**，
    ⛔ 不是 JSON 标准；换一台低版本 SQLite / 把库搬到别处，同一段 SQL 会**静默返 NULL** 而不报错。
    ⚠ 代价：两表实测 **16.5s / 385k 行**；第二批扩到四表（income 190,009 · balance 195,123 ·
    cash_flow 187,422 · indicator 187,422 = **760k 行**）⇒ 约 **2×**，由 `FactorBacktester._data()`
    的进程内缓存摊薄。⚠ 但 13 列进日频面板后的**常驻**内存是首批 3 列的约 4.3 倍
    （3 列 ≈ +310MB ⇒ 13 列 ≈ **+1.35GB**，另加同量瞬态）—— 这是本批的显式代价，⛔ 不是笔误。

    ## ⚠ 另一个实测坑（差点误判）

    「非空率」若写成 `v is not None and v != ""`，**`NaN` 会被算成「非空」**
    （`NaN is not None` → True，`NaN != ""` → True）⇒ 实测该写法把 `sale_expense`
    的 145,066 报成 **151,141 (100%)**。⇒ 判「有值」必须用 `pd.isna()`，⛔ 不能用 `is None`。
    """
    keys = _KEYS[table]
    sql = ("SELECT code, statDate, as_of, pubDate, payload_json FROM finance_pit "
           "WHERE table_name = ? AND statDate IS NOT NULL "
           "ORDER BY substr(code, 1, 6), statDate, as_of ASC")
    cur = conn.execute(sql, (table,))
    codes, sds, asofs, pubs = [], [], [], []
    cols = {k: [] for k in keys}
    nbad = 0
    for code, sd, as_of, pub, pj in cur:
        codes.append(code)
        sds.append(sd)
        asofs.append(as_of)
        pubs.append(pub)
        try:
            d = json.loads(pj)
        except ValueError:
            nbad += 1
            d = {}
        for k in keys:
            v = d.get(k)
            cols[k].append(float("nan") if v is None or v == "" else v)
    if nbad:
        log("⚠ [finance_pit_factors] %s 有 %d 行载荷**解析失败** ⇒ 这些行的键按缺失处理（⛔ 不是 0）"
            % (table, nbad))
    df = pd.DataFrame({"code": [c[:6] for c in codes], "statDate": sds, "as_of": asofs,
                       "pubDate": pubs})
    # ⚠ 后缀必须 strip（见模块 docstring 口径依据 3）
    for k in keys:
        df[k] = pd.to_numeric(pd.Series(cols[k], dtype="object"), errors="coerce")
    return df


def _ratio(num, den):
    """100 × 分子/分母，分母 ≤ 1e6 元（或缺失）→ NaN。⛔ 不填 0。"""
    n = pd.to_numeric(num, errors="coerce")
    d = pd.to_numeric(den, errors="coerce")
    return (100.0 * n / d).where(d > _MIN_DENOM_YUAN)


def _max_pubdate(frame: pd.DataFrame, cols: list[str]) -> pd.Series:
    """多列 `pubDate` 取**最晚**者（缺列/NaN 安全）。

    ⚠⛔ **不能用 `frame[cols].max(axis=1)`**（2026-10-31 实测炸）：outer 合并后必有
    「只有某一张表」的行 ⇒ 那一侧是 NaN，而 `max(axis=1)` 落到 numpy `amax` 上比 `str` 与
    `float` ⇒ `TypeError: '>=' not supported between instances of 'str' and 'float'`。
    生产数据里各表恰好都齐才没炸 —— **这是靠数据兜住的**。
    ⚠ 且必须**先转 datetime 再比**：一边整列为 NaN 时它落成 float64，与 str 直接比还会炸。
    """
    out = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    for c in cols:
        if c not in frame.columns:
            continue
        v = pd.to_datetime(frame[c], errors="coerce")
        out = v.where(out.isna() | (v > out), out)
    return out


def load_pit_panel(conn: sqlite3.Connection, log=print) -> pd.DataFrame:
    """返回报告期层面的 13 因子长表；`finance_pit` 不存在时**显式**返回空表（⛔ 不静默）。"""
    have = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='finance_pit'")}
    if not have:
        log("⚠ [finance_pit_factors] 库里**没有** `finance_pit` 表 ⇒ 十三因子全 NaN。"
            "⚠ 本次是【没跑】，⛔ 不是「通过」—— 任何按 NaN 计算出来的判决都不成立。")
        return pd.DataFrame(columns=["code", "report_date", "avail_date", *COLUMNS])

    inc = _read(conn, "income", log=log)
    bal = _read(conn, "balance", log=log)
    cf = _read(conn, "cash_flow", log=log)
    ind = _read(conn, "indicator", log=log)

    # ── PIT 不变量（喂靶点：把任一 pubDate 改到 as_of 之后，这里必炸）───────────────
    # ⚠ 第二批把它从 2 表扩到 4 表：`cash_flow` / `indicator` 也是 PIT 载荷，
    #   漏检一张表 = 那一侧的可用日没有守卫（而它同样会被 `_max_pubdate` 消费）。
    for name, d in (("income", inc), ("balance", bal), ("cash_flow", cf), ("indicator", ind)):
        bad = d[(d["pubDate"].notna()) & (d["pubDate"] > d["as_of"])]
        if len(bad):
            raise AssertionError(
                "⛔ [finance_pit_factors] %s 有 %d 行 `pubDate > as_of`（如 %r）—— "
                "披露日晚于快照日 ⇒ 用 pubDate 当可用日就是前视，本模块拒绝继续。"
                % (name, len(bad), bad.head(3).to_dict("records")))
        nopub = int(d["pubDate"].isna().sum())
        if nopub:
            log("⚠ [finance_pit_factors] %s 有 %d/%d 行 pubDate 为空 ⇒ 这些报告期无法定可用日，丢弃"
                % (name, nopub, len(d)))

    # ── 每对取【最早快照】（drop_duplicates 保序 ⇒ keep="first" 即 as_of 最小那行）────────
    inc = inc.dropna(subset=["pubDate"]).drop_duplicates(["code", "statDate"], keep="first")
    bal = bal.dropna(subset=["pubDate"]).drop_duplicates(["code", "statDate"], keep="first")
    cf = cf.dropna(subset=["pubDate"]).drop_duplicates(["code", "statDate"], keep="first")
    ind = ind.dropna(subset=["pubDate"]).drop_duplicates(["code", "statDate"], keep="first")

    # ── F1/F2 同比：按 (code, 上年同月同日) 查表 ────────────────────────────────
    #   报告期天然按自然年对齐（03-31 / 06-30 / 09-30 / 12-31）⇒ 上年同期 = 年份 −1、月日不变。
    def _yoy(ser_name: str):
        """`100 × (x_t / x_{t−4} − 1)`；基数 ≤0 或缺失 → NaN。

        ⚠ 这里**只有**「基数 ≤ 0 置 NaN」一条门槛，⛔ 不加 1e6 元地板 ——
        F1 自首批落地起就是这条口径，第二批**不改既有列的行为**（加了地板会静默改掉
        `fpit_sq_rev_yoy` 在微营收公司上的取值）。
        """
        m = dict(zip(zip(inc["code"], inc["statDate"]), inc[ser_name]))
        out = []
        for code, sd, cur in zip(inc["code"], inc["statDate"], inc[ser_name]):
            p = m.get((code, _prev_sd(sd)))
            if p is None or pd.isna(cur) or pd.isna(p):
                out.append(float("nan"))
                continue
            base = float(p)
            if base <= 0:
                out.append(float("nan"))
                continue
            out.append(100.0 * (float(cur) / base - 1.0))
        return out

    def _prev_sd(sd: str) -> str:
        return "%04d-%s" % (int(sd[:4]) - 1, sd[5:])

    inc = inc.assign(
        fpit_sq_rev_yoy=_yoy("total_operating_revenue"),
        # F2：归母净利为负时「负基数同比」无经济意义 ⇒ 同 F1 置 NaN（报告 §3 F2 口径陷阱 ①）。
        fpit_sq_np_yoy=_yoy("np_parent_company_owners"),
    )

    # ── F13 SUE（indicator 表；需要 t..t−16 五点）────────────────────────────────
    eps_map = dict(zip(zip(ind["code"], ind["statDate"]), ind["eps"]))
    sue = []
    for code, sd in zip(ind["code"], ind["statDate"]):
        pt = [eps_map.get((code, _shift_quarters(sd, 4 * k))) for k in range(5)]
        e0, e1 = pt[0], pt[1]
        if e0 is None or e1 is None or pd.isna(e0) or pd.isna(e1):
            sue.append(float("nan"))
            continue
        diffs = [float(pt[k]) - float(pt[k + 1]) for k in range(4)
                 if pt[k] is not None and pt[k + 1] is not None
                 and not pd.isna(pt[k]) and not pd.isna(pt[k + 1])]
        if len(diffs) < 3:                    # 报告 §3 F13：至少 3 个同季差分
            sue.append(float("nan"))
            continue
        sigma = statistics.stdev(diffs)       # 样本标准差（ddof=1）
        if sigma < _MIN_SUE_SIGMA:
            sue.append(float("nan"))
            continue
        sue.append((float(e0) - float(e1)) / sigma)
    ind = ind.assign(fpit_sue=sue)

    inc_out = inc[["code", "statDate", "pubDate", "fpit_sq_rev_yoy", "fpit_sq_np_yoy",
                   "total_operating_revenue", "sale_expense", "financial_expense",
                   "investment_income", "total_profit", "operating_profit",
                   "operating_cost"]].rename(columns={"statDate": "report_date"})
    bal_out = bal[["code", "statDate", "pubDate", "cash_equivalents", "total_assets",
                   "total_current_assets", "total_current_liability", "accounts_payable",
                   "intangible_assets"]].rename(columns={"statDate": "report_date"})
    cf_out = cf[["code", "statDate", "pubDate", "net_invest_cash_flow",
                 "net_finance_cash_flow"]].rename(columns={"statDate": "report_date"})
    ind_out = ind[["code", "statDate", "pubDate", "fpit_sue"]].rename(
        columns={"statDate": "report_date"})

    # ⚠ outer：四张表的报告期集合不同（income 151,141 · balance 153,301 · cash_flow 149,456 · indicator 149,457）。
    #   inner 会让「只有某一张表」的报告期整行消失 ⇒ 该表独有的因子覆盖率被凭空压低。
    out = inc_out.merge(bal_out, on=["code", "report_date"], how="outer", suffixes=("", "_bal"))
    out = out.merge(cf_out, on=["code", "report_date"], how="outer", suffixes=("", "_cf"))
    out = out.merge(ind_out, on=["code", "report_date"], how="outer", suffixes=("", "_ind"))

    # ── 比率类（全部在这张合并帧上算：F5/F6/F8/F9/F10/F11/F12 跨 income/balance/cash_flow）──
    # ⚠ 先统一转数值：某张表为空（夹具只有 income / 生产缺某表）时该列会落成 object dtype，
    #   直接做算术/`.abs()` 会抛 TypeError 或静默产出 object 列。
    _RAW = ("total_operating_revenue", "sale_expense", "financial_expense", "investment_income",
            "total_profit", "operating_profit", "operating_cost", "total_assets",
            "cash_equivalents", "total_current_assets", "total_current_liability",
            "accounts_payable", "intangible_assets", "net_invest_cash_flow",
            "net_finance_cash_flow")
    for _c in _RAW:
        if _c in out.columns:
            out[_c] = pd.to_numeric(out[_c], errors="coerce")
        else:
            out[_c] = float("nan")
    tr = out["total_operating_revenue"]
    ta = out["total_assets"]
    tp = out["total_profit"]
    # F5/F6 的利润门槛：|总利润| 必须超过总资产的 1%（且总资产本身有效）。
    profit_ok = (tp.abs() > (_MIN_PROFIT_TO_ASSETS * ta)) & (ta > _MIN_DENOM_YUAN)

    out["fpit_sale_exp_ratio"] = _ratio(out["sale_expense"], tr)          # F3
    out["fpit_fin_exp_ratio"] = _ratio(out["financial_expense"], tr)      # F4（保留符号）
    out["fpit_inv_income_dep"] = (100.0 * out["investment_income"] / tp.abs()).where(profit_ok)   # F5
    out["fpit_nonop_dep"] = (100.0 * (tp - out["operating_profit"]) / tp.abs()).where(profit_ok)  # F6
    out["fpit_cash_ratio"] = _ratio(out["cash_equivalents"], ta)          # F7
    out["fpit_wc_ratio"] = (                                          # F8
        100.0 * (out["total_current_assets"] - out["total_current_liability"]) / ta
    ).where((ta > _MIN_DENOM_YUAN)
            & out["total_current_assets"].notna()
            & out["total_current_liability"].notna())
    out["fpit_ap_days"] = (91.25 * out["accounts_payable"] / out["operating_cost"]).where(   # F9
        out["operating_cost"] > _MIN_DENOM_YUAN)
    out["fpit_intang_ratio"] = _ratio(out["intangible_assets"], ta)        # F10
    out["fpit_icf_ratio"] = _ratio(out["net_invest_cash_flow"], ta)        # F11
    out["fpit_ncf_ratio"] = _ratio(out["net_finance_cash_flow"], ta)       # F12

    # 可用日 = 四张表 pubDate 的**最晚**者 + 1 自然日（实测四者 100.000% 同值，见模块 docstring 口径依据 2）。
    out["avail_date"] = (_max_pubdate(out, ["pubDate", "pubDate_bal", "pubDate_cf", "pubDate_ind"])
                         + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    out = out[["code", "report_date", "avail_date", *COLUMNS]].sort_values(
        ["code", "report_date"]).reset_index(drop=True)
    log("[finance_pit_factors] 报告期面板 %d 行 · 覆盖 %s~%s · 各列非空: %s"
        % (len(out), out["report_date"].min(), out["report_date"].max(),
           " · ".join("%s %d" % (c, int(out[c].notna().sum())) for c in COLUMNS)))
    return out
