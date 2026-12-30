"""因子库 — LLM 研究员可引用的「原子因子」注册表。

每个原子因子是一块预计算积木(LLM 只能引用/组合这些积木, 不能自由写 Python, 安全+快)。
每个因子带三要素:
  - description:     喂给 LLM 的数据字典(它据此提假设)
  - available_since: 该因子底层数据的覆盖起始日(YYYY-MM-DD), 回测器只在覆盖区间内算,
                     否则早期段 turnover=0/NaN 会被当成真信号(今日已踩过的坑)。
  - compute(df, **params) -> Series: 计算函数, 输入长格式 qfq 日线(按 code 分组、date 升序),
                     返回与 df 同 index 的因子值。

无泄露铁律(对应 [[finagent-silent-bug-sweep-20260828]] 的 ML 泄漏):
  - 时间序列统计一律用 .rolling/.shift 只取过去(因果), 严禁全样本 mean/std 回填。
  - 横截面统计一律在同一天内(rank/z-score 只用自己的横截面), 不跨日。
"""

from __future__ import annotations

import pandas as pd
import numpy as np


# ── 数据覆盖起始日(来自 08-29 数据侦察) ──────────────────────────────────────
AVAILABLE_SINCE = {
    # 09-02 回补 10 年(用户指令「所有数据回补10年才为稳妥」): 以下域已扩到 2016。
    # 未扩域: limitup(封板时间仅 1 年)。
    "price":   "2016-01-04",   # stock_daily_qfq 前复权日线(价格/量/换手), 10 年(09-02 回补 2016, min=2016-01-04)
    "valuation": "2016-01-04", # stock_daily_qfq.pe_ttm/pb(tushare daily_basic, 10 年)
    "size": "2016-01-04",      # stock_daily_qfq.total_mv/circ_mv(tushare daily_basic, 10 年)
    "valuation_baostock": "2016-01-04", # ⭐ 2026-10-09 订正(原 "2025-08-01") —— 见下行说明; 死因=value 已证伪(⛔ 与窗口无关)
    # ⭐⭐ 2026-10-09(用户逐字裁「A11 订正 AVAILABLE_SINCE」): 本键的值由 "2025-08-01" 订正为 "2016-01-04"。
    #   一手实测(只读)`valuation_baostock_hist`: MIN(date)=2016-01-04 · MAX=2026-09-23 · 11,270,883 行 ·
    #   ps_ttm/pcf_ncf 两列非空各 = 11,270,883 (100%) ⇒ 与下面 "valuation_baostock_hist" 键同表同跨度 ✓
    #   ⚠ **订正一条旧转述(准则02)**: 旧注写「改它=改已有 44 因子口径」—— 实测**不成立**:
    #     `FACTORS` 共 48 条, 其中 `available_since` **引用本键的只有 2 条**(ps_ttm `:949` · pcf_ncf `:957`);
    #     ⇒ 真爆炸半径 = **2 个因子**(外加「把这两因子放进组合」的下游 —— `composite_available_since()`
    #     = `max(分量)` 会从 2025-08-01 放宽到 2016-01-04 ⇒ 含它们的组合不再被压成 ~1 年, 例 `scripts/k3_pbo_only.py:35-40`)✓
    #   ⚠ 未核: 那个「44」的出处**没找到**(未核) —— ⛔ 本笔不据此判谁错, 只落实测值 ✓
    #   ⚠ 边界: 本笔只改**这个常量**; ⛔ 未跑任何因子 / ⛔ 未写库 / ⛔ 未改 `DEAD_EVIDENCE`
    #     (「理由」那半已由 2026-10-02 与 2026-10-09 两笔另行落地, 见本文件原 09-26/10-01 两段与 factor_registry) ✓
    # ⚠⚠ 2026-09-26 实测订正(竞赛池 A13): 上面那句「仍只 1 年」**已过期**。
    #   按年计数实测: `pb`/`ps_ttm`/`pcf_ncf` 三列自 **2016** 起每年非空行数 = 该年总行数
    #   (2016: 703,658/703,658), 表的 date 范围 2016-01-04 ~ 2026-09-23 = 11,270,883 行。
    #   ⛔ 本轮**不就地改 `valuation_baostock`** —— 它同时喂已有因子 `ps_ttm`/`pcf_ncf`,
    #   改它=改已有 44 个因子的口径(本轮硬约束禁止)。故新增下面这个键只给新因子用,
    #   ⭐ 并把「旧键已过期」立成**独立待办**交用户裁(见 `factor_library` 的 A13 报告)。
    # ⭐⭐ 2026-10-01(账本 `W75` 裁决): ⭐ **「不要放宽窗口」这个结论现在有【实测证据】了, ⛔ 不再只是约束** ——
    #   `factor_registry` 一手读数: `ps_ttm`/`pcf_ncf` 已是 **dead**(note「估值全死(value 已证伪),
    #   源仍仅 1 年(baostock)」——⚠ 其中**「仅 1 年」这半已被本文件上方两段订正证伪**);
    #   ⭐ 而**同表、同宽窗(2016 起)**的兄弟因子 `bm_ttm` / `sp_ttm` **已于 2026-09-26 真测过** ⇒
    #   **FAIL×3、逐 horizon 净 t 全为负**(h5 −2.219/−2.646 · h10 −1.111/−1.474 · h20 −0.645/−0.959) ⇒ **反向** ✓
    #   ⇒ ⭐ 所以**放宽到 2016 救不回这个族** —— 那只会把一个「窄窗下的死」换成一个「宽窗下的死」,
    #   却要动 44 个因子的口径 ⇒ ⭐ **该修的是【理由】而不是【窗口】**: 把两处「源仍仅 1 年」订正为
    #   真实跨度(2016-01-04 起 · 11,270,883 行), 并把主因(`value 已证伪`)**写成唯一理由** ✓
    #   ⚠ 边界: 上面那条推断只到「**兄弟因子 FAIL ⇒ 放宽无望**」, ⛔ 不等于「`ps_ttm`/`pcf_ncf` 已重跑过」✓
    # ⭐⭐⭐ 2026-10-02(只读一手实测 · `scripts/_a11_wide_value_readonly.py`): 上面那条【边界】已消除 ——
    #   **`ps_ttm` / `pcf_ncf` 本体已在宽窗(2016-01-04 起)真跑**(同口径: dir=low · 中性化 sector,size · sel=10% · entry_lag=1):
    #   `ps_ttm` 净 t = −2.62 / −1.51 / −0.97 · `pcf_ncf` 净 t = −3.85 / −2.19 / −1.51 (h5/10/20) ⇒ **两者均 FAIL×3** ✓
    #   ⇒ ⭐ 即「放宽救不回该族」由【推断】升级为【实测】; ⛔ 本笔**纯注释**, 未动任何声明值 / note / 库 ✓
    #   ⚠ 新边界: `pcf_ncf` 非空率仅 0.5229(`_positive_only` 丢弃负现金流公司) ⇒ 该结论只覆盖【正 PCF 子集】;
    #     且全族结论只到「**单因子十分位多头**这一口径」, ⛔ 不等于「估值维度已死」(见 factor-composite-framework 三级判决) ✓
    #   ⚠ 另记(⚠ 待裁 · ⛔ 本笔未改): `sp_ttm`/`bm_ttm`/`bm_lf`/`ev_ebit_lyr` 4 条 note 拿 |t|<3 的负号写「⇒ 反向」,
    #     按统计口径应写「未测得正 alpha(方向为负, 不显著)」—— 它们同时存在于生产库 note 中, 改动须连库 ⇒ 留待裁 ✓
    "valuation_baostock_hist": "2016-01-04", # 同表, 仅新因子(bm_ttm/sp_ttm)引用
    # ths_income_statements + ths_balance_sheets 的**年报**口径。实测可用期 2021Q3 ~ 2025Q2
    # (矩阵: 2021 Q3 起 3,284 行; 2025 Q3 仅 9 行) ⇒ ⛔ 不是 10 年因子。取 2021-09-30 为起点。
    "ths_annual": "2021-09-30",
    "moneyflow": "2016-01-04", # money_flow_daily, 已回补 10 年(新浪 zjlrqs, 09-07 backfill_money_flow_sina 完成)
    "dragontiger": "2016-01-04",  # dragon_tiger_seat, 10 年(09-02 回补 2016)
    "blocktrade": "2016-01-04",   # block_trades 大宗交易, 10 年(min=2016-01-04, 09-10 侦察 58 万行)
    "sector": "2016-01-04",       # stocks.industry_sw_l1(申万一级, 当前快照无历史PIT) + price
    "limitup": "2025-08-14",   # limitup_seal(封板时间), 1 年
    "insider": "2016-01-04",   # insider_trades 股东增减持(tushare, 10 年, min=2016-01-01)
    "fundamental": "2016-04-30",  # fundamental_indicators(2016-03-31 首份报告; PIT=优先真实披露日 pub_date+1, 无 pub_date 回退法定截止 04-30; 保守用 04-30 作起始下限不追早披露 alpha)
    "analyst": "2016-01-04",   # analyst_rating 研报评级(巨潮, 10 年, min=2016-01-01; 目标价仍仅近期研报有)
    "holder": "2016-01-04",    # holder_number 股东户数(tushare stk_holdernumber, 全历史但受价格 2016 下限约束)
    # finance_pit(zzshare PIT 快照, 43 个 as-of: 2016-03-31 ~ 2026-09-30)。⚠ 快照最早 2016-03-31,
    # 但每个快照都带**历史**报告期(最早 2005-03-31) ⇒ 价格面板起点(2016-01-04)当天就能取到 2015 年报。
    # 实测：报告期面板 153,384 行, 其中 2016 年起的 sq_rev_yoy 可算 129,212 组(100% 落在 2016+)。
    "finance_pit": "2016-01-04",
    # ⭐ `fpit_sue`(F13) 单列一个起点, ⛔ 不复用上面的 2016-01-04:
    #   它需要 `t, t−4, t−8, t−12, t−16` **五个同季点**才可算 ⇒ 起点由**实测**定, ⛔ 不是推算。
    #   2026-10-31 在生产库上跑 `load_pit_panel`（只读）实测：`fpit_sue` 的**第一个非空报告期 = 2018-09-30**
    #   （2018Q3 1,383 个 / 2018Q4 423 个；2018Q1/Q2 为 0）⇒ `indicator.eps` 的实际起点约 2014Q3。
    #   ⚠ 勘察报告 §3 当时写「最早约 2020Q1」是**按 eps 从 2016 起推算**的 —— **已被这次实测推翻**（准则02）。
    #   若沿用 2016-01-04, 回测会把 2016–2018Q2 的全 NaN 段读成「该因子在那几年没有区分度」
    #   (那是**结构性不可算**, ⛔ 不是「值不值得看」的问题)。详见 `finance_pit_factors` 模块 docstring。
    "finance_pit_sue": "2018-09-30",
}


# ── 计算辅助 ────────────────────────────────────────────────────────────────

def _ret(df: pd.DataFrame, days: int) -> pd.Series:
    """N 日价格收益率 close/close.shift(days)-1, 每股内部前向因果。"""
    g = df.groupby("code", sort=False)["close"]
    return g.shift(0) / g.shift(days) - 1.0


def _market_mean(s: pd.Series, df: pd.DataFrame) -> pd.Series:
    """把每股序列对齐到日期, 计算该日横截面等权均值(市场基准)。

    保留 df 的 index(而非 RangeIndex), 否则与 r(带 df index) 相减时错位。
    """
    tmp = pd.DataFrame({"date": df["date"].values, "v": s.values}, index=df.index)
    return tmp.groupby("date")["v"].transform("mean")


def _rel_ret(df: pd.DataFrame, days: int) -> pd.Series:
    """N 日相对强弱 = 个股收益 - 当日全市场等权均值收益。"""
    r = _ret(df, days)
    return r - _market_mean(r, df)


def _sector_ret(df: pd.DataFrame, days: int) -> pd.Series:
    """板块等权动量 = 个股所属申万一级行业的 N 日等权收益(广播回个股)。

    分类因子(板块因子): 把「板块相对强弱」从板块级广播到个股级, 供横截面选股(做多强势板块的
    个股)。行业分类用 stocks.industry_sw_l1(当前快照, 无历史 PIT, 退市/无行业股=NaN 不进横截面)。
    """
    r = _ret(df, days)
    ind = df["industry"].where(df["industry"] != "未知")
    tmp = pd.DataFrame({"date": df["date"].values, "ind": ind.values, "v": r.values},
                       index=df.index)
    return tmp.groupby(["date", "ind"])["v"].transform("mean")


def _sector_rel_ret(df: pd.DataFrame, days: int) -> pd.Series:
    """板块内相对强弱 = 个股 N 日收益 - 同板块等权 N 日收益(板块优化选股)。

    用户 08-27 反思「选对板块选错股」的核心: 系统缺「板块内横截面 alpha」。个股跑赢/跑输同板块
    (而非全市场) 才是纯选股能力, 与板块轮动(板块动量)正交。已按构造去板块均值 = 天然板块中性。
    行业分类用 stocks.industry_sw_l1(当前快照), 无行业股=NaN 不进横截面。
    """
    r = _ret(df, days)
    ind = df["industry"].where(df["industry"] != "未知")
    tmp = pd.DataFrame({"date": df["date"].values, "ind": ind.values, "v": r.values},
                       index=df.index)
    sec_mean = tmp.groupby(["date", "ind"])["v"].transform("mean")
    return r - sec_mean


def _turnover_avg(df: pd.DataFrame, days: int) -> pd.Series:
    """N 日均换手率(活跃度)。"""
    return df.groupby("code", sort=False)["turnover"].transform(
        lambda s: s.rolling(days, min_periods=1).mean())


def _turnover_zscore(df: pd.DataFrame, days: int) -> pd.Series:
    """换手率相对自身 N 日历史的 z-score(量能异动), 因果(rolling 只用过去)。"""
    def _z(s: pd.Series) -> pd.Series:
        m = s.rolling(days, min_periods=days // 2).mean()
        sd = s.rolling(days, min_periods=days // 2).std()
        out = (s - m) / sd.replace(0, np.nan)
        return out
    return df.groupby("code", sort=False)["turnover"].transform(_z)


def _vol_ratio(df: pd.DataFrame, days: int) -> pd.Series:
    """N 日量比 = 近 N 日均量 / 近 60 日均量(放量)。"""
    v = df.groupby("code", sort=False)["volume"]
    short = v.transform(lambda s: s.rolling(days, min_periods=1).mean())
    long_ = v.transform(lambda s: s.rolling(60, min_periods=1).mean())
    return short / long_.replace(0, np.nan)


def _close_pos(df: pd.DataFrame, days: int) -> pd.Series:
    """收盘价在 N 日高低区间的相对位置(趋势强弱: 1=创新高, 0=创新低)。"""
    g = df.groupby("code", sort=False)
    hi = g["high"].transform(lambda s: s.rolling(days, min_periods=1).max())
    lo = g["low"].transform(lambda s: s.rolling(days, min_periods=1).min())
    rng = (hi - lo).replace(0, np.nan)
    return (df["close"] - lo) / rng


def _ret_vol(df: pd.DataFrame, days: int) -> pd.Series:
    """N 日风险调整收益 = N 日收益 / N 日收益标准差(动量质量)。"""
    r = _ret(df, days)
    sd = df.groupby("code", sort=False)["change_pct"].transform(
        lambda s: s.rolling(days, min_periods=days // 2).std()).replace(0, np.nan)
    return r / (sd / 100.0 + 1e-9)


def _gap(df: pd.DataFrame) -> pd.Series:
    """开盘跳空 gap = open/昨收(pre_close) - 1。负=低开, 正=高开。

    昨收用 stock_daily_qfq.pre_close(前复权昨收, 除权日口径正确; 勿用 close.shift(1)——
    后者跨复权基准在除权日会现假跳空, 已实测 12,438 行差异)。开盘价 09:25 集合竞价即知,
    当日开盘即可入场(回测器 entry_lag=0), 无 look-ahead。
    direction='low' 做多低开(负 gap 最大者) = 低开高走/低吸假设(海通/西部: 避开隔夜)。
    """
    pc = df["pre_close"].where(df["pre_close"] > 0)
    return df["open"] / pc - 1.0


def _positive_only(s: pd.Series) -> pd.Series:
    """估值比率只保留正值: 负 PE(亏损)/负 PB(资不抵债)/负 PCF(无现金流)不是「便宜」, 是「亏损」,
    若当低值=便宜会被误买亏损股, 故置 NaN 排除。"""
    return s.where(s > 0)


def _pe_ttm(df: pd.DataFrame) -> pd.Series:
    """滚动市盈率(股价/近12月每股收益)。低=便宜(价值)。负=亏损, 已排除。"""
    return _positive_only(df["pe_ttm"])


def _pb(df: pd.DataFrame) -> pd.Series:
    """市净率(股价/每股净资产)。低=便宜(价值)。负=资不抵债, 已排除。"""
    return _positive_only(df["pb"])


def _ps_ttm(df: pd.DataFrame) -> pd.Series:
    """市销率(股价/近12月每股营收)。低=便宜(价值)。"""
    return _positive_only(df["ps_ttm"])


def _pcf_ncf(df: pd.DataFrame) -> pd.Series:
    """市现率(股价/每股经营现金流)。低=便宜(价值)。负=无现金流, 已排除。"""
    return _positive_only(df["pcf_ncf"])


def _size(df: pd.DataFrame) -> pd.Series:
    """总市值 size 因子(万元, tushare daily_basic 口径)。低=小市值(小盘溢价), 高=大盘股。

    用 total_mv(总市值=学术 size 口径)而非 circ_mv(流通市值); 负/零(不应出现)置 NaN。
    横截面 rank 下 log 与否不变, 故直接返回原始市值, 方向 direction='low' = 做多小盘。
    """
    return df["total_mv"].where(df["total_mv"] > 0)


def _dt_inst_net(df: pd.DataFrame, days: int) -> pd.Series:
    """龙虎榜机构席位净买入强度 = 近 N 日机构专用席位净买入额(滞后1日) / 近 N 日成交额。

    look-ahead 铁律: 龙虎榜盘后(晚间)发布, 信号日 t 收盘时只见 t-1 的龙虎榜,
    故机构净买额整体 shift(1), 再 rolling 求和 → 分子只含 [t-N, t-1] 的机构净买,
    全部在 t 收盘前已知。分母 amount(成交额) 虽收盘即知, 但也 shift(1) → 分母覆盖
    同窗口 [t-N, t-1], 比值才是「同一窗口」的净买入/成交额(#312 窗口错位修复: 原分母
    rolling 覆盖 [t-N+1, t] 与分子错位 1 天, 使比值不是同窗口强度)。
    机构净买额(元)/成交额(元) 量纲一致 → 主力净流入占比的龙虎榜版(资金承接/出货)。
    PIT mode="ratio"(见 factor_backtester._available_date): 事件日(龙虎榜)恒为交易日, shift(1) 即正确。

    稀疏口径: 分子 min_periods=1 → 近 N 日无任何机构席位的股票得 NaN(不进横截面),
    只在「近 N 日上过龙虎榜且有机构席位」的股票子集内做横截面 rank。
    """
    g = df.groupby("code", sort=False)
    num = g["inst_net"].transform(lambda s: s.shift(1).rolling(days, min_periods=1).sum())
    den = g["amount"].transform(lambda s: s.shift(1).rolling(days, min_periods=days // 2).sum())
    return num / den.replace(0, np.nan)


def _insider_net(df: pd.DataFrame, days: int) -> pd.Series:
    """股东增减持净强度 = 近 N 日净增持比例(增持-减持变动比例%之和)。

    look-ahead 铁律: 增减持公告日(ann_date)盘后出, _load_qfq 已用 _available_date 把
    insider_net 列映射到「次日可用」(列值 at t = 公告日 t-1 的事件), 故此处不 shift(1),
    直接 rolling → 因子[t] 只用 [t-N, t-1] 的公告(与 dt_inst_net 的 shift(1) 等价, 口径已统一)。
    insider_net 按 (code,date) 聚合为净 signed change_ratio(%): IN增持=+, DE减持=-。
    PIT mode="event"(见 factor_backtester._available_date): ann_date 可为非交易日(17.66%), 加载层已映射次日。
    分子 min_periods=1 → 近 N 日无增减持披露的股票得 NaN(不进横截面),
    只在「近期有增减持披露」子集内 rank(稀疏, 类似龙虎榜子集)。
    """
    g = df.groupby("code", sort=False)
    return g["insider_net"].transform(lambda s: s.rolling(days, min_periods=1).sum())


def _block_premium(df: pd.DataFrame, days: int) -> pd.Series:
    """大宗交易折溢价率 = 近 N 日 deal_amt 加权平均折溢价率(滞后 1 日)。

    look-ahead 铁律: 大宗交易 15:00-15:30 收盘后成交、晚间披露(created_at 18:30) →
    同龙虎榜 shift(1), 信号日 t 只用 [t-N, t-1] 的大宗交易。block_wp=折溢价率×成交额、
    block_amt=成交额 已在 _load_qfq 按 (code,date) 聚合(源表重复行已去重, 转债/基金/B股已剔除)。
    正=近 N 日溢价成交(买方高于收盘价吸筹, 看多); 负=折价成交(卖方接受折价套现, 看空)。
    分子 min_periods=1 → 近 N 日无大宗交易的股票得 NaN(不进横截面), 只在「近期有大宗交易」子集 rank。
    PIT mode="ratio"(见 factor_backtester._available_date): 事件日(大宗)恒为交易日, shift(1) 即正确。
    """
    g = df.groupby("code", sort=False)
    num = g["block_wp"].transform(lambda s: s.shift(1).rolling(days, min_periods=1).sum())
    den = g["block_amt"].transform(lambda s: s.shift(1).rolling(days, min_periods=1).sum())
    return num / den.replace(0, np.nan)


def _block_inst_net(df: pd.DataFrame, days: int) -> pd.Series:
    """大宗交易机构专用净买入强度 = 近 N 日机构专用净买入额(滞后1日) / 近 N 日成交额。

    look-ahead 铁律: 与 dt_inst_net(龙虎榜机构席位) 完全同构 —— 大宗交易盘后披露, 机构专用
    净买额整体 shift(1), 分母 amount 同样 shift(1) 使分子分母同窗口(#312 窗口错位修复)。
    block_inst_net 已在 _load_qfq 按 (code,date) 聚合为「机构专用买方额 - 机构专用卖方额」(元)。
    正=机构专用近 N 日通过大宗承接(净买入), 负=机构出货(净卖出)。分子 min_periods=1 → 近 N 日
    无机构专用大宗交易的股票 NaN(不进横截面)。检验「机构净买入」信号是否从龙虎榜通道泛化到场外大宗通道。
    PIT mode="ratio"(见 factor_backtester._available_date): 事件日(大宗)恒为交易日, shift(1) 即正确。
    """
    g = df.groupby("code", sort=False)
    num = g["block_inst_net"].transform(lambda s: s.shift(1).rolling(days, min_periods=1).sum())
    den = g["amount"].transform(lambda s: s.shift(1).rolling(days, min_periods=days // 2).sum())
    return num / den.replace(0, np.nan)


def _main_net_flow(df: pd.DataFrame, days: int) -> pd.Series:
    """主力净流入强度 = 近 N 日主力净流入占比(%)的均值。

    主力=超大单+大单; main_net 已是「净流入额/成交额×100」的比例, 无需再除 amount。
    资金流向盘后即知(当日收盘已确定), 无 look-ahead, 无需 shift(区别于龙虎榜盘后发布)。
    高=近 N 日主力持续净流入(资金承接), 低=净流出(资金撤离)。稠密信号(全股票每日有值)。
    """
    return df.groupby("code", sort=False)["main_net"].transform(
        lambda s: s.rolling(days, min_periods=1).mean())


def _super_large_flow(df: pd.DataFrame, days: int) -> pd.Series:
    """超大单净流入强度 = 近 N 日超大单净流入占比(%)的均值。

    超大单=最粗粒度成交(偏机构/大资金), 比主力(含大单)信号更强但更稀疏。
    高=近 N 日超大单持续净流入。
    """
    return df.groupby("code", sort=False)["super_large"].transform(
        lambda s: s.rolling(days, min_periods=1).mean())


# ── 基本面因子(报告期, as-of join 已在 _load_qfq 做点-in-time 滞后) ───────────

def _roe(df: pd.DataFrame) -> pd.Series:
    """净资产收益率 ROE(最新已知财报)。高=盈利质量好(质量股)。"""
    return df["roe_avg"]


def _roa(df: pd.DataFrame) -> pd.Series:
    """总资产净利润率 ROA(最新已知财报)。高=资产运用效率高(质量)。"""
    return df["roa"]


def _net_margin(df: pd.DataFrame) -> pd.Series:
    """销售净利率%(最新已知财报)。高=盈利能力强(质量)。"""
    return df["net_margin"]


def _revenue_growth(df: pd.DataFrame) -> pd.Series:
    """主营业务收入增长率%同比(最新已知财报)。高=成长股。"""
    return df["revenue_growth"]


def _profit_growth(df: pd.DataFrame) -> pd.Series:
    """净利润增长率%同比(最新已知财报)。高=盈利成长。"""
    return df["profit_growth"]


def _debt_to_asset(df: pd.DataFrame) -> pd.Series:
    """资产负债率%(最新已知财报)。高=高杠杆(风险), 低=财务稳健(质量)。"""
    return df["debt_to_asset"]


# ── finance_pit 派生因子(丙 · 2026-10-31 · A3 步骤 3) ──────────────────────
# 来源: `src/agent/finance_pit_factors.py`(报告期层面算好 + PIT as-of join 到日频)。
# 三列的**口径陷阱**逐条写在那边的模块 docstring 里, 这里只写「因子是什么」。

def _fpit_sq_rev_yoy(df: pd.DataFrame) -> pd.Series:
    """单季营收同比 %: 剔除 YTD 平滑后的季度级营收动量。高=单季营收同比高增(成长)。

    ## ⚠⚠ 订正(2026-10-31)：本列**大部分**与 `revenue_growth` 同序, ⛔ 不是「新信息」

    旧版本节与 `FACTORS` 描述曾写「相关仅 0.289 ⇒ 是**新增**的季度动量信息」。
    ⭐ **那句话已被勘察报告 §5.11 自己作废**(「0.289 在 pooled、分季度、分年度、逐期横截面四种口径下
    都复现不出来, 判定为旧测量错误」), 而我在写代码时**引了已作废的那一版** —— 这正是
    「引某一节前先读晚于它的节」那条规矩没执行的现场。

    ⭐ **但「用哪个尺子判新不新」这一步, 报告和我一开始都错了两次**, 现按四种口径实测归位
    (`logs/tmp/probe_f1_caliber_20261031.py`, 环境变量版见同目录 `verify_bing_wiring_20261031.log`):

    | 口径 | 读数 | 能不能拿来判「是不是新信息」 |
    |---|---|---|
    | ① pooled(全部年份, n=126,310) Pearson | **0.9517** / winsor 0.8766 / Spearman 0.8677 | ⛔ **不能** —— 混了 4 个季度, 其中 Q1 是恒等式(占 32% 观测) |
    | ② 分季度 pooled Pearson | Q1 **1.0000** · Q2 0.9569 · Q3 0.5348 · Q4 0.6486 | ⛔ **不能** —— 仍是**跨年**池化, 年份间增长率中位数漂移会制造辛普森悖论 |
    | ③ 分年度 pooled | 2018 **0.9996** · 2020 0.6476 · 2024 **0.2934** · 2025 0.9978 | ⛔ **不能** —— 同样每年漂, 且它正是 0.289 那个数**局部**能冒出来的地方 |
    | ⭐ ④ **逐期横截面**(每个 report_date 内部再按季度汇总) | 见下表 | ✅ **能** —— 回测每期就在一个横截面里排序 |

    口径④(报告期层面, 每期 ≥200 只, 共 40 期):

    | 季度 | 期数 | Pearson 均值 | Spearman 均值 | ⭐ **top-10% 名单重合(均值/最低)** |
    |---|---|---|---|---|
    | Q1 (03-31) | 10 | **+0.9997** | 0.9923 | **0.985 / 0.978** |
    | Q2 (06-30) | 10 | +0.8883 | 0.8650 | **0.741 / 0.689** |
    | Q3 (09-30) | 10 | +0.7587 | 0.7603 | **0.646 / 0.609** |
    | Q4 (12-31) | 10 | +0.7669 | 0.6633 | **0.579 / 0.500** |

    日频面板上(每 5 个交易日抽 1 天, n=1,887,363): Pearson 0.9080 · Spearman 0.8587 ·
    **逐日 top-10% 名单重合 77.2%(最低 58.9%)**。

    ⇒ **结论**: Q1 与 `revenue_growth` **是同一个式子**(985/1000 只选股相同, ⛔ 不是「发现」,
      是数学恒等: Q1 的 YTD 就是单季); **真正的新排序只在 Q2/Q3**(约 26%/35% 的选股不同),
      而 Q4 结构性缺失、只占 5.26% 观测, 用不上。
    ⚠ 所以本列**不是**一个独立的新因子类别; 它的唯一支点是 **Q2/Q3 的单季口径**,
      而这要**在回测里与 revenue_growth 正交化后**才谈得上 —— ⛔ 不能靠 `independent_factor_count()`
      把它算成 +1 个独立假设。⭐ **已登记进
      `NON_INDEPENDENT_FACTORS["fpit_sq_rev_yoy"] -> "revenue_growth"`**(判据=假设同源, 与 bm_lf/bm_ttm 同构,
      本表**不用**重合率阈值 —— bm_lf 只有 0.826 也照样登记)。本批三个因子里**只有它**被这样处理
      (另两列在 29 列里**没有**对应物)。

    ⚠ `t−4` 基数为负/缺失 → NaN; Q4/年报结构性缺失 ⇒ 实质是 Q1–Q3 因子(见模块 docstring)。
    """
    return df["fpit_sq_rev_yoy"]


def _fpit_sale_exp_ratio(df: pd.DataFrame) -> pd.Series:
    """单季销售费用率 %: 销售效率 / 渠道成本。低=获客更省(效率高), 高=费用投放重。

    ⚠ 跨行业量级差极大(实测行业中位 有色金属 0.3% → 美容护理 22.1%) ⇒ **必须行业中性化**再看。
    ⚠ 银行/保险不披露销售费用 ⇒ 整段 NaN, ⛔ 不是 0。
    """
    return df["fpit_sale_exp_ratio"]


def _fpit_cash_ratio(df: pd.DataFrame) -> pd.Series:
    """货币资金/总资产 %: 流动性 / 财务弹性。高=现金厚(抗冲击、困境风险低)。

    ⚠ 金融业「货币资金」含存放央行/拆借, 与制造业不可比 ⇒ 需行业中性化或剔除金融。
    ⚠ 强季节性(年末回款) ⇒ 跨时点比较宜用同季或行业分位。
    """
    return df["fpit_cash_ratio"]


# ── finance_pit 派生(第二批 10 个 · 丙 · 2026-10-31) ────────────────────────
# ⚠ 汇总口径(逐条见 `src/agent/finance_pit_factors.py` 的模块 docstring):
#   ① `income`/`cash_flow` 的金额是**单季**(⛔ 不是 YTD), 所以同比一律比 `t−4`, 不做 YTD 差分;
#   ② Q4/年报**结构性缺失**(每个 as_of 只返回最新一期) ⇒ 同比类实质是 Q1–Q3 因子,
#      点存量类在年报季沿用 Q3 值(陈旧 3 个月, ⛔ 不是前视);
#   ③ `indicator.inc_*_annual` 实测是**环比**(与 QoQ r=0.998), ⛔ 不是同比;
#   ④ 全部**未做** winsorize 与**行业中性化** —— 那两件事会改变横截面排名, 属回测口径, 见模块 docstring。
# ⚠⚠ 十个都**没回测过**, description 里的经济含义是先验。

def _fpit_sq_np_yoy(df: pd.DataFrame) -> pd.Series:
    """单季归母净利同比 %: 100×(本季归母净利/上年同季−1)。高=单季盈利动量强。

    ⚠ 上年同季归母净利 ≤0 → NaN(负基数同比无经济意义)。
    """
    return df["fpit_sq_np_yoy"]


def _fpit_fin_exp_ratio(df: pd.DataFrame) -> pd.Series:
    """财务费用率 %: 100×财务费用/营业总收入(**保留符号**)。低=利息负担轻; 负值=净利息收入。

    ⛔ 禁止取绝对值 —— 符号本身就是经济含义(现金充裕 vs 债务侵蚀)。
    """
    return df["fpit_fin_exp_ratio"]


def _fpit_inv_income_dep(df: pd.DataFrame) -> pd.Series:
    """投资收益依赖度 %: 100×投资收益/|利润总额|。低=利润更靠主业(盈余质量好)。

    ⚠ 分母门槛:|利润总额| > 0.01×总资产, 否则占比爆到无意义 → NaN。
    """
    return df["fpit_inv_income_dep"]


def _fpit_nonop_dep(df: pd.DataFrame) -> pd.Series:
    """营业外依赖度 %: 100×(利润总额−营业利润)/|利润总额|。低=利润不含补助/处置损益。

    ⚠ 同一分母门槛。⚠ 金融业该式≈0, 无区分度。
    """
    return df["fpit_nonop_dep"]


def _fpit_wc_ratio(df: pd.DataFrame) -> pd.Series:
    """净营运资本/总资产 %: 100×(流动资产−流动负债)/总资产。高=短期缓冲厚。

    ⚠ 银行/非银不披露流动/非流动划分 → 整段 NaN(⛔ 不是 0)。
    """
    return df["fpit_wc_ratio"]


def _fpit_ap_days(df: pd.DataFrame) -> pd.Series:
    """应付账款周转天数: 91.25×应付账款/营业成本(单季成本折 91.25 天)。高=占用上游资金能力强。

    ⚠ 高也可能是支付困难 ⇒ 方向非单调, 需与现金流/信用事件联看。
    """
    return df["fpit_ap_days"]


def _fpit_intang_ratio(df: pd.DataFrame) -> pd.Series:
    """无形资产/总资产 %: 100×无形资产/总资产。低=资产更「硬」(摊销/减值压力小)。

    ⚠ 中国报表的无形资产大量是**土地使用权**(公用事业/地产), 不是技术资产 ⇒ 必须行业内看。
    """
    return df["fpit_intang_ratio"]


def _fpit_icf_ratio(df: pd.DataFrame) -> pd.Series:
    """投资活动现金流/总资产 %: 100×投资活动净现金流/总资产(负=净流出)。低=扩张更克制。

    ⚠ 单季极不平滑(并购/理财到期) ⇒ 噪声大。⚠ 金融业的投资现金流主要是证券投资, 不可比。
    """
    return df["fpit_icf_ratio"]


def _fpit_ncf_ratio(df: pd.DataFrame) -> pd.Series:
    """筹资活动现金流/总资产 %: 100×筹资活动净现金流/总资产。低=更少靠外部输血。

    ⚠ 分红与借款混在同一净额里 ⇒ 高分红公司也会显示为净流出。
    """
    return df["fpit_ncf_ratio"]


def _fpit_sue(df: pd.DataFrame) -> pd.Series:
    """标准化预期外盈余 SUE: (eps_t−eps_{t−4}) / std(过去 4 个同季差分)。高=正向盈余意外(PEAD)。

    ⚠ 需要 t..t−16 五个同季点 ⇒ **实测**第一个非空报告期 = 2018-09-30(⛔ 不是推算的 2020Q1);
    σ<0.01 元或同季差分<3 个 → NaN。
    """
    return df["fpit_sue"]


# ── 研报评级/目标价因子(妙想 MCP 家族1, 稀疏机构事件) ─────────────────────

def _analyst_rating(df: pd.DataFrame) -> pd.Series:
    """研报评级共识分(1=买入..5=卖出, 越低越看多, 已前向填充至最新研报)。

    低=分析师最看多(analyst revision drift 稀疏事件, 同 dt_inst_net 龙虎榜家族)。
    无研报覆盖的股票为 NaN(不进横截面)。
    """
    return df["analyst_score"]


def _analyst_upside(df: pd.DataFrame) -> pd.Series:
    """研报目标价上行空间 = (目标最高价 − 现价)/现价(已前向填充)。高=分析师预期涨幅大。

    分母用 close_nom(未复权), 与目标价 max_price(未复权)同坐标系; 用 qfq close(前复权)会
    高估高股息/早期年份上行空间(复权口径错配, 09-04 修复, 见 [[finagent-analyst-upside-coverage]])。
    目标价覆盖 18-33%(巨潮源 2016-2026 均有)。
    """
    tp = df["analyst_tp"].where(df["analyst_tp"] > 0)
    return (tp - df["close_nom"]) / df["close_nom"]


def _holder_change(df: pd.DataFrame) -> pd.Series:
    """股东户数变化率(筹码集中度): (最新披露户数/上一披露户数 − 1), ann_date PIT 前向填充。

    负=户数减少=筹码集中(主力吸筹看多), 正=户数增加=筹码分散(派发)。
    已在 _load_qfq 按 ann_date(公告日,盘后)→signal_date(首个≥ann_date交易日) as-of join 前向填充;
    首份披露无前值=NaN(不进横截面), 无披露的股票=NaN。
    """
    return df["holder_change"]


def _rating_upgrade(df: pd.DataFrame, days: int) -> pd.Series:
    """近 N 日研报评级调高次数(analyst revision drift 稀疏机构事件, 妙想家族1)。

    高=近期被分析师上调评级最多(做多)。事件落在 signal_date(盘后发布→次日交易日, 已对齐), 因子近 N 日滚动求和;
    factor 的 forward 收益=次日开盘买, 天然对齐「盘后发布→次日可买」无 look-ahead。
    无调高事件=0(非缺失), 多数股票=0 → 做多高值组选中「近期有调高」的稀疏子集。
    """
    g = df.groupby("code", sort=False)
    return g["upgrade"].transform(lambda s: s.rolling(days, min_periods=1).sum())


# ── 广发金工扩展(09-03) ───────────────────────────────────────────────────

def _moneyflow_surge(df: pd.DataFrame, days: int) -> pd.Series:
    """主力净流入突变 = main_net 相对自身近 N 日历史的 z-score(因果 rolling 只用过去)。

    区别于 main_net_flow(近 N 日均值=水平, 已证伪=追高马甲 [[finagent-moneyflow-factor-dead]]):
    突变捕捉「今日净流入相对自身基线突然放大」的冲击分量 —— 广发金工口径是突变而非水平。
    正=今日主力净流入异常放大(疑似机构进场早期), 负=异常流出。数据源 money_flow_daily
    (2024-01 起 2.6 年, 10 年回补在跑), 盘后即知无 look-ahead。
    """
    def _z(s: pd.Series) -> pd.Series:
        m = s.rolling(days, min_periods=days // 2).mean()
        sd = s.rolling(days, min_periods=days // 2).std()
        return (s - m) / sd.replace(0, np.nan)
    return df.groupby("code", sort=False)["main_net"].transform(_z)


def _smart_analyst(df: pd.DataFrame, days: int) -> pd.Series:
    """聪明钱×分析师确认 = 龙虎榜机构净买入强度 × 分析师看多度。

    机构净买入 = _dt_inst_net(滞后1日, 稀疏子集); 分析师看多度 = 3 − analyst_score
    (1=买入..5=卖出, 前向填充), 映射到 [-2,+2](强买+2/中性0/卖出-2), 无研报覆盖=NaN(剔除)。
    乘积为正 = 机构真金白银买入 且 分析师背书(双确认); 为负 = 机构卖 或 分析师看空。
    覆盖 = dt_inst_net ∩ 分析师覆盖, 比单一 dt_inst_net 更窄 → 若 t 不升则交互无增量
    (广发「聪明钱×分析师」的诚实检验: 双确认是否放大最强单因子 dt_inst_net)。
    """
    inst = _dt_inst_net(df, days)
    bull = (3.0 - df["analyst_score"]).where(df["analyst_score"].notna())
    return inst * bull


# ── 研究轨因子(09-19 从 scripts/run_researched_factors.py 迁入) ──────────────
# 来源: 2026-09-12 两路研究(中文量化社区地毯 + GitHub/qlib/worldquant 社区), 过滤掉 28 个
# 已死因子后的共识新机制。原实现在 `scripts/run_researched_factors.py` 里 ⇒ **库外因子**:
# 只被那个脚本看得见, `compute_factor`/`factor_researcher`/`param_tuner`/闸门/登记簿全都
# 够不着(第 7 个「双实现」)。09-19 迁到此处作**单一实现处**, 脚本改为 import。
#
# 手写因果代码(非 LLM 生成), 按无泄露铁律直接写 trailing rolling, 不经沙箱; 但过
# `backtest_generated` 全闸门(PBO/permutation/DSR 去膨胀/覆盖/缺失机制/数据契约/NW-t),
# 与手写因子**同审判**(防过拟合核心)。
#
# ⚠ 单位口径已核(`scripts/backfill_fundamental_indicators.py` 列定义 + 茅台/平安抽检):
#   operating_margin / asset_growth / equity_growth = **%**(茅台 67.71 / 5.75 / 5.20)
#   current_ratio / quick_ratio                    = **倍**(茅台 5.59 / 4.28)
#   eps_diluted / bvps / ocfps                     = **元/股**(茅台 36.82 / 209.66 / 56.55)
#   amount = **元**(600519: 24.89万手×1257.12≈31.3亿), change_pct = **%**
#
# ⚠ `_market_mean` 复用库内既有那个(签名 `(s, df)`), **不另加一份** —— 脚本原版
#   `(df, s)` 只差参数序与 `np.asarray` 转换, 语义等价。
#
# ── 因子画像(实证) · 2026-09-12 旧口径实测, **现行口径待重跑** ────────────────
# 用户 2026-09-19 指示：「都是入库先…除非你是**测量发现挖掘这些因子的优势、劣势、特点**」。
# ⇒ **不记二值「死/活」，记画像。** 数据源 = `generated_factors/researched_run.log`(已落盘)。
#
# ⚠⚠ **口径警示(承重)**：那次跑的闸名是 `DSR>=0.95(去膨胀,T=184..194)` = **已被 09-17 修掉的
#   全局单调计数器**(逐行不同)；成本 = 09-05 修复版(BASE 0.001)，**早于 09-16 印花税时段分档**
#   (`BASE_COST_PRE=0.0015`)。⇒ **两个口径此后都变过**，按 `work-style-flip-same-caliber`：
#   跨口径两数只能叫**口径变化**，不是结论。**⇒ 下表是「旧口径画像」，不是现行判决。**
#   方向也不单向：DSR 的 T 190→44 = **放松**；2016-2023 段成本 0.001→0.0015 = **收紧** ⇒ 净效果不可推。
#   ⇒ **已由下方 v2 表接续**（v2 是 09-20 01:03 那次重跑）；而 **v2 自身在 09-20 16:0x 又被闸门改动追过**
#     ⇒ **真正的「现行口径」要等 v3**。两张表都**保留不删**（分层，不删除）。
#
# | 因子 | dir | test_t | 成本后净额 | 覆盖 | 失败闸门数 | **死法(画像)** |
# |---|---|---|---|---|---|---|
# | `amihud_illiq`     | high | **+2.07** | −0.0024 | 0.998 | **2(最少)** | **仅败成本+DSR**——原始超额显著，非方向错 |
# | `idio_skewness`    | low  | +1.79 | −0.0016 | 0.998 | 3 | **接近**(t 逼近 2) |
# | `idio_vol`         | low  | +0.54 | −0.0032 | 0.998 | 4 | **单变量不显著**，但 FM 回归控市值/行业后 IC t=**−9.08**(本项目最强) |
# | `current_ratio`    | high | +0.07 | −0.0030 | 0.977 | 5 | 无信号 |
# | `quick_ratio`      | high | +0.05 | −0.0030 | 0.977 | 5 | 无信号 |
# | `max_ret_20`       | low  | −0.13 | −0.0033 | 0.998 | 5 | **方向反** |
# | `accrual_proxy`    | low  | −0.16 | −0.0026 | 0.996 | 5 | **方向反** |
# | `equity_growth`    | low  | −0.27 | −0.0031 | 0.961 | **6(最多)** | 方向反 + **train/test 异号** |
# | `asset_growth`     | low  | −0.44 | −0.0032 | 0.968 | 5 | **方向反** |
# | `operating_margin` | high | −1.26 | −0.0033 | 0.979 | 3 | **方向反** |
# | `updown_vol_ratio` | high | −1.52 | −0.0038 | 0.998 | 3 | **方向反**(最强反号) |
# 存活 **0/11**。全部 `test动态成本后净超额显著为正(net_t>=2)` 失败。
#
# ⚠ **三类死法的未来用法完全不同，二值 `dead` 会把它们抹平**(= 用户永久批评②「反向/窄而真全被埋」)：
#   ① **方向反**(7 个) —— 可能是**反向信号**，必须单独计价，不是「无用」；
#   ② **接近**(`idio_skewness` t=1.79) —— 样本/口径一变可能活；
#   ③ **仅败成本/窄而真**(`amihud_illiq`) —— `docs/falsified-registry.md:108` 记其在 **h=60 净 PASS**
#      (t=3.40 / net **+5.07%** / DSR 0.968)，且**原判死是「容量墙」这个错误假设误杀**
#      (把账户总资金 50 万错当单票金额)，分年 11 年 **9正2负**、2024 崩盘年仍 **+10.73%**。
#      ⚠ **2026-09-20 已补测现行口径** ⇒ 见下方 v2 表：**h=20 下 t 从 +2.07 掉到 +1.13，不再显著**
#      ⇒ 本段 ③ 的「仅败成本」**在 h=20 已不成立**（但 B1 是 h=60，**不可互推**，见 v2 表后 ①）。
#
# ⇒ **已做**：2026-09-20 01:20 跑 `python -m scripts.run_researched_factors`（内存释放后），
#   得到**现行口径**结果（闸名实测 `DSR>=0.95(去膨胀,T=44)` = 09-20 改后的常量 ✓）。
#   日志 `logs/researched_factors_20260920.log`；副作用 `factor_trial_count.json` 396→407(+11) 完全可归因。
#
# ── 因子画像 v2 · **v2 时刻口径**实测（2026-09-20 01:03–01:23）────────────────
# 口径 = DSR `T=44`(常量, 09-20) + 成本 09-16 时段分档(`BASE_COST_PRE=0.0015`) + 真引擎
#   (`backtest_generated` → `_backtest_series`, 含可买性/出场修正)。**存活 0/11, verdict 零翻号。**
#
# ⚠⚠ **口径警示（2026-09-20 16:0x 加，承重）**：本表原标「**现行口径**」，**但同日 16:0x 两处闸门被改**，
#   本表**未重跑** ⇒ **「现行失败闸门数」这一列现在是 v2 时刻的值，不是现行值**：
#     · `#149` **关 2** 由「收益量纲 vs Sharpe 量纲容差」(通过率 99.91%, 形同虚设)
#       改为**同量纲比较** ⇒ 通过率 79.51%（`7b5ec10`）
#     · `#110后` **关 3 的 keep CI 块长** 由 `h`(=20) 改为标定值 **80** ⇒ 1152 点里 115 条翻转（`4ecc16f`）
#   ⇒ **两处都只会让「失败闸门数」增加**，故本表那一列是**下界**。
#   按 `work-style-flip-same-caliber`：**跨口径两数只能叫「口径变化」，不是结论。**
#   **⚠ 但本表的结论头（存活 0/11）不受影响** —— 已是 0 存活，闸门更严只会仍是 0。
#   **⇒ 待办：以现行闸门重跑出 v3**（这才是「现行口径」该有的形态；本表保留为 v2 时刻的历史切片）。
#   ⚠⚠ **但先确认入口再跑，别随便挑一个脚本**（2026-09-20 晚核）：
#     · v2 注释自述用「真引擎 `backtest_generated` → `_backtest_series`」；
#     · 而 `generated_factors/researched_run.log` 的尾部数值（`equity_growth t=-0.2747` 等）
#       **与 v1 表吻合** ⇒ **该 log 是 v1 那次的，不是 v2 的**；
#     · 候选入口 `scripts/run_researched_factors.py` **未经证实**是 v2 的来源。
#   ⇒ **v2 的确切运行入口未核。** 随便挑一个跑出来的**不是 v3，是第三个不可比的口径** ——
#     那比「本表已过期」更糟（`work-style-instrument-calibration-first`）。
#     **⇒ 重跑前必须先定位 v2 的确切入口（问过夜那次会话 / 从产物反推），再动手。**
#   同族于上表 v1 的处理：**保留旧口径 + 显式标注**，不删除。
#
#   ⭐⭐ **2026-09-26 叠层：结掉上面那条待办，并补上【第二个轴】**（⛔ 上文一行未删）
#
#   ✅ **「v2 的确切运行入口未核」—— 已定案**（⛔ 不是推断，是本仓档案逐字）：
#      `docs/evidence-20260920-researched-factors-current.md` 开头写着
#        命令 `python -X utf8 -m scripts.run_researched_factors`
#        数据 `df shape=(11170344, 50)  since=2018-01-01  selection=0.1`
#        时刻 2026-09-20 01:03:36 → 01:23:02（11/11）
#      ⇒ ⭐ **候选入口证实了** ✅（我复现不出 v2 的 amihud t，原因**不是「口径相异」，
#        是**数据窗口**不同 —— 见下）
#
#   ⚠⚠ **第二个轴：数据窗口（`since`）—— 上文的警示原本只覆盖【闸门】轴**
#      （`#149` 关2 / `#110后` 关3 块长），**不含窗口轴**。而本仓**同时有两条活口径**：
#        · `since=2018-01-01` = 上面那个入口脚本的**默认**（`run_researched_factors.py:86`）
#          —— **v2 表用的就是这条**
#        · `since=2016-01-04` = `fl.FACTORS[].available_since`（价格族），`reverify_factors.py` 用它
#      ⭐ 实测（amihud h=60，同一因子同一 horizon，**只换窗口**）：
#          `since=2016` ⇒ 毛t 3.387 / 净 **+5.47%** / DSR 0.9887 ⇒ **PASS**
#          `since=2018` ⇒ 毛t 2.413 / 净 **+3.83%** / DSR **0.8149** ⇒ ⛔ **FAIL**
#      ⇒ ⭐ **判决可仅因窗口而翻**。按 `work-style-flip-same-caliber` 这叫**口径变化**
#        （⛔ 不是结论），但 ⚠ **引用「现行口径」时必须写明是哪一条**，
#        否则**两个都对却互相认为对方错**。
#      ⚠ 「从 2018 起」**可能是有意的**：本文件下方那条「2016-17 早期峰值」的 note 记着
#        「…做衰减分母的任何指标都**必须带早期数据质量 caveat**」⇒
#        ⛔ 但**「是否刻意」与「B1 当年用哪条」均【未核】** ⇒ 不猜。
#      ⛔ **本次不改任何默认值** —— 改它会重开判决，属政策选择。
#
#   ⚠ **另订正下文一处自述**：写「**h=20 下 t 从 +2.07 掉到 +1.13**」的那一行，
#      v2 档案 `:49` 的 amihud **净额是负的**（−0.00376），而四档里**只有 h=5 是负**
#      ⇒ ⭐ **v2 的 amihud 是 h=5，那句 h=20 是错的**（= 上文说的「horizon 自述冲突」的确切内容）。
#      ⭐ ⚠ **但该行的结论头「掉出「窄而真」」本身有独立支撑**：v2 档案 `:49` 自己给的
#        amihud `test_t = 1.134`（< 2）⇒ **原始超额不显著** ⇒ 与「掉出窄而真」**同向** ✅
#        —— ⛔ **这一条不依赖 h 标签对错**。
#      ⭐ **且已在 v2 口径下补跑，进一步确证 h 标签错**：`since=2018` 毛t
#          h=5  ⇒ **1.325**（距 v2 的 1.134 **差 0.191**）
#          h=20 ⇒ **1.669**（距 v2 的 **差 0.535**）  ⇐ 更远
#        ⇒ ⭐ **v2 的 amihud 是 h=5**（与「净额负号」那条独立证据同向）✅
#        ⚠ **但两档都没完全对上**（h=5 残差 0.191）⇒ ⛔ **残差来源未核**，
#          候选：v2 的 `df` 列数 **50** vs 我的 **53**（行数也差 20,832 ≈ 09-20 后新增交易日）
#          ⇒ **不编机制**。
#      ⚠ 另：本文件下方那张 v2 表的「现行 t=+1.13」**只对应这 11 个因子的 h=5**，
#        而它列头没写 horizon ⇒ ⛔ **引用时务必带上 h**。
#      详见 `docs/decision-capacity-floor-20260922.md` §7.9。
#
# | 因子 | 旧口径 t | **现行 t** | Δ | 现行失败闸门数 | **死法(现行)** |
# |---|---|---|---|---|---|
# | `amihud_illiq`     | **+2.07** | **+1.13** | **−0.93** | 4 | ⚠ **分类变了**：不再「仅败成本」——现行下**原始超额也不显著** |
# | `idio_skewness`    | +1.79 | +1.80 | +0.01 | **3** | 接近（未变）|
# | `current_ratio`    | +0.07 | **+0.74** | **+0.67** | 5 | ⚠ **无信号 → 弱正向** |
# | `quick_ratio`      | +0.05 | **+0.62** | **+0.57** | 5 | ⚠ **无信号 → 弱正向** |
# | `idio_vol`         | +0.54 | +0.64 | +0.09 | 4 | 单变量不显著（未变；FM 回归控市值/行业后仍最强）|
# | `equity_growth`    | −0.27 | −0.08 | +0.19 | **6(最多)** | 方向反 + train/test 异号（未变）|
# | `asset_growth`     | −0.44 | −0.37 | +0.08 | 5 | 方向反（未变）|
# | `max_ret_20`       | −0.13 | **−0.56** | −0.43 | 5 | 方向反（**更强**）|
# | `accrual_proxy`    | −0.16 | **−0.69** | −0.53 | 5 | 方向反（**更强**）|
# | `operating_margin` | −1.26 | −1.28 | −0.02 | 3 | 方向反（未变）|
# | `updown_vol_ratio` | −1.52 | **−1.87** | −0.35 | 3 | 方向反（**最强反号**）|
#
# **三点解读**（都基于上表，不外推）：
#  ① **`amihud_illiq` 掉出「窄而真」** —— 旧口径 t=2.07「原始超额显著、只败成本」，现行 **t=1.13**
#     ⇒ **那次「显著」是旧口径的产物**（与 `factor-defects` 的发现同向：旧重实现有前视/出场缺失 ⇒ 虚高）。
#     ⚠⚠ **但不能据此推翻 `falsified-registry.md:108` 的 B1**：那条是 **h=60 净 PASS**
#     (t=3.40/net+5.07%/DSR 0.968)，**与本表的 h=20 是两个不同 horizon** ⇒ **不可互推**。
#     ⇒ **单列待办**：`amihud_illiq` 在**现行口径 + h=60** 下重测一次，才能判 B1 是否仍成立。
#     ✅ **2026-09-25 已答**（工具 `scripts/_amihud_capacity_readonly.py`，只读、⛔ 不调
#        `bt.backtest()` 免写 trial 计数器）：
#          h=5  net −0.00220 / 净t −1.390 / DSR 0.5663 / FAIL / **capacity 1,867.8 万（过闸）**
#          h=20 net +0.01324 / 净t  1.626 / DSR 0.8426 / FAIL / **capacity 1,872.8 万（过闸）**
#          h=40 net +0.03603 / 净t  2.405 / DSR 0.9676 / **PASS** / **capacity 1,877.1 万（过闸）**
#          h=60 net +0.05473 / 净t  3.089 / DSR 0.9887 / **PASS** / **capacity 1,878.9 万（过闸）**
#        ⚠⚠ **2026-09-26 订正 —— 上一句「B1 仍成立」是【片面的】，它只在一条口径下成立。**
#           实测查明本仓**同时有两条活口径**，**B1 的答案取决于用哪条**（详见
#           `docs/decision-capacity-floor-20260922.md` §7.9）：
#             · `since=2016-01-04`（= `fl.FACTORS[].available_since`；`reverify_factors.py` 用它）
#               ⇒ 毛t 3.387 / 净 **+5.47%** / DSR 0.9887 ⇒ **PASS ⇒ B1 成立**
#             · `since=2018-01-01`（= `scripts/run_researched_factors.py:86` 的**默认**，即 v2 表的口径）
#               ⇒ 毛t 2.413 / 净 **+3.83%** / DSR **0.8149** ⇒ ⛔ **FAIL ⇒ B1 不成立**
#           ⇒ ⭐ 按 `work-style-flip-same-caliber`：**这是口径变化，⛔ 不是结论**，两者都不算「错」。
#           ⚠ **B1 当年用的是哪条未核**（记忆 `finagent-amihud-turnover-retest:13` 未写 since）⇒ ⛔ **不猜**。
#        ⚠ **另两条限定必须一起读**：
#          ① **h=40 从 FAIL 翻成了 PASS**（本条记 DSR 0.92 ⇒ FAIL；实测 0.9676 ⇒ PASS）。
#             按 `work-style-flip-same-caliber`：**跨口径只能叫「口径变化」，⛔ 不是结论**；
#             且机制本文件 `:403` 已写明「**DSR 的 T 190→44 = 放松**」⇒ **是门槛放松的产物，不是信号变强**。
#          ② **t 那一半未答** —— B1 与本文件 `:409` 表的「t」都是**毛 t**（`test_t`），
#             本次只取到**净 t**（`excess_net_t`）⇒ ⛔ 两者**不可比**（我 2026-09-25 因此踩过一次：
#             拿净t −1.390 去比记载的 +2.07，符号都反了）。要判「t 仍成立」需**再跑一次取毛 t**。
#        ⚠ **口径声明**：本次走**真引擎自己的** `_backtest_series` + `_finalize`（逐字复刻
#           `backtest():1463-1479`，只删 `:1464` 的 `_increment_trial_count()`），
#           ⛔ **不冒充 v3** —— 本文件 `:449-455` 明写「v2 的确切运行入口未核…别随便挑一个脚本」。
#           故上文「现行口径」四字在**本行**的语境 = **用今天的真引擎函数跑出来的**，
#           而**不是**「与 v2 表同口径」。
#        ⭐ 另：本次实测还**移除了 B1 身上「三堵墙」中的一堵** ——
#           `docs/decision-capacity-floor-20260922.md` §7.6：**容量墙不成立**
#           （amihud 选中股中位成交额 ~1,870 万，四档全部 ≥1,000 万门槛）。
#           ⚠ 但**成本墙 / 微盘β 两堵仍在** ⇒ 记忆 `finagent-amihud-turnover-retest:27`
#              「不投入回测、不接 live」那条结论的**论据需复核**，⛔ 改不改是政策，不由本注释定。
#  ② **`current_ratio`/`quick_ratio` 双双从 +0.05~0.07 升到 +0.62~0.74** —— 同族（流动/速动比率）
#     一起动，且**现行口径只便宜了**（成本收紧只会让表现更差）⇒ 变化更可能来自**真引擎的
#     可买性/出场修正**（旧重实现把极端值抹平了）。**仍不显著（<2），但值得纳入下一次观察。**
#  ③ **方向反的一类（4 个）全部变强或持平**（max_ret_20 −0.13→−0.56、accrual_proxy −0.16→−0.69、
#     updown_vol_ratio −1.52→−1.87）⇒ **若这批因子有价值，价值在「反向/回避」侧**，
#     而按用户永久批评②**反向必须单独计价**，不能被 `dead` 一并埋掉。
#
# ⇒ **本表与上面的 v1(旧口径)表并存**：v1 记录「当时看到了什么」，v2 记录「现行口径看到什么」。
#   **两层都留**（分层不删除）—— 因为口径变化本身是可观测性证据。

def _roll_code(df: pd.DataFrame, s: pd.Series, days: int, method: str) -> pd.Series:
    """每股内 trailing rolling(**因果, 只用过去**), 保留 df.index。

    method ∈ {mean,std,max,min,sum,skew}。min_periods = max(days//2, 5) ⇒ 半窗口起算。
    """
    tmp = pd.DataFrame({"code": df["code"].values, "v": np.asarray(s, dtype=float)}, index=df.index)
    mp = max(days // 2, 5)
    g = tmp.groupby("code", sort=False)["v"]
    if method == "mean":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).mean())
    if method == "std":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).std())
    if method == "max":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).max())
    if method == "min":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).min())
    if method == "sum":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).sum())
    if method == "skew":
        return g.transform(lambda x: x.rolling(days, min_periods=mp).skew())
    raise ValueError(method)


def _max_ret_20(df: pd.DataFrame) -> pd.Series:
    """MAX 效应(Bali 2011): 过去 20 日单日最大涨幅 = 彩票偏好, 高 MAX → 未来负收益。"""
    return _roll_code(df, df["change_pct"], 20, "max")


def _idio_vol(df: pd.DataFrame) -> pd.Series:
    """特质波动率(A股 IVOL 之谜): (个股日收益 − 当日全市场等权收益) 的 trailing 20 日 std。

    ⚠ 代理口径: 市场收益用**横截面等权**(非全回归) ⇒ 是 market-adjusted 而非完整
    Fama-French 残差。高特质波动 → 负收益(散户投机 + 卖空受限)。
    """
    resid = df["change_pct"] - _market_mean(df["change_pct"], df)
    return _roll_code(df, resid, 20, "std")


def _idio_skewness(df: pd.DataFrame) -> pd.Series:
    """特质偏度(郑振龙 2013): 上述残差的 trailing 20 日 skewness。正偏=彩票属性 → 负收益。"""
    resid = df["change_pct"] - _market_mean(df["change_pct"], df)
    return _roll_code(df, resid, 20, "skew")


def _amihud_illiq(df: pd.DataFrame) -> pd.Series:
    """Amihud 非流动性: mean(|change_pct| / 成交额, 20 日)。价格冲击越大 → 流动性溢价越高。

    ⚠ 与 size 强相关 ⇒ 必须靠回测的 `neutralize='sector,size'` 剥掉小盘 β 才看得见真信号。
    """
    amt = df["amount"].where(df["amount"] > 0)
    illiq = df["change_pct"].abs() / amt
    return _roll_code(df, illiq, 20, "mean")


def _updown_vol_ratio(df: pd.DataFrame) -> pd.Series:
    """涨日量 / 跌日量(20 日): 聪明钱在涨日还是跌日介入。>1 = 涨日放量(资金承接)。

    机制近 dt_inst_net(机构净买入)的**公开价量近似** —— 不需要龙虎榜席位数据。
    """
    upv = df["volume"].where(df["change_pct"] > 0, 0.0)
    dnv = df["volume"].where(df["change_pct"] < 0, 0.0)
    up20 = _roll_code(df, upv, 20, "sum")
    dn20 = _roll_code(df, dnv, 20, "sum")
    return up20 / (dn20 + 1e-9)


def _accrual_proxy(df: pd.DataFrame) -> pd.Series:
    """应计异象(Sloan 1996): (eps_diluted − ocfps) / |bvps| = 净利润里未被经营现金流支撑的部分。

    高应计 → 未来负收益(投资者功能锁定于总盈余)。direction=low。
    ⚠ 分母只排**恰好 0**(与库内 `_turnover_zscore`/`_vol_ratio`/`_close_pos` 同约定)。
    09-19 实测: 198,524 行中 |bvps|<0.01 仅 **82 行(0.04%)**, P0.1/P99.9 = −5.55/+3.61
    ⇒ 值域温和, 且回测走横截面 rank ⇒ **不需要额外近零保护**(加保护会白丢 0.04% 样本)。
    """
    denom = df["bvps"].abs().where(df["bvps"].abs() > 0)
    return (df["eps_diluted"] - df["ocfps"]) / denom


def _accrual_bs(df: pd.DataFrame) -> pd.Series:
    """应计异象 · **资产负债表口径**(2026-09-24 开题; 与上面 `_accrual_proxy` 同为应计, 口径不同)。

    定义(按作业单逐字, ⛔ 未为「更像教科书」改列/改式):
        accrual_bs = (deducted_net_profit − cfo_to_assets × total_assets) / total_assets
                   ≡ deducted_net_profit/total_assets − cfo_to_assets      (代数恒等, 见下)

    ⚠ 三个口径必须照实标注:
      ① 净利用的是 **`deducted_net_profit`(扣非)**, ⛔ 不是归母净利 ⇒ 与 `roa`(总资产净利润率)
         不同源: 实测 median(roa/(100·dnp/ta)) = **1.177** ⇒ 扣非比总净利低约 15%, 两组不可互推。
      ② **CFO 是「反解」的**(`cfo_to_assets × total_assets`), ⛔ 不是原始绝对额。
      ③ ⇒ 它是「**扣非口径的应计代理**」, ⛔ **不是教科书 Sloan 应计**
         (Sloan 原式用 (ΔCA−ΔCash)−(ΔCL−ΔSTDebt)−Dep 的资产负债变动, 本式只用利润表/现金流表)。

    ⚠ **`× total_assets` 在代数上是空操作**(前提: `cfo_to_assets` 由同一 `total_assets` 算出)。
      实测该前提近似成立但**不精确**: 用「ocfps×股数(股数由 total_mv/close 独立反解)」独立
      核算 CFO/total_assets, 与库内 `cfo_to_assets` 的比值中位 = **0.949**(而非 1.000)
      ⇒ 反解出的 CFO 有 ~5% 偏差(源侧可能用期初期末均值等别的分母)。
      ⇒ 保留了作业单原式(含乘法), 但**不要**据此认为它是「精确的 CFO 绝对额」。

    ⚠ 单位: 三者皆为「比例(小数)」量纲自洽 —— `total_assets`/`deducted_net_profit` 存**元**,
      `cfo_to_assets` 存**小数**(写者 field map 误标「(%)」, 已两条独立通路实测, 见
      `factor_backtester._load_qfq` 基本面 SELECT 处注释) ⇒ 本式**不得**再对
      `cfo_to_assets` 做 ÷100, 否则量纲错 100 倍(即 #259 单位标度陷阱那一类)。

    ⚠ **PIT 截止口径**: 本因子的可得日由加载层决定 —— `pub_date+1`(真实披露日),
      ⛔ **不是** `_report_avail`(法定截止日)。后者是 09-12 被证伪的 look-ahead 源
      (逾期披露的坏公司被截止日口径提前「知道」)。本函数**不**自行处理 PIT, 读加载层 as-of
      对齐后的列, 故口径与其余基本面因子一致(单一实现处, 无第二份 PIT 逻辑)。

    ⚠ **跨期可比性限制(实测)**: 三个输入都是**年内累计**值(Q1=3月/H1=6月/Q3=9月/FY=12月)
      ⇒ 同一交易日上不同股票的 flow 长度可能不同(披露错峰)。实测(2018-01 起抽样 424 个交易日):
      平均 **92.4%** 的股票处于同一个众数报告期; 但 **4 月披露窗口**只剩 **34%~50%**
      (2026-04-27 实测有 **29 个不同报告期**并存) ⇒ 4 月横截面上「12月流量 vs 9月流量」混排,
      给分子带来约 ±33% 的**纯报告期年龄**尺度差(与公司质量无关)。本因子**未**做任何年化/去季节修正
      (作业单禁止改定义), 故这个混淆**原样存在**, 解读 4 月区间结果时须计入。

    direction=low(Sloan 原假设: 高应计 → 未来负收益)。分母只排**恰好 0**(与库内
    `_accrual_proxy`/`_turnover_zscore` 同约定)。
    """
    ta = df["total_assets"].where(df["total_assets"] > 0)
    return (df["deducted_net_profit"] - df["cfo_to_assets"] * ta) / ta


def _asset_growth(df: pd.DataFrame) -> pd.Series:
    """资产增长(Cooper 2008): 总资产扩张越快 → 未来收益越低(激进扩产/并购/增发负信号)。"""
    return df["asset_growth"]


def _equity_growth(df: pd.DataFrame) -> pd.Series:
    """净资产增速: 与资产增速同源但剥离负债扩张, 高送转/股本扩张的次生负效应。"""
    return df["equity_growth"]


def _current_ratio(df: pd.DataFrame) -> pd.Series:
    """流动比率: 短期偿债/财务困境代理, 低 = 尾部风险(退市/爆雷前兆)。"""
    return df["current_ratio"]


def _quick_ratio(df: pd.DataFrame) -> pd.Series:
    """速动比率(剔除存货): 更严的财务困境信号。"""
    return df["quick_ratio"]


def _operating_margin(df: pd.DataFrame) -> pd.Series:
    """营业利润率(比 net_margin 更干净的盈利质量 —— 剔除非经常性损益)。"""
    return df["operating_margin"]


# ── 竞赛池 A13 四因子(2026-09-26) ───────────────────────────────────────────
# ⚠⚠ 这四个是**竞赛平台侧池子**用的因子(`v_bm_ttm`/`v_sp_ttm`/`v_ev_ebit_lyr`/`v_bm_lf`),
#   本仓原先**一个都没有** ⇒ 对竞赛池零本地验证能力。命名按仓里惯例去 `v_` 前缀。
# ⚠ 两条必须在读 description 时一起读的限制(⛔ 别只读回测数字):
#  ① **前三个不是新假设, 是已有因子的倒数** —— `bm_ttm`=1/PB、`sp_ttm`=1/PS、
#     `bm_lf`=净资产/市值, 分别与库里已有的 `pb`(direction=low)、`ps_ttm`(low) 同源。
#     本仓回测器按**横截面 rank** 选股(`_backtest_series` 的 `g["f"].rank(pct=True)`),
#     单调变换**不改变排序** ⇒ 它们与已有因子的选股集合高度重合(实测重合度见各自 description)。
#  ② `ev_ebit_lyr` 的 EV 用的是**总负债**不是有息负债(实测会计恒等式), 且数据只有 2021Q3~2025Q2。

def _bm_ttm(df: pd.DataFrame) -> pd.Series:
    """账面市值比 TTM = 1/PB(baostock 口径, `valuation_baostock_hist.pb`)。高=便宜(价值)。

    ⚠ 与库里已有 `pb`(tushare `stock_daily_qfq.pb`, direction=low)**同源**:
      同 (code,date) 双源对账 MAPE **2.66%**、21% 的行差 >1% ⇒ 近似而非同一序列。
      ⭐ 于是本因子 ≈ 把 `pb` 取倒数再翻方向 ⇒ 信息上不构成新假设(见 FACTORS 条目的实测重合度)。
    分母只排**恰好非正**(负 PB = 资不抵债, 不是「更便宜」), 与 `_pb` 的 `_positive_only` 同约定。
    """
    pb = df["pb_bs"].where(df["pb_bs"] > 0)
    return 1.0 / pb


def _sp_ttm(df: pd.DataFrame) -> pd.Series:
    """市销率倒数 TTM = 1/PS(baostock 口径, `valuation_baostock_hist.ps_ttm`)。高=便宜(价值)。

    ⚠ 与库里已有 `ps_ttm`(direction=low)**同源且同一列** —— 本因子与它是**同一个 PS 假设**。
      (⚠ 原写「那个因子的 `available_since` 声明成 2025-08-01 ⇒ 本因子是该假设在 10 年窗口上的
       首次可测版本」—— 该声明已于 **2026-10-09** 订正为 2016-01-04, 见 `AVAILABLE_SINCE` 处注释。
       ⛔ 保留的是**历史事实**: `sp_ttm` 当初确为该假设在宽窗上的首次实测, 见 `:1282` 的 09-26 回测)。
    分母只排**恰好非正**。
    """
    ps = df["ps_ttm"].where(df["ps_ttm"] > 0)
    return 1.0 / ps


def _bm_lf(df: pd.DataFrame) -> pd.Series:
    """账面市值比 LF = 最近一份**年报**的股东权益合计 / 总市值。高=便宜(价值)。

    ⚠ 口径三处必须照实读:
      ① 用的是 `holder_equity_total`(**股东权益合计** = 含少数股东权益), ⛔ 不是「归母净资产」
         ⇒ 与 `bvps`(每股净资产, 归母口径)不同源, 两者不可互推。
      ② 与 `bm_ttm`(1/厂商 PB)同属 **PB 假设**, 差别只在账面值的**窗口/来源**
         (LF=最新年报原值 vs TTM=厂商口径)。⭐ 故二者互为「同一假设的两个口径」, ⛔ 不是两条独立假设。
      ③ 窗口受 ths 覆盖限制: **2021Q3 ~ 2025Q2**(见 `AVAILABLE_SINCE["ths_annual"]`)。
    ⚠ **PIT(2026-09-28 补声明; ⛔ 实现本来就走了, 只是本 docstring 漏写)**:
      可得日由**加载层**的 ths as-of join 决定 —— 锚 = `fundamental_indicators.pub_date`
      (**真实公告日**, 键 = (ticker, 报告期末日)), ⛔ **不是** ths 自己的 `report_date_ms`
      (**实测系统性晚约 1 年**, 见 `factor_backtester.py:567-590` 的 A13 段) ⇒
      ⭐ **无 `pub_date` 的年报行【整行丢弃】(⛔ 不回退) ⇒ 宁可陈旧也不引入未来函数** ✓
      ⚠ 与 `_ev_ebit_lyr` 同源、同一条锚(两者是同一假设的两个口径, 见本 docstring ②)。
    单位: `total_mv` 是**万元**、`ths_book_lf` 是**元** ⇒ ×1e4 换算后是纯比值。
    """
    mv = df["total_mv"].where(df["total_mv"] > 0) * 1e4
    return df["ths_book_lf"] / mv


def _ev_ebit_lyr(df: pd.DataFrame) -> pd.Series:
    """EV/EBIT(最近一份年报) = (市值 + 总负债 − 现金) / 营业利润。低=便宜(价值)。

    ⚠⚠ **EV 的定义被数据改写了, 必须照实说**: 库里 `ths_balance_sheets.total_debt`
      实测 ≡ **总负债**(会计恒等式 `assets − total_debt − equity` 的 p5/p50/p95 全 = 0)
      ⇒ 本式算的是「市值 + **全部负债** − 现金」, 含应付账款等经营性负债。
      ⛔ **不是**教科书的「市值 + **有息负债** − 现金」。⇒ 对高应付款的制造业会系统性抬高 EV,
      对金融股该比值**无解释意义**(银行总负债≈总资产)。⛔ 故本因子**不能**当作「平台侧同一个
      `v_ev_ebit_lyr` 的等价复现」——它只是本仓能拿到的**同族近似**。

    ⚠ EBIT 用**最近一份年报**的 `operating_profit`(营业利润), ⛔ 不用最新一季:
      该列是**年内累计**值 ⇒ 用最新季会让比值在一年内跳约 4 倍(详见 `_load_qfq` 的 ths 段注释)。
    ⚠ PIT: 可得日由加载层决定 = `fundamental_indicators.pub_date + 1`(真实披露日),
      ⛔ **不是** ths 自己的 `report_date_ms`(实测系统性晚约 1 年, 见 `_load_qfq`)。
    ⚠ 双侧只排**非正值**: EV ≤ 0 或 EBIT ≤ 0 都不是「便宜」(缺一即无意义), 与库内
      「负值不是更便宜」同约定(`_positive_only`)。
    """
    mv = df["total_mv"] * 1e4
    ev = mv + df["ths_total_debt_lyr"] - df["ths_cash_lyr"]
    ebit = df["ths_ebit_lyr"]
    r = ev / ebit.where(ebit > 0)
    return r.where(r > 0)


# ── 因子注册表 ──────────────────────────────────────────────────────────────

FACTORS: dict[str, dict] = {
    "ret": {
        "description": "N日价格动量: close/close.shift(N)-1。正值=近期上涨(动量), 负值=近期下跌(反转)",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 1, "max": 60, "default": 5}},
        "compute": _ret,
        "unit": "ratio",
        "inputs": ["close"],
    },
    "rel_ret": {
        "description": "N日相对强弱: 个股N日收益 - 当日全市场等权均值收益。正值=跑赢大盘(相对动量)",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 1, "max": 60, "default": 10}},
        "compute": _rel_ret,
        "unit": "ratio",
        "inputs": ["close"],
    },
    "sector_ret": {
        "description": "板块等权动量: 个股所属申万一级行业的N日等权收益(广播回个股)。"
                       "分类因子(板块因子): 做多强势板块个股=板块相对强弱选股(区别于板块轮动择时)。"
                       "行业分类=stocks.industry_sw_l1(当前快照, 无历史PIT), 无行业/退市股=NaN不进横截面。"
                       "【回测09-10 FAIL】板块动量广播到个股无alpha: 双向×三horizon全FAIL, net全负/≈0, "
                       "train/test异号; 与板块轮动(L1/L2/地域)同属regime顺风, 无结构截面α。",
        "available_since": AVAILABLE_SINCE["sector"],
        "params": {"days": {"type": "int", "min": 1, "max": 60, "default": 20}},
        "compute": _sector_ret,
        "unit": "ratio",
        "inputs": ["close", "industry"],
    },
    "sector_rel_ret": {
        "description": "板块内相对强弱: 个股N日收益 - 同板块等权N日收益(板块优化选股)。"
                       "用户08-27反思「选对板块选错股」的核心: 个股跑赢/跑输同板块才是纯选股能力, "
                       "与板块动量正交(已按构造去板块均值=天然板块中性)。无行业股=NaN不进横截面。"
                       "【回测09-10 FAIL】=强短周期反转: 做多板块内胜者(high)单调负(-0.69%/-1.02%/-1.47%, "
                       "4块全负=稳定反转), 做多反转(low)毛+0.1%被成本吃净-0.12%; 成本敏感非新α"
                       "(同板块内中性动量Test B)。价值=负向过滤器(避开近期板块内胜者, 追涨过滤), 非正alpha源。",
        "available_since": AVAILABLE_SINCE["sector"],
        "params": {"days": {"type": "int", "min": 1, "max": 60, "default": 10}},
        "compute": _sector_rel_ret,
        "unit": "ratio",
        "inputs": ["close", "industry"],
    },
    "turnover_avg": {
        "description": "N日均换手率: 流动性/活跃度水平。高=交易活跃(易被资金关注), 低=冷门",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 1, "max": 60, "default": 5}},
        "compute": _turnover_avg,
        "unit": "percent",
        "inputs": ["turnover"],
    },
    "turnover_zscore": {
        "description": "换手率相对自身N日历史的z-score: 量能异动。>1=近期异常放量, <0=缩量",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 5, "max": 60, "default": 20}},
        "compute": _turnover_zscore,
        "unit": "zscore",
        "inputs": ["turnover"],
    },
    "vol_ratio": {
        "description": "量比: 近N日均量/近60日均量。>1.5=显著放量(资金进场), <0.5=缩量",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 1, "max": 20, "default": 5}},
        "compute": _vol_ratio,
        "unit": "ratio",
        "inputs": ["volume"],
    },
    "close_pos": {
        "description": "收盘价在N日高低区间的相对位置(0~1): 1=创N日新高(强势), 0=创N日新低",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 5, "max": 120, "default": 20}},
        "compute": _close_pos,
        "unit": "ratio",
        "inputs": ["close", "high", "low"],
    },
    "ret_vol": {
        "description": "N日风险调整收益: N日收益/N日波动率。高=高动量低波动(动量质量), 低=高波动弱动量",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {"days": {"type": "int", "min": 5, "max": 60, "default": 20}},
        "compute": _ret_vol,
        "unit": "ratio",
        "inputs": ["close", "change_pct"],
    },
    "gap": {
        "description": "开盘跳空 gap = open/昨收(pre_close) - 1。负=低开, 正=高开。开盘价集合竞价(09:25)即知, "
                       "当日开盘即可入场(回测器 entry_lag=0), 无 look-ahead。direction='low' 做多低开(负gap最大) "
                       "= 低开高走/低吸假设(海通/西部: 避开隔夜)。价格数据 10 年(09-02 回补 2016)",
        "available_since": "2016-01-04",
        "params": {},
        "compute": _gap,
        "unit": "ratio",
        "inputs": ["open", "pre_close"],
    },
    "pe_ttm": {
        "description": "滚动市盈率(股价/近12月EPS)。低=便宜(价值股), 高=贵(成长股)。负值(亏损股)已排除。"
                       "源升级 08-31: qfq 表 tushare daily_basic 4 年(原 baostock 仅 1 年)。参数无关。"
                       "【回测08-31 FAIL】低PE无alpha(train ~0, test -0.34% t=-2.1): 价值=小市值马甲, 同pb",
        "available_since": AVAILABLE_SINCE["valuation"],
        "params": {},
        "compute": _pe_ttm,
        "unit": "multiple",
        "inputs": ["pe_ttm"],
    },
    "pb": {
        "description": "市净率(股价/每股净资产)。低=便宜(价值), 高=贵。负值(资不抵债)已排除。"
                       "源升级 08-31: qfq 表 4 年(原 baostock 仅 1 年)。参数无关。"
                       "【回测08-31 FAIL】4年窗口 train +0.25%(t=2.7)但 test -0.31%(t=-2.1)反转, sfc=0.5: "
                       "低PB价值=小市值马甲(与size相关), 独立无alpha, 印证 [[finagent-pandaai-5yr-value-only]] 价值P2归零",
        "available_since": AVAILABLE_SINCE["valuation"],
        "params": {},
        "compute": _pb,
        "unit": "multiple",
        "inputs": ["pb"],
    },
    "size": {
        "description": "总市值 size 因子(万元, tushare daily_basic 10 年)。低=小市值(小盘溢价), 高=大盘股。"
                       "direction='low' 做多小盘。"
                       "【09-05 成本模型修正后重验】h=5/10/20 net_t=-1.24/+3.29/+7.14, "
                       "h5 净超额仍负(FAIL), h10/h20 活(净+0.35%/+1.31% PASS)。"
                       "【09-07 NW-t 重验】显著性换 Newey-West t 后 h10/h20 净 t 3.31→1.19 / 7.20→1.82 "
                       "双双翻号 FAIL(裸 t 因重叠窗口自相关夸大 ~2.5x/3.9x, 见 [[finagent-nw-t-regime-harness]]), "
                       "全 horizon 无一诚实显著。"
                       "诚实定性=β非α(小盘溢价经典因子溢价, 见 [[finagent-pandaai-size-dominates]]), "
                       "过闸门的是风险溢价 β 不是信息 α, 不接信号槽(见 [[finagent-cost-model-correction]])",
        "available_since": AVAILABLE_SINCE["size"],
        "params": {},
        "compute": _size,
        "unit": "万元",
        "inputs": ["total_mv"],
    },
    "ps_ttm": {
        "description": "市销率(股价/近12月每股营收)。低=便宜(价值)。⚠ 源非「仅1年」(2016-01-04 起 · 11,270,883 行, 同 pb); 已死=value 已证伪。参数无关",
        "available_since": AVAILABLE_SINCE["valuation_baostock"],
        "params": {},
        "compute": _ps_ttm,
        "unit": "multiple",
        "inputs": ["ps_ttm"],
    },
    "pcf_ncf": {
        "description": "市现率(股价/每股经营现金流)。低=便宜(价值)。负值(无现金流)已排除。⚠ 源非「仅1年」(2016-01-04 起 · 11,270,883 行, 同 pb); 已死=value 已证伪。参数无关",
        "available_since": AVAILABLE_SINCE["valuation_baostock"],
        "params": {},
        "compute": _pcf_ncf,
        "unit": "multiple",
        "inputs": ["pcf_ncf"],
    },
    "dt_inst_net": {
        "description": "龙虎榜机构席位净买入强度: 近N日机构专用席位净买入额(滞后1日)/近N日成交额。"
                       ">0=机构净买入(资金承接), <0=机构净卖出(出货)。仅龙虎榜股有值, 其余为 NaN(无机构席位信号)。"
                       "【09-02 10年重验】最强因子: h=5/10/20 t=8.45/9.33/7.46, 全 horizon 净超额正(+0.30%/+0.64%/+0.78%), "
                       "sfc=1.0 perm=0.01, 10 年比 2 年(t=4.7)更强。唯一 FAIL 闸门=覆盖 3.7%<20%(龙虎榜稀疏固有, "
                       "PASS 仅限「近 N 日上过龙虎榜且有机构席位」子集, 不外推)。"
                       "【09-07 NW-t 重验】NW t 仍显著(h5/10/20=3.81/3.42/2.09, 净+0.47%/+0.81%/+0.91%), "
                       "但 DSR 去膨胀后 <0.95(T=134~142) 使显著性存疑 + 覆盖<20% 双闸 FAIL → 仍不 ship",
        "available_since": AVAILABLE_SINCE["dragontiger"],
        "params": {"days": {"type": "int", "min": 3, "max": 20, "default": 10}},
        "compute": _dt_inst_net,
        "unit": "ratio",
        "inputs": ["inst_net", "amount"],
    },
    "insider_net": {
        "description": "股东增减持净强度: 近N日净增持比例(增持-减持变动比例%之和, 公告日→次日可用)。"
                       ">0=产业资本/高管净增持(真金白银看多), <0=净减持(看空/套现)。"
                       "稀疏信号(仅近期有增减持披露的股票有值), 区别于龙虎榜席位(游资/机构盘中席位)。"
                       "【回测08-31证伪】增持方向无alpha(增持太稀20%+多象征性, 扣费为负); "
                       "唯一活口=做多减持的弱反转(利空出尽反弹, 10日持有+0.4~0.7% t~3.5 但h=20归零=短窗口尾部), "
                       "非动量马甲(动量同窗已死)但幅度贴摩擦+多配置扫描风险, 达不到dt_inst_net级别, 暂不ship",
        "available_since": AVAILABLE_SINCE["insider"],
        "params": {"days": {"type": "int", "min": 3, "max": 60, "default": 20}},
        "compute": _insider_net,
        "unit": "percent",
        "inputs": ["insider_net"],
    },
    "block_premium": {
        "description": "大宗交易折溢价率: 近N日 deal_amt加权平均折溢价率(滞后1日, 场外议价成交, 盘后披露)。"
                       "正=溢价成交(买方高于收盘价吸筹,看多), 负=折价成交(卖方接受折价套现,看空)。"
                       "与龙虎榜(机构席位盘中)/增减持(股东公告)同属稀疏机构事件家族, 但通道独立(场外协议价)。"
                       "源表 block_trades 10年(2016-01-04起), 日均~59股有交易(~1.1%/日, 稀疏)。"
                       "【回测09-10 FAIL】双向×三horizon全死: 折溢价方向无alpha(test超额~0/负, net全负), "
                       "train/test异号, PBO=1.0, 覆盖7.7%<20%。大宗交易折价/溢价均无稳定选股信号, "
                       "印证「稀疏机构事件alpha是龙虎榜通道特有, 非场外大宗」。",
        "available_since": AVAILABLE_SINCE["blocktrade"],
        "params": {"days": {"type": "int", "min": 3, "max": 60, "default": 10}},
        "compute": _block_premium,
        "unit": "percent",
        "inputs": ["block_wp", "block_amt"],
    },
    "block_inst_net": {
        "description": "大宗交易机构专用净买入强度: 近N日机构专用净买入额(滞后1日)/近N日成交额。"
                       "与 dt_inst_net(龙虎榜机构席位)同构, 但通道独立(场外议价成交 vs 盘中竞价披露)。"
                       "正=机构专用近N日通过大宗承接(净买入,看多), 负=机构出货(净卖出,看空)。"
                       "检验「机构净买入」是否从龙虎榜泛化到场外大宗通道。"
                       "【回测09-10 FAIL】机构净买入信号无法从龙虎榜泛化到场外大宗: 净超额全负(-0.10%~-0.30%), "
                       "覆盖7.7%但74%值为0(机构双边抵消), PBO=1.0。→ 机构alpha是龙虎榜通道特有(触发式披露), "
                       "非「机构事件」普遍现象。",
        "available_since": AVAILABLE_SINCE["blocktrade"],
        "params": {"days": {"type": "int", "min": 3, "max": 20, "default": 10}},
        "compute": _block_inst_net,
        "unit": "ratio",
        "inputs": ["block_inst_net", "amount"],
    },
    "main_net_flow": {
        "description": "主力净流入强度: 近N日主力净流入占比(净流入/成交额×100)均值。"
                       "高=主力持续净流入(资金承接), 低=净流出(资金撤离)。稠密信号(全股票每日), 盘后即知无look-ahead",
        "available_since": AVAILABLE_SINCE["moneyflow"],
        "params": {"days": {"type": "int", "min": 1, "max": 30, "default": 5}},
        "compute": _main_net_flow,
        "unit": "percent",
        "inputs": ["main_net"],
    },
    "super_large_flow": {
        "description": "超大单净流入强度: 近N日超大单净流入占比(%)均值。超大单偏机构/大资金, 比主力信号更强",
        "available_since": AVAILABLE_SINCE["moneyflow"],
        "params": {"days": {"type": "int", "min": 1, "max": 30, "default": 5}},
        "compute": _super_large_flow,
        "unit": "percent",
        "inputs": ["super_large"],
    },
    "roe": {
        "description": "净资产收益率ROE(最新已知财报, 点-in-time滞后)。高=盈利质量好(质量股), 低=盈利差。"
                       "【回测08-31证伪】白马拥挤: high贴摩擦, low(劣质)显著跑输但A股不可做空, 无正alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _roe,
        "unit": "percent",
        "inputs": ["roe_avg"],
    },
    "roa": {
        "description": "总资产净利润率ROA(最新已知财报)。高=资产运用效率高(质量)。"
                       "【回测08-31证伪】同roe白马拥挤, 无正alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _roa,
        "unit": "percent",
        "inputs": ["roa"],
    },
    "net_margin": {
        "description": "销售净利率%(最新已知财报)。高=盈利能力强(质量)。"
                       "【回测08-31证伪】同roe白马拥挤, 无正alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _net_margin,
        "unit": "percent",
        "inputs": ["net_margin"],
    },
    "revenue_growth": {
        "description": "主营业务收入增长率%同比(最新已知财报)。高=成长股。"
                       "【09-02 10年证伪】10年窗口 t≈0(h=5/10/20 t=0.36/0.15/-0.01), sfc=0.5, 净超额-0.45%: "
                       "08-31 的 PASS(4年 t=4.7)是覆盖缺口假阳性, 非 regime 依赖而是纯噪声(见 "
                       "[[finagent-10yr-backfill-reverify]])。稠密季频因子无 alpha, 印证稀疏机构事件才有 alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _revenue_growth,
        "unit": "percent",
        "inputs": ["revenue_growth"],
    },
    "profit_growth": {
        "description": "净利润增长率%同比(最新已知财报)。高=盈利成长。"
                       "【回测08-31证伪】利润增速无alpha(基数效应/一次性损益噪声), 仅营收增速(revenue_growth)有alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _profit_growth,
        "unit": "percent",
        "inputs": ["profit_growth"],
    },
    "debt_to_asset": {
        "description": "资产负债率%(最新已知财报)。高=高杠杆(风险), 低=财务稳健(质量, 做多低值)。"
                       "【回测08-31】高杠杆显著跑输(h=20 -0.82% t=-4.76)可做过滤器/排除项; 但做多低杠杆仅+0.1%无alpha",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _debt_to_asset,
        "unit": "percent",
        "inputs": ["debt_to_asset"],
    },
    # ── finance_pit 派生(丙 · 2026-10-31 · 用户裁决「乙丙都做」的丙) ──────────────
    # ⚠⚠ **三列都还没回测**。本节 description 里的「预期经济含义」是**先验**, ⛔ 不是 alpha 证据。
    #   要进生产必须过 `backtest_generated` 全闸门(PBO / permutation / DSR / 覆盖 / 缺失机制 / NW-t)。
    #   来源勘察见 `docs/audit-20261031/A3-bing-new-factor-candidates-20261031.md`。
    "fpit_sq_rev_yoy": {
        "description": "单季营收同比% = 100×(本季营收/上年同季营收−1), 单季口径。高=季度级营收动量强(成长)。"
                       "⚠⚠ **订正 2026-10-31**: 曾写「相关仅 0.289 ⇒ 是新增信息」—— 报告 §5.11 已自行作废该数"
                       "(四种口径下复现不出)。按**逐期横截面**重测(回测真正消费的口径): "
                       "**Q1 与 revenue_growth 是同一式子**(Pearson 0.9997, top-10% 名单重合 **0.985**, 数学恒等); "
                       "**Q2 0.8883/重合 0.741 · Q3 0.7587/重合 0.646** ⇒ 新排序只在 Q2/Q3。"
                       "⛔ **不是独立的新因子类别**, 已登记 NON_INDEPENDENT_FACTORS → revenue_growth。"
                       "⚠ Q4/年报结构性缺失(占 5.26% 观测) ⇒ 实质是 Q1–Q3 因子; 北交所整列 NaN(当前价格面板无 BJ, 无影响)。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_sq_rev_yoy,
        "unit": "percent",
        "inputs": ["fpit_sq_rev_yoy"],
    },
    "fpit_sale_exp_ratio": {
        "description": "单季销售费用率% = 100×销售费用/营业总收入。低=销售效率高/渠道成本低(做多低值)。"
                       "既有 29 列里**没有任何费用率**, 这是整类空白信息(成本侧而非利润侧)。"
                       "⚠ 跨行业中位从 有色金属 0.3% 到 美容护理 22.1% ⇒ **必须行业中性化**再看; "
                       "银行/保险不披露销售费用 ⇒ 金融段 NaN。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_sale_exp_ratio,
        "unit": "percent",
        "inputs": ["fpit_sale_exp_ratio"],
    },
    "fpit_cash_ratio": {
        "description": "货币资金/总资产% = 100×cash_equivalents/total_assets(点存量)。"
                       "高=现金厚/财务弹性大(质量、困境风险低)。既有 29 列无任何现金科目。"
                       "⚠ 金融业口径不可比(货币资金含存放央行/拆借) ⇒ 需行业中性化或剔除金融; 强季节性(年末回款)。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_cash_ratio,
        "unit": "percent",
        "inputs": ["fpit_cash_ratio"],
    },
    # ── finance_pit 派生 · 第二批 10 个(丙 · 2026-10-31) ─────────────────────
    # ⚠⚠ 十列**一次回测都没跑**。description 里的经济含义是**先验**, ⛔ 不是 alpha 证据。
    #   口径陷阱逐条写进各自 description(⛔ 不许只写在代码注释里 —— 消费者读的是 description)。
    "fpit_sq_np_yoy": {
        "description": "单季归母净利同比% = 100×(本季归母净利/上年同季−1), **单季**口径。高=季度级盈利动量强。"
                       "⚠ 口径: income 表是**单季**(实测 5,080 只里 Q1<Q2<Q3 仅 31.8%, YTD 必然≈100%); "
                       "上年同季为负/零 → NaN(负基数同比无经济意义)。"
                       "⚠ **Q4/年报结构性缺失** ⇒ 实质是 Q1–Q3 因子(同 fpit_sq_rev_yoy, Q4 观测仅约 5%)。"
                       "⚠⛔ 不要用 `indicator.inc_net_profit_annual` 代替: 实测它是**环比**"
                       "(与 QoQ[net_profit] r=0.998058), 不是同比; 也不用 `inc_net_profit_year_on_year` ——"
                       "那是含少数股东的 `net_profit` 单季同比(r=0.992986), ⛔ 不是归母口径(与归母只有 r=0.948170)。"
                       "⚠ 与既有 `profit_growth`(YTD) 是同一「利润增速」假设的两个口径, 已登记 NON_INDEPENDENT_FACTORS。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_sq_np_yoy,
        "unit": "percent",
        "inputs": ["fpit_sq_np_yoy"],
    },
    "fpit_fin_exp_ratio": {
        "description": "单季财务费用率% = 100×财务费用/营业总收入(**保留符号**)。低=利息负担轻(做多低值); "
                       "**负值=净利息收入**(现金充裕), ⛔ 禁止取绝对值 —— 符号本身就是经济含义。"
                       "⚠ 口径: 分子分母同为**单季**(income 表实测单季); **Q4/年报结构性缺失** ⇒ 年报季沿用 Q3 值(陈旧 3 个月, ⛔ 不是前视)。"
                       "⚠ 房地产/建筑杠杆天然高、金融业不适用 ⇒ 必须行业中性化或剔除金融(本列⛔未做中性化)。"
                       "既有 29 列没有任何费用率。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_fin_exp_ratio,
        "unit": "percent",
        "inputs": ["fpit_fin_exp_ratio"],
    },
    "fpit_inv_income_dep": {
        "description": "投资收益依赖度% = 100×投资收益/|利润总额|。低=利润更靠主业(盈余质量好, 做多低值); "
                       "A 股「扣非」异象的连续化版本。⚠ 分母门槛 |利润总额| > 0.01×总资产(否则占比爆到无意义 → NaN)。"
                       "⚠ 口径: income 表为**单季**; **Q4/年报结构性缺失** ⇒ 年报季沿用 Q3 值。"
                       "⚠ 投资收益可正可负(联营亏损); 缺失约 10% ⇒ NaN, ⛔ 不按 0 处理(⛔ 无 imputed 标记)。"
                       "⚠ 金融业依赖度结构性偏高 ⇒ 必须行业内看。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_inv_income_dep,
        "unit": "percent",
        "inputs": ["fpit_inv_income_dep"],
    },
    "fpit_nonop_dep": {
        "description": "营业外依赖度% = 100×(利润总额−营业利润)/|利润总额|。低=利润不含补助/处置损益(盈余质量好)。"
                       "⚠ 同一分母门槛(|利润总额| > 0.01×总资产)。⚠ 口径: **单季** income; **Q4/年报结构性缺失**。"
                       "⚠ 金融业该式恒≈0, 无区分度 ⇒ 应剔除金融。⚠ 与 fpit_inv_income_dep 有重叠但不同"
                       "(投资收益 vs 营业外收支), 两者相关性**未测**。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_nonop_dep,
        "unit": "percent",
        "inputs": ["fpit_nonop_dep"],
    },
    "fpit_wc_ratio": {
        "description": "净营运资本/总资产% = 100×(流动资产−流动负债)/总资产。高=短期偿债缓冲厚(做多高值); "
                       "负值=营运资本赤字。⚠ 口径: balance 是**点存量**(不是单季额); **Q4/年报结构性缺失** ⇒ "
                       "年报季沿用 Q3 值(陈旧, ⛔ 不是前视)。"
                       "⚠ 银行/非银不披露流动/非流动划分 ⇒ 整段 NaN(实测缺失约 2%, ⛔ 不是 0)。"
                       "⚠ 与既有 `current_ratio`(流动资产/流动负债)**不是同一式** —— 给定比率无法反解分子分母之差; "
                       "但两者相关性**未测**(本机正跑独占内存实测, ⛔ 未加载面板), 故未登记 NON_INDEPENDENT。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_wc_ratio,
        "unit": "percent",
        "inputs": ["fpit_wc_ratio"],
    },
    "fpit_ap_days": {
        "description": "应付账款周转天数 = 91.25×应付账款/营业成本(单季成本折 91.25 天)。高=占用上游资金能力强"
                       "(现金转化周期短, 做多高值); ⚠ 方向**非单调** —— 拉长也可能是支付困难(困境前兆), "
                       "`high` 是 a-priori 赌注(⛔ 不是回测结论)。"
                       "⚠ 口径: 分母 `operating_cost` 是**单季**(⛔ 用 `total_operating_cost` 会混入费用, 口径不干净); "
                       "**Q4/年报结构性缺失** ⇒ 实质 Q1–Q3 因子。⚠ 金融业 `operating_cost` 缺失 → NaN; "
                       "单季成本有季节性 ⇒ 跨期比较宜用同季。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_ap_days,
        "unit": "days",
        "inputs": ["fpit_ap_days"],
    },
    "fpit_intang_ratio": {
        "description": "无形资产/总资产% = 100×无形资产/总资产。低=资产更「硬」(摊销/减值压力小)。"
                       "⚠ 口径: balance 是**点存量**; **Q4/年报结构性缺失** ⇒ 年报季沿用 Q3 值。"
                       "⚠ 中国报表的无形资产大量是**土地使用权**(公用事业/地产), ⛔ 不是技术资产 ⇒ 必须行业内看"
                       "(实测行业中位 煤炭 12.3% vs 银行 0.05%)。⚠ `goodwill` 全空 ⇒ 做不了纯商誉因子。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_intang_ratio,
        "unit": "percent",
        "inputs": ["fpit_intang_ratio"],
    },
    "fpit_icf_ratio": {
        "description": "投资活动现金流/总资产% = 100×投资活动净现金流/总资产(负=净流出)。低=扩张更克制"
                       "(过度投资代理)。⚠ 口径: cash_flow 表是**单季**流量, 分母是点存量总资产; "
                       "**Q4/年报结构性缺失** ⇒ 年报季沿用 Q3。⚠ 单季极不平滑(并购/理财到期会剧烈摆动) ⇒ 噪声大; "
                       "金融业的投资现金流主要是证券投资 ⇒ 必须剔除金融。⚠ 与 `asset_growth` 不是同一信息"
                       "(后者是存量增速)。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_icf_ratio,
        "unit": "percent",
        "inputs": ["fpit_icf_ratio"],
    },
    "fpit_ncf_ratio": {
        "description": "筹资活动现金流/总资产% = 100×筹资活动净现金流/总资产。低=更少靠外部输血"
                       "(高=摊薄/债务风险)。⚠ 口径: cash_flow 表是**单季**流量; **Q4/年报结构性缺失**; "
                       "强季节性(Q1 借款高峰)。⚠ 分红与借款混在同一净额里 ⇒ 高分红公司也会显示为净流出; "
                       "缺失约 4% 且偏向金融业。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit"],
        "params": {},
        "compute": _fpit_ncf_ratio,
        "unit": "percent",
        "inputs": ["fpit_ncf_ratio"],
    },
    "fpit_sue": {
        "description": "标准化预期外盈余 SUE = (eps_t−eps_{t−4})/σ, σ=std(过去 4 个同季差分, 至少 3 个)。"
                       "高=正向盈余意外(PEAD 载体)。⚠ 口径: `indicator.eps` 实测是**单季**(3,000 只×2018–2024 的 "
                       "16,930 组里 Q1<Q2<Q3 仅 21.8%, YTD 必然≈100%) —— ⛔ 不是 YTD 每股收益; "
                       "**Q4/年报结构性缺失** ⇒ t−4 常缺失, Q4 观测基本不可用; "
                       "需要 t..t−16 五个同季点 ⇒ **实测**第一个非空报告期 = **2018-09-30**"
                       "(`available_since` 单独登记; ⚠ 勘察报告 §3 写的「约 2020Q1」是按 eps 从 2016 起推算的, "
                       "已被生产库实测推翻 —— 2018Q1/Q2 为 0、2018Q3 有 1,383 个)。"
                       "⚠ σ<0.01 元 → NaN(⛔ 不产出天文数字); 亏损公司差分符号含义弱。"
                       "【⛔ 未回测 —— 无任何 alpha 证据】",
        "available_since": AVAILABLE_SINCE["finance_pit_sue"],
        "params": {},
        "compute": _fpit_sue,
        "unit": "score",
        "inputs": ["fpit_sue"],
    },
    "analyst_rating": {
        "description": "研报评级共识分(1=买入..5=卖出, 越低越看多, 前向填充至最新研报)。"
                       "做多低值=分析师最看多股(analyst revision drift 稀疏机构事件, 妙想MCP家族1)。"
                       "【09-02 10年重验见 reverify_10yr_factors.py】",
        "available_since": AVAILABLE_SINCE["analyst"],
        "params": {},
        "compute": _analyst_rating,
        "unit": "score",
        "inputs": ["analyst_score"],
    },
    "analyst_upside": {
        "description": "研报目标价上行空间=(目标最高价-现价)/现价(前向填充)。高=分析师预期涨幅大。"
                       "【09-02 10年重验】慢因子: 仅 h=20 活(毛+0.88% 净+0.25% t=9.68 PASS), h=5/10 动态成本后净转负"
                       "(-0.46%/-0.23%, t=3.73/6.50)。4年 t=12.74 → 10年 h20 t=9.68 略降。"
                       "目标价覆盖全年 18-33%(巨潮源, 2016-2026 均有), 非仅近期; 但覆盖仍偏大盘(tilt, 见 "
                       "[[finagent-analyst-upside-coverage]])。"
                       "【09-04/05 复权修复】分母改 close_nom(未复权, 与目标价同坐标系); 修复后 h20 test +0.756%"
                       "(t=7.37) 存活, vs全市场真实(+0.74%/20日), 唯一活信号。"
                       "【09-07 NW-t 重验】h20 净 t 4.35→1.24 翻号 FAIL, 且 regime 判定 sign_flip"
                       "(牛熊两段显著反向=样本内过拟合铁证, 见 [[finagent-nw-t-regime-harness]]) → 降级为死",
        "available_since": AVAILABLE_SINCE["analyst"],
        "params": {},
        "compute": _analyst_upside,
        "unit": "ratio",
        "inputs": ["analyst_tp", "close_nom"],
    },
    "rating_upgrade": {
        "description": "近N日研报评级调高次数(分析师修正漂移, 稀疏机构事件, 妙想家族1)。高=近期被上调最多",
        "available_since": AVAILABLE_SINCE["analyst"],
        "params": {"days": {"type": "int", "min": 1, "max": 20, "default": 5}},
        "compute": _rating_upgrade,
        "unit": "count",
        "inputs": ["upgrade"],
    },
    "moneyflow_surge": {
        "description": "主力净流入突变: main_net 相对自身近N日历史的 z-score(因果)。捕捉「净流入突然放大」的冲击分量, "
                       "区别于 main_net_flow 水平(已证伪=追高马甲)。广发金工口径=突变非水平。"
                       "正=异常流入(疑似机构进场早期), 负=异常流出。10 年覆盖(2016-01-04 起, 09-07 回补完成)",
        "available_since": AVAILABLE_SINCE["moneyflow"],
        "params": {"days": {"type": "int", "min": 5, "max": 60, "default": 20}},
        "compute": _moneyflow_surge,
        "unit": "zscore",
        "inputs": ["main_net"],
    },
    "smart_analyst": {
        "description": "聪明钱×分析师确认: 龙虎榜机构净买入强度(滞后1日) × 分析师看多度(3-评分)。"
                       "双确认=机构真金白银买 且 分析师背书。覆盖=dt_inst_net∩分析师, 比 dt_inst_net 更窄。"
                       "广发「聪明钱×分析师」交互: 检验双确认是否放大最强单因子 dt_inst_net",
        "available_since": AVAILABLE_SINCE["analyst"],
        "params": {"days": {"type": "int", "min": 3, "max": 20, "default": 10}},
        "compute": _smart_analyst,
        "unit": "mixed",
        "inputs": ["inst_net", "amount", "analyst_score"],
    },
    "holder_change": {
        "description": "股东户数变化率(筹码集中度): (最新披露户数/上一披露户数 − 1), ann_date PIT 前向填充。"
                       "负=户数减少=筹码集中(主力吸筹看多), 正=筹码分散(派发)。"
                       "数据墙新维度(股东户数), tushare stk_holdernumber 全历史(季频报告+交易所最新户数快照), 覆盖稀疏。",
        "available_since": AVAILABLE_SINCE["holder"],
        "params": {},
        "compute": _holder_change,
        "unit": "ratio",
        "inputs": ["holder_change"],
    },
    # ── 研究轨因子(09-19 登记, 原为库外脚本内定义) ──────────────────────────
    "max_ret_20": {
        "description": "MAX 效应(Bali 2011): 过去 20 日单日最大涨幅。高 MAX = 彩票偏好 → 未来负收益。"
                       "A股散户博彩偏好的直接测度, 与 idio_vol 同源但只取极值日。",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {},
        "compute": _max_ret_20,
        "unit": "percent",
        "inputs": ["change_pct"],
    },
    "idio_vol": {
        "description": "特质波动率(A股 IVOL 之谜): (个股日收益 − 当日全市场等权收益) trailing 20 日 std。"
                       "高特质波动 → 负收益(散户投机 + 卖空受限)。A股最强文档化异象; "
                       "⚠ 市场收益用横截面等权(非全回归) ⇒ market-adjusted 而非完整 Fama-French 残差。",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {},
        "compute": _idio_vol,
        "unit": "percent",
        "inputs": ["change_pct"],
    },
    "idio_skewness": {
        "description": "特质偏度(郑振龙 2013): 特质收益残差 trailing 20 日 skewness。正偏=彩票属性 → 负收益。"
                       "与 idio_vol 高度相关但**控偏度后 IVOL 之谜消失**一说即由此检验。",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {},
        "compute": _idio_skewness,
        "unit": "ratio",
        "inputs": ["change_pct"],
    },
    "amihud_illiq": {
        "description": "Amihud 非流动性: mean(|日涨跌幅| / 成交额, 20日)。价格冲击越大 → 流动性溢价越高 → 正收益。"
                       "换手率之外的**流动性第二维**(换手率=量, Amihud=价的冲击)。"
                       "⚠ 与 size 强相关 ⇒ 必须 neutralize='sector,size' 剥掉小盘 β 才看得见真信号。",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {},
        "compute": _amihud_illiq,
        "unit": "mixed",
        "inputs": ["change_pct", "amount"],
    },
    "updown_vol_ratio": {
        "description": "涨日量/跌日量(20日): 聪明钱在涨日还是跌日介入。>1 = 涨日放量(资金承接)。"
                       "机制近 dt_inst_net(机构净买入)的**公开价量近似** —— 不依赖龙虎榜席位数据, 覆盖稠密得多。",
        "available_since": AVAILABLE_SINCE["price"],
        "params": {},
        "compute": _updown_vol_ratio,
        "unit": "ratio",
        "inputs": ["volume", "change_pct"],
    },
    "accrual_proxy": {
        "description": "应计异象(Sloan 1996): (eps_diluted − ocfps) / |bvps| = 净利润里未被经营现金流支撑的"
                       "「纸面利润」占比。高应计 → 未来负收益(投资者功能锁定于总盈余)。"
                       "28 个原基本面因子里**唯一缺失**的维度(盈利质量/持续性, 区别于盈利水平 roe/net_margin)。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _accrual_proxy,
        "unit": "ratio",
        "inputs": ["eps_diluted", "ocfps", "bvps"],
    },
    "asset_growth": {
        "description": "资产增长效应(Cooper 2008): 总资产同比增长率(%)。扩张越快 → 未来收益越低"
                       "(激进扩产/并购/增发 = 管理层过度自信负信号)。**资产负债表存量维度**(原库未测列)。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _asset_growth,
        "unit": "percent",
        "inputs": ["asset_growth"],
    },
    "equity_growth": {
        "description": "净资产增速(%): 与资产增速同源但**剥离负债扩张**, 高送转/股本扩张的次生负效应。"
                       "两者同时登记是为了让 PBO/族检验能判「是否只是同一维度的马甲」。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _equity_growth,
        "unit": "percent",
        "inputs": ["equity_growth"],
    },
    "current_ratio": {
        "description": "流动比率(流动资产/流动负债, 倍): 短期偿债能力, 低 = 财务困境尾部风险"
                       "(退市/爆雷前兆)。**困境维度**(原库只有 debt_to_asset = 杠杆维度, 两者不等价)。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _current_ratio,
        "unit": "multiple",
        "inputs": ["current_ratio"],
    },
    "quick_ratio": {
        "description": "速动比率(剔除存货, 倍): 比 current_ratio 更严的困境信号(存货变现能力差的行业尤其)。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _quick_ratio,
        "unit": "multiple",
        "inputs": ["quick_ratio"],
    },
    "operating_margin": {
        "description": "营业利润率(%): 剔除非经常性损益, 比 net_margin **更干净的盈利质量**测度。"
                       "⚠ 实测值域有极端值(全表 min −1694 万 / max 70 万, 系分母近零所致), "
                       "回测走横截面 rank ⇒ 只影响该行排名位置不影响其余样本次序。",
        "available_since": AVAILABLE_SINCE["fundamental"],
        "params": {},
        "compute": _operating_margin,
        "unit": "percent",
        "inputs": ["operating_margin"],
    },
    # ── 竞赛池 A13 四因子(2026-09-26 补登) ──────────────────────────────────
    "bm_ttm": {
        "description": "账面市值比 TTM = 1/PB(baostock `valuation_baostock_hist.pb`)。高=便宜(价值)。"
                       "⚠ **不是新假设**: 与已有 `pb`(tushare 源, direction=low)同源, "
                       "双源对账 MAPE 2.66% / 21% 行差 >1%; 而回测按横截面 rank 选股 ⇒ "
                       "单调取倒数不改变排序。实测与 `pb` 的**选股重合度**(top-10%, 逐日)见下。"
                       "【回测(2026-09-26, since=2016-01-04)】【回测 2026-09-26, since=2016-01-04, selection=0.10, neutralize=sector,size】h=5/10/20 **全 FAIL**: 毛t=−0.30/−0.16/−0.11 · 净t=−2.22/−1.11/−0.64 · DSR 0.0053/0.0077/0.0089(全部远低于 0.95, T=48)。⭐ 失败门含「test超额>0且|t|>=2」⇒ **test 段超额为负**(不是「不够显著」, 是**反向**), 与 `pb` 的记录同结论(价值在 test 段反转)。⭐ 实测与 `pb` 逐日 top-10% 选股重合度 **0.9728**(Jaccard 0.9312, p10 0.9354) ⇒ **判定: 不是新假设**。复跑命令 `python -X utf8 scripts/_a13_contest_pool_readonly.py --horizons 5,10,20`。",
        "available_since": AVAILABLE_SINCE["valuation_baostock_hist"],
        "params": {},
        "compute": _bm_ttm,
        "unit": "ratio",
        "inputs": ["pb_bs"],
    },
    "sp_ttm": {
        "description": "市销率倒数 TTM = 1/PS(baostock 同表 `.ps_ttm`)。高=便宜(价值)。"
                       "⚠ 与已有 `ps_ttm` 是**同一个 PS 假设**(⚠ 原文写「那个因子 declared 起点 2025-08-01 "
                       "已过期 ⇒ 从未被真测过」—— 该声明已于 2026-10-09 订正为 2016-01-04 ⇒ **该理由不再成立**; "
                       "⛔ 保留的历史事实 = 当初 `sp_ttm` 确为该假设在 10 年窗口上的首次实测)。"
                       "【回测(2026-09-26, since=2016-01-04)】【回测 2026-09-26, since=2016-01-04, selection=0.10, neutralize=sector,size】h=5/10/20 **全 FAIL**: 毛t=−0.43/−0.36/−0.33 · 净t=−2.65/−1.47/−0.96 · DSR 0.0036/0.0045/0.0049(T=48)。⚠ 失败门含「test超额>0」⇒ test 段超额为负。⭐ 这条**同时是 `A11` 那步「把 ps_ttm 重跑在同口径窗口」的**近似答案**(与 `ps_ttm` 选股重合度实测 0.9980 ⇒ 同假设): **PS 在 10 年窗口上仍然 FAIL**。⛔ 但 `A11` 的另一半 `pcf_ncf` 本次未跑 ⇒ ⛔ 不能据此说 A11 已闭。",
        "available_since": AVAILABLE_SINCE["valuation_baostock_hist"],
        "params": {},
        "compute": _sp_ttm,
        "unit": "ratio",
        "inputs": ["ps_ttm"],
    },
    "bm_lf": {
        "description": "账面市值比 LF = 最近一份**年报**股东权益合计 / 总市值。高=便宜(价值)。"
                       "⚠ 与 `bm_ttm` 是**同一 PB 假设的两个口径**(LF=年报原值 vs TTM=厂商口径), "
                       "⛔ 不是两条独立假设。⚠ 用 `holder_equity_total`(含少数股东权益), ⛔ 非归母。"
                       "⚠ 窗口受 ths 覆盖限制(2021Q3~2025Q2)。"
                       "【回测(2026-09-26, since=2021-09-30)】【回测 2026-09-26, since=2021-09-30, selection=0.10, neutralize=sector,size】h=5/10/20 **全 FAIL(各败 6 门)**: 毛t=−0.83/−0.77/−0.91 · 净t=−2.13/−1.41/−1.29 · DSR 0.0011/0.0014/0.0011。⚠ 除「test超额>0」外还败「子区间符号一致>=0.75」与⭐「**缺失机制随机**(覆盖子集无系统偏倚)」⇒ 本因子的**非空率只有 0.3069**, 且失败门自己说这个覆盖子集**有系统偏倚** ⇒ ⛔ 该判决只对「有 ths 年报的 31% 子集」成立, **不可外推到全市场**。",
        "available_since": AVAILABLE_SINCE["ths_annual"],
        "params": {},
        "compute": _bm_lf,
        "unit": "ratio",
        "inputs": ["total_mv", "ths_book_lf"],
    },
    "ev_ebit_lyr": {
        "description": "EV/EBIT(最近年报) = (市值 + **总负债** − 现金) / 营业利润。低=便宜(价值)。"
                       "⚠⚠ **EV 被数据改写**: `ths_balance_sheets.total_debt` 实测 ≡ **总负债**"
                       "(会计恒等式残差 p5/p50/p95 全=0), ⛔ 不是有息负债 ⇒ 本式含应付账款等经营性"
                       "负债, 对金融股无意义。⛔ 故**不能**当作平台侧 `v_ev_ebit_lyr` 的等价复现, "
                       "只是本仓能拿到的同族近似。⚠ EBIT 用年报累计值(⛔ 不用最新季: 年内累计会跳 4 倍)。"
                       "⚠ PIT 锚 = `fundamental_indicators.pub_date`(+1 日), ⛔ 非 ths 自己的日期列"
                       "(实测其系统性晚约 1 年)。⚠ 窗口 2021Q3~2025Q2。"
                       "【回测(2026-09-26, since=2021-09-30)】【回测 2026-09-26, since=2021-09-30, selection=0.10, neutralize=sector,size】h=5/10/20 **全 FAIL(各败 6 门)**: 毛t=−0.77/−0.69/−0.81 · 净t=−2.05/−1.30/−1.15 · DSR 0.0014/0.0019/0.0015。⚠ **非空率仅 0.2377**, 且与 `bm_lf` 同样败在「**缺失机制随机**(覆盖子集无系统偏倚)」⇒ ⛔ 判决只对那 24% 子集成立, 且该子集**有系统偏倚**(能早披露大年报的是特定公司)。⚠ 结论**建在 4 年窗口**(2021Q3~2025Q2)上, ⛔ 不是 10 年结论。",
        "available_since": AVAILABLE_SINCE["ths_annual"],
        "params": {},
        "compute": _ev_ebit_lyr,
        "unit": "ratio",
        "inputs": ["total_mv", "ths_ebit_lyr", "ths_total_debt_lyr", "ths_cash_lyr"],
    },
}


# ── ⭐ 非独立因子（族大小口径：DSR 的 `n_trials` 该数几条假设）──────────────────
#
# ⭐⭐ 为什么要这张表（账本 `A13`，2026-09-30 用户点名授权后落地）：
#   `factor_backtester.DSR_N_TRIALS` 原来是 `len(FACTORS)` = 「库里有几个因子」。
#   ⚠ 而 DSR 的 `n_trials` 在定义上数的是「**同一宇宙累计搜索过的独立假设数**」
#   （`_deflated_sharpe` 的 docstring 逐字：「n_trials: 同一宇宙累计搜索的独立假设数」）
#   ⇒ ⭐ **两个概念不同**：库里 48 条，其中 3 条与已有因子**同源**（不是新假设）。
#
# ⚠⚠ **判据不是「重合度阈值」**（⭐ 这一点很重要）：
#   我一度想照外部顾问的建议做「两两选股重合度 ≥0.95 ⇒ 连通分量聚类」——
#   ⚠ 但那个阈值会把 `bm_lf`（与 `bm_ttm` 重合度实测 **0.8261**）**漏掉** ⇒ 给出 46 ⛔ 与事实不符。
#   ⭐ 正确的判据是**假设层**：它是不是**同一个经济假设的另一个口径** ——
#   这由该因子**自己的 description** 判定（见下表 `basis` 列，每条都引了原文）。
#
# ⭐ 登记项（⚠ 每条都能在 `FACTORS[...]["description"]` 里找到依据）：
NON_INDEPENDENT_FACTORS: dict[str, tuple[str, str]] = {
    # 因子           参考因子        依据（⭐ 引该因子自己的 description / 实证）
    "bm_ttm": ("pb",
               "= 1/PB（baostock pb）。与已有 `pb`(tushare 源, direction=low) **同源**；"
               "实测逐日 top-10% 选股重合度 **0.9728**（Jaccard 0.9312）"),
    "sp_ttm": ("ps_ttm",
               "= 1/PS。与已有 `ps_ttm` 是**同一个 PS 假设**；实测选股重合度 **0.9980**"),
    "bm_lf":  ("bm_ttm",
               "⚠ **与 `bm_ttm` 是同一 PB 假设的两个口径**（LF=年报原值 vs TTM=厂商口径），"
               "⛔ 不是两条独立假设（⭐ 注意：它的重合度只有 **0.8261** ⇒ "
               "**若按阈值判会被漏掉** —— 这正是本表不用阈值的原因）"),
    "fpit_sq_rev_yoy": ("revenue_growth",
               "⚠ **与 `revenue_growth` 是同一「营收增速」假设的两个口径**（单季 YoY vs YTD 累计 YoY），"
               "与 `bm_lf`/`bm_ttm` 同构。2026-10-31 实测（逐期横截面，`logs/tmp/probe_f1_caliber_20261031.py`）："
               "**Q1 Pearson 0.9997 / top-10% 名单重合 0.985**（Q1 的 YTD 就是单季，数学恒等）、"
               "Q2 0.8883 / 0.741、Q3 0.7587 / 0.646；日频 **逐日 top-10% 重合 77.2%**（最低 58.9%）⇒ "
               "**大部分同序，新排序只在 Q2/Q3**。⚠ 旧版曾据 Pearson **0.289** 判它是「新信息」—— "
               "报告 §5.11 已自行作废该数（四种口径下复现不出），且回测按**排名**选股 ⇒ Pearson 判不了排序。"
               "⇒ 在「与 revenue_growth 正交化后仍有增益」被独立回测证伪之前，⛔ 不计为独立假设。"),
    "fpit_sq_np_yoy": ("profit_growth",
               "⚠ **与 `profit_growth` 是同一「利润增速」假设的两个口径**（单季归母 YoY vs YTD 累计），"
               "与 `fpit_sq_rev_yoy`→`revenue_growth` 完全同构（判据=**假设同源**，⛔ 不是重合率阈值）。"
               "⚠ 两者的逐期相关性**未测**（本机正跑独占内存实测，⛔ 未加载面板）；"
               "⚠ 且 `profit_growth` 自己已被 08-31 回测证伪（基数效应/一次性损益噪声）⇒ "
               "本列在「与 profit_growth 正交化后仍有增益」被独立回测证明之前，⛔ 不计为独立假设。"),
}
# ⚠ **自检（默认拒绝）**：每个键与每个参考因子都必须**真的在库**里，
#   否则本表会静默地少算/多算 —— 而那会让 DSR 的门槛**悄悄偏掉**。
for _f, (_ref, _why) in NON_INDEPENDENT_FACTORS.items():
    if _f not in FACTORS:
        raise ValueError("NON_INDEPENDENT_FACTORS 里的 %r 不在 FACTORS 里（表与库不同步）" % _f)
    if _ref not in FACTORS:
        raise ValueError("NON_INDEPENDENT_FACTORS[%r] 引的参考因子 %r 不在 FACTORS 里" % (_f, _ref))
    if not (_why or "").strip():
        raise ValueError("NON_INDEPENDENT_FACTORS[%r] 缺依据 —— ⛔ 不许登记无理由的非独立" % _f)


def independent_factor_count() -> int:
    """⭐ **独立假设数** = `len(FACTORS)` − 非独立因子数。⚠ DSR 的 `n_trials` 应当用它。

    ⚠ 它**必须**随 `FACTORS` 一起变：清空 `NON_INDEPENDENT_FACTORS` ⇒ 退化成 `len(FACTORS)`
    （= 旧口径）；⭐ 而**加了因子但判断仍同源** ⇒ 必须同时登记进那张表 ✓
    """
    return len(FACTORS) - len(NON_INDEPENDENT_FACTORS)


# ── 因子方向(单一事实源) ────────────────────────────────────────────────────
# 每个因子「做多高值(high=动量/质量/净买入)」还是「做多低值(low=反转/便宜/低杠杆/低开)」。
# 方向是因子本体属性(不是某个消费者的局部口径), 故登记在这里与 FACTORS 同文件 ——
# 新增因子必须同时在这里登记方向, 否则 factor_direction() 的完整性自检会报漏
# (确保「以后的因子」不被静默默认成 high 而跑错方向, 见 [[finagent-dynamic-constraint-design]] §1)。
FACTOR_DIRECTION: dict[str, str] = {
    # 量价技术
    "ret": "high", "rel_ret": "high", "turnover_avg": "high", "turnover_zscore": "low",
    "vol_ratio": "high", "close_pos": "high", "ret_vol": "high", "gap": "low",
    # 板块
    "sector_ret": "high", "sector_rel_ret": "high",
    # 估值(做多便宜=低值)
    "pe_ttm": "low", "pb": "low", "size": "low", "ps_ttm": "low", "pcf_ncf": "low",
    # 机构事件(做多净买入/看多=高值)
    "dt_inst_net": "high", "insider_net": "high", "block_premium": "high", "block_inst_net": "high",
    # 资金流
    "main_net_flow": "high", "super_large_flow": "high", "moneyflow_surge": "high",
    # 基本面质量(做多高质=高值)
    "roe": "high", "roa": "high", "net_margin": "high",
    "revenue_growth": "high", "profit_growth": "high", "debt_to_asset": "low",
    # finance_pit 派生(丙 · 2026-10-31)。⚠ 这三条是 **a-priori 设计赌注**, ⛔ 不是回测结论:
    #   sq_rev_yoy 高 = 单季营收动量强（成长股先验）· sale_exp_ratio 低 = 销售效率高（成本先验）
    #   · cash_ratio 高 = 现金厚/困境风险低（质量先验）。三个都【未回测】。
    "fpit_sq_rev_yoy": "high", "fpit_sale_exp_ratio": "low", "fpit_cash_ratio": "high",
    # finance_pit 派生 · 第二批 10 个(丙 · 2026-10-31)。⚠ 同样全是 **a-priori 设计赌注**, ⛔ 不是回测结论:
    #   sq_np_yoy 高=盈利动量 · fin_exp_ratio 低=利息负担轻(负值=净利息收入) ·
    #   inv_income_dep 低=利润靠主业 · nonop_dep 低=不靠补助/处置 ·
    #   wc_ratio 高=短期缓冲厚 · ap_days 高=占用上游资金(现金周期短) ·
    #   intang_ratio 低=资产更硬(摊销/减值压力小) · icf_ratio 低=扩张克制 ·
    #   ncf_ratio 低=少靠外部输血 · sue 高=正向盈余意外。十个都【未回测】。
    "fpit_sq_np_yoy": "high", "fpit_fin_exp_ratio": "low", "fpit_inv_income_dep": "low",
    "fpit_nonop_dep": "low", "fpit_wc_ratio": "high", "fpit_ap_days": "high",
    "fpit_intang_ratio": "low", "fpit_icf_ratio": "low", "fpit_ncf_ratio": "low",
    "fpit_sue": "high",
    # 研报(analyst_rating 低值=越看多)
    "analyst_rating": "low", "analyst_upside": "high", "rating_upgrade": "high",
    # 交互
    "smart_analyst": "high",
    # 筹码集中度(做多户数减少=筹码集中=低值)
    "holder_change": "low",
    # 研究轨因子(09-19 登记; 方向取自文献原假设, 与库外脚本 CANDIDATES 声明逐字一致)
    "max_ret_20": "low", "idio_vol": "low", "idio_skewness": "low",
    "amihud_illiq": "high", "updown_vol_ratio": "high",
    "accrual_proxy": "low", "asset_growth": "low", "equity_growth": "low",
    "current_ratio": "high", "quick_ratio": "high", "operating_margin": "high",
    # 竞赛池 A13(2026-09-26): 账面市值比/市销率倒数 = 做多**高**值(高 BM/高 SP = 便宜);
    # EV/EBIT 是价格倍数 ⇒ 与 pe_ttm 同族, 做多**低**值。
    "bm_ttm": "high", "sp_ttm": "high", "bm_lf": "high", "ev_ebit_lyr": "low",
}


def factor_direction(name: str) -> str:
    """因子规范方向(单一事实源)。未登记 → 返回 'high' 但走 check_direction_complete 兜底。"""
    return FACTOR_DIRECTION.get(name, "high")


def check_direction_complete() -> list[str]:
    """完整性自检: 返回 FACTORS 里缺方向登记的因子(新增因子忘了登记方向 → 这里报漏)。"""
    return [f for f in FACTORS if f not in FACTOR_DIRECTION]


# ── 因子方向【类别】(测量 · ⛔ 不是定义) ─────────────────────────────────────
# ⚠ 与上面 `FACTOR_DIRECTION` **不是同一件事**, 别把两者混成一轴:
#   · `FACTOR_DIRECTION`  = **a-priori 设计决定**(「我们赌这个方向」), 手写在这里**正当**。
#   · `DIRECTION_CLASSES` = **回测测出来的方向**, 是**会变的测量** ⇒ ⛔ **绝不写进 FACTORS**。
#     本仓两条明文规矩: ①「人手维护的数必然腐烂 ⇒ 写命令别写数字」;
#     ②「一个「刚做完」的测量是【时点量】不是【状态量】…… 把时点量写成状态 ⇒ 它一分钟内就变假」。
# ⇒ 形状 = **派生访问器** `direction_class(name)`: 每次现读权威源, ⛔ 不落盘 · ⛔ 不加列 · ⛔ 不写库。
#
# 权威源 = `factor_hypotheses.metrics`(**只读**)里由 `factor_backtester._verdict`
#   (MC-2, 提交 `f860945b`) 产出的 `verdict.direction_signal` ∈ {+1, -1, None}。
#   ⛔ 不读 `factor_registry`(那要 ALTER 加列 ⇒ 撞「权限/schema 仍冻」);
#   ⛔ 不从历史 `test_excess`/`test_t` 自行复算(那是自编尺子 —— 顾问 2026-10-08 轮8 Q4=(a) 点名)。
# 出处: 用户 2026-10-08 裁决「MC-1=采纳」(`docs/decision-mc-1to4-20261008.md:130`) +
#   解冻条第六次`docs/anchor/MECH-FROZEN.md`① + 顾问四轮
#   (`docs/audit-20261008/deepseek-mc1-landing-20261008.md` 与 `…landing2…md`)。
DIRECTION_CLASSES = ("as_registered", "reversed_significant", "near_zero")

# 哨兵: 「**没有这次测量**」。⛔ 必须与「测了但不显著」(`direction_signal` 键存在且值为 `None`)
#   区分开 —— 后端那个 `None` 按 MC-2 语义是**真结果**(非显著), 而本哨兵是**未知**。
#   (本仓同族教训 `_row_is_method_flip`/`_row_bc`: 「缺失=零对象」与「缺失=旧语义」方向相反。)
_UNMEASURED = object()


def direction_class_from_row(name: str, row_direction: str | None,
                             direction_signal=_UNMEASURED) -> str | None:
    """**纯函数**核心 —— 由「一行 `factor_hypotheses` 的三个量」判方向类别。⛔ 不碰 IO。

    返回值(⚠ 三值 + `None`; `None` = **未知/未测/无登记方向**, ⛔ **绝不冒充** `near_zero` ——
      那正是 `factor_researcher._row_bc_class` 逐字要防的「把未测量报成已测量」假阳性):

      `"as_registered"`         显著, 且方向与 `FACTOR_DIRECTION[name]` **一致**
      `"reversed_significant"`  显著, 但与登记方向**相反**(= 反向腿)
      `"near_zero"`             **测了但不显著**(生产者写了该键且值为 `None` ⇒ MC-2 语义)
      `None`                    其余一切: 未测 / 历史缺键 / 裸串 / 该因子**无登记方向** / 无行

    ⚠ **参照系**(顾问 2026-10-08 轮8 Q1=(a)): `direction_signal` 只相对**被检验的方向**
      (逐行的 `direction`, LLM 提的), 而 `as_registered` 要相对**登记方向**
      (`FACTOR_DIRECTION`)。两者实测**已真的分开过**(`factor_hypotheses` id=1 `rel_ret`:
      行里 `direction='low'` 而登记 `'high'`) ⇒ ⭐ **被检 ≠ 登记时, 因 high/low 互为反向腿,
      必须把符号翻转**后再判。⛔ 只读 `direction_signal` 会把它判反。
    ⚠ **无登记方向**(实测 48 条里 `FACTORS` 有、而 `FACTOR_DIRECTION` 没有的因子; 库内 14/17 行属此)
      ⇒ 两个**方向类**一律 `None`(轮8 Q2=(a): ⛔ 不拿 LLM 提议冒充登记方向)。
      但 `near_zero` **不依赖登记方向**, 故仍返回(组合两条裁决, 非新口径)。
    ⚠ **默认拒绝**: 任何不在枚举/不在 {high,low} 的值一律 `None`, ⛔ 不猜。
    ⚠ 但 `direction_signal` **只按数值判**, ⛔ 不按类型: `1` / `1.0` / `True` **都**算 `+1`
      (3 个都是「数值等于 +1」这**同一个**意思); 而非 ±1 的数(`2.5`/`0`)与字符串 `"1"` 一律 `None`。
    """
    if direction_signal is _UNMEASURED:
        return None                      # 未测 / 缺键 / 无行 ⇒ 未知
    if direction_signal is None:
        return "near_zero"               # 键在、值 None ⇒ 测了, 非显著(MC-2 语义)
    # ⚠ 取值按【值】判, ⛔ 不按【类型】判: 上游写 `1` / `1.0` / `True` 都是同一个意思「+1」。
    #    ⛔ 反过来(按类型把 `1.0` 判成未知)的代价是**静默** —— 真测量被读成「未测」,
    #    而两者外观完全相同([[work-style-guard-wrong-missing-value]]: 守卫猜错了上游的表示)。
    try:
        s = int(direction_signal)        # 1.0→1 · True→1 · "1"→1(下一行拒) · nan/inf 抛
    except (TypeError, ValueError, OverflowError):
        return None                      # 非数 / nan / inf ⇒ 未知
    if s != direction_signal or s not in (1, -1):
        return None                      # 2.5 · 0 · 2 · "1" ⇒ 未知(⛔ 不猜)
    reg = FACTOR_DIRECTION.get(name)
    if reg not in ("high", "low"):
        return None                      # 无登记方向 ⇒ 「as_registered」无定义
    if row_direction not in ("high", "low"):
        return None                      # 被检方向本身非法 ⇒ 未知
    if row_direction != reg:
        s = -s                           # 被检 ≠ 登记 ⇒ 翻转(反向腿)
    return "as_registered" if s > 0 else "reversed_significant"


def _latest_metrics_row(name: str, db: str | None = None) -> dict | None:
    """读 `factor_hypotheses` 里该 factor **id 最大**(= 最近一次)那一行。**只读**。

    ⚠ 取 id 最大 = 最近一次; **缺 `direction_signal` 就回未知, ⛔ 不回退旧行**
      (顾问 2026-10-08 轮8 Q3=(a) 逐字)。⚠ 实测 `accrual_quality` 有 2 行(id 7 / 13)。
    ⚠ 只读连接 `mode=ro`(先例 `factor_researcher.dead_factors(readonly=True)`);
      ⛔ **不调 `_init_db()`**(那一句会对生产库做 DDL)。
    ⚠ 表不存在 / 连不上 / 解析失败 ⇒ 回 `None`(= 未知), ⛔ **不静默当成「没有方向」**。
    """
    import json as _json
    import sqlite3 as _sqlite3
    if db is None:
        # ⚠ **函数内 import**: `factor_backtester` 反向 import 本模块 ⇒ 模块级会成环。
        #   (本仓既有同款: `factor_researcher.py:1037` 的 `from src.agent.family_wise import …`)
        from src.agent.factor_backtester import DB as _db
        db = _db
    # ⚠ URI 的 file: 形式用正斜杠最稳(Windows 反斜杠在 URI 里是转义符) —— 同 dead_factors。
    uri = "file:%s?mode=ro" % str(db).replace("\\", "/")
    try:
        c = _sqlite3.connect(uri, uri=True)
    except _sqlite3.Error:
        return None
    try:
        c.execute("PRAGMA busy_timeout=5000")
        has = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='factor_hypotheses'").fetchone()
        if not has:
            return None
        r = c.execute("SELECT id, direction, metrics FROM factor_hypotheses "
                      "WHERE factor=? ORDER BY id DESC LIMIT 1", (name,)).fetchone()
    except _sqlite3.Error:
        return None
    finally:
        c.close()
    if not r:
        return None
    rid, tested, m = r
    sig = _UNMEASURED
    if m is not None:
        try:
            mm = _json.loads(m)
        except Exception:
            mm = None
        # ⚠ `mm["verdict"]` 实库有 **dict / 裸串两种历史形状** ⇒ 唯一的 shape-tolerant 入口是
        #   `family_wise.verdict_str`(它**只**给 verdict 字符串, 故本处只用它当**形状闸**,
        #   过了闸再从同一个 dict 取兄弟键 `direction_signal` —— ⛔ 不是第二套形状规则)。
        if isinstance(mm, dict):
            from src.agent.family_wise import verdict_str as _vs
            if _vs(mm) is not None:
                vd = mm.get("verdict")
                if isinstance(vd, dict) and "direction_signal" in vd:
                    sig = vd.get("direction_signal")
    return {"id": rid, "direction": tested, "direction_signal": sig}


def direction_class(name: str, db: str | None = None) -> str | None:
    """因子方向**类别**(派生访问器 · 权威源 = `factor_hypotheses.metrics` 只读)。

    见 `DIRECTION_CLASSES` 的模块级注释与 `direction_class_from_row` 的口径。
    `db` 仅用于测试注入; 默认取 `factor_backtester.DB`(= 生产库 `market_data.db`)。
    """
    row = _latest_metrics_row(name, db=db)
    if row is None:
        return None
    return direction_class_from_row(name, row["direction"], row["direction_signal"])


def list_factors() -> list[dict]:
    """给 LLM 的数据字典: [{name, description, available_since, params, unit, inputs, direction}]。

    unit/inputs 供「单位/尺度审计」(factor_units.py) 与 LLM 假设生成使用 ——
    组合因子时必须知道每个分量的量纲, 避免尺度混搭(见 [[finagent-regime-dependence-verdict]])。
    direction 是因子方向单一事实源(FACTOR_DIRECTION), 供回测/审判/环境分解统一取用。
    """
    out = []
    for name, f in FACTORS.items():
        out.append({
            "name": name,
            "description": f["description"],
            "available_since": f["available_since"],
            "params": f["params"],
            "unit": f["unit"],
            "inputs": f["inputs"],
            "direction": factor_direction(name),
        })
    return out


def raw_columns() -> list[dict]:
    """给 LLM 的数据字典: `factor_backtester._load_qfq` + `_data()` 产出的宽表原始列(立项B 因子生成)。

    `list_factors()` 是 28 积木词典(组合/条件化用); 生成闭环需要更底层的「原始列词典」——LLM 写
    `compute(df)->Series` 时要精确知道 df 里有哪些原始列可引用、各自量纲、以及哪些列盘后披露须
    `shift(1)` 才有因果性。列名与 `_load_qfq` 实际产出逐位对齐(此处是唯一事实源, 改 `_load_qfq`
    加列须同步这里, 否则 LLM 会引用不存在的列崩溃)。

    返回 [{name, family, dtype, unit, meaning, caveat?}]。caveat 是「因果纪律」提醒, 生成 prompt 会
    把它拼进去做硬约束(盘后披露列 shift(1) 铁律)。
    """
    return [
        # ── 结构(非因子输入, 供过滤/排除用) ──
        {"name": "code", "family": "结构", "dtype": "str", "unit": "",
         "meaning": "股票代码(6位)"},
        {"name": "date", "family": "结构", "dtype": "str", "unit": "",
         "meaning": "交易日(YYYY-MM-DD)"},
        {"name": "is_st", "family": "结构", "dtype": "bool", "unit": "",
         "meaning": "是否ST(涨跌幅限 5%)", "caveat": "仅供排除, 别当 alpha 来源"},
        {"name": "delist", "family": "结构", "dtype": "str", "unit": "",
         "meaning": "退市日(前视未来, 仅供回测器剔除, 别引用)"},
        # ── 价格/量价(前复权 qfq 表) ──
        {"name": "close", "family": "价格", "dtype": "float", "unit": "元(前复权)",
         "meaning": "收盘价", "caveat": "送转断点(|日收益|>30%)已置 NaN"},
        {"name": "open", "family": "价格", "dtype": "float", "unit": "元(前复权)", "meaning": "开盘价"},
        {"name": "high", "family": "价格", "dtype": "float", "unit": "元(前复权)", "meaning": "最高价"},
        {"name": "low", "family": "价格", "dtype": "float", "unit": "元(前复权)", "meaning": "最低价"},
        {"name": "pre_close", "family": "价格", "dtype": "float", "unit": "元(前复权)", "meaning": "昨收价"},
        {"name": "close_nom", "family": "价格", "dtype": "float", "unit": "元(未复权)",
         "meaning": "未复权收盘价", "caveat": "供与未复权目标价相减, 勿与 qfq close 混用算收益"},
        {"name": "change_pct", "family": "量价", "dtype": "float", "unit": "%",
         "meaning": "涨跌幅", "caveat": "送转断点已置 NaN"},
        {"name": "turnover", "family": "量价", "dtype": "float", "unit": "%", "meaning": "换手率"},
        {"name": "volume", "family": "量价", "dtype": "float", "unit": "股", "meaning": "成交量",
         "caveat": "实测为股(Sina口径, amount/volume≈close), 非手; 量比等取比值的因子不受单位影响"},
        {"name": "amount", "family": "量价", "dtype": "float", "unit": "元", "meaning": "成交额"},
        # ── 估值 ──
        {"name": "pe_ttm", "family": "估值", "dtype": "float", "unit": "倍",
         "meaning": "滚动市盈率", "caveat": "负值=亏损股"},
        {"name": "pb", "family": "估值", "dtype": "float", "unit": "倍", "meaning": "市净率"},
        {"name": "pb_bs", "family": "估值", "dtype": "float", "unit": "倍",
         "meaning": "市净率(baostock 第二源, 与 pb 同 (code,date) 对账 MAPE 2.66%)",
         "caveat": "2016-01-04 起有值; 与 pb 非同序列, 别混用"},
        {"name": "ps_ttm", "family": "估值", "dtype": "float", "unit": "倍",
         "meaning": "市销率", "caveat": "仅 2025-08 起有值"},
        {"name": "pcf_ncf", "family": "估值", "dtype": "float", "unit": "倍",
         "meaning": "市现率", "caveat": "仅 2025-08 起有值"},
        # ── 规模 ──
        {"name": "total_mv", "family": "规模", "dtype": "float", "unit": "万元", "meaning": "总市值"},
        {"name": "circ_mv", "family": "规模", "dtype": "float", "unit": "万元", "meaning": "流通市值"},
        # ── 分类 ──
        {"name": "industry", "family": "分类", "dtype": "str", "unit": "",
         "meaning": "申万一级行业", "caveat": "当前快照(无历史PIT)"},
        # ── 机构事件(盘后披露 → 因子内须 shift(1)) ──
        {"name": "inst_net", "family": "机构事件", "dtype": "float", "unit": "元",
         "meaning": "龙虎榜机构席位净买入额(当日)", "caveat": "盘后披露, 用前须 shift(1)"},
        {"name": "insider_net", "family": "机构事件", "dtype": "float", "unit": "%",
         "meaning": "股东增减持净 signed change_ratio", "caveat": "盘后公告→已映射次日可用(别自己再 shift)"},
        {"name": "block_wp", "family": "机构事件", "dtype": "float", "unit": "%×元",
         "meaning": "大宗交易折溢价率×成交额", "caveat": "盘后披露, 用前须 shift(1)"},
        {"name": "block_amt", "family": "机构事件", "dtype": "float", "unit": "元",
         "meaning": "大宗交易成交额", "caveat": "盘后披露, 用前须 shift(1)"},
        {"name": "block_inst_net", "family": "机构事件", "dtype": "float", "unit": "元",
         "meaning": "大宗交易机构专用净买入", "caveat": "盘后披露, 用前须 shift(1)"},
        # ── 资金流(盘后即知, 无 look-ahead) ──
        {"name": "main_net", "family": "资金流", "dtype": "float", "unit": "%",
         "meaning": "主力净流入占比(东财口径)"},
        {"name": "super_large", "family": "资金流", "dtype": "float", "unit": "%",
         "meaning": "超大单净流入占比"},
        {"name": "large", "family": "资金流", "dtype": "float", "unit": "%", "meaning": "大单净流入占比"},
        # ── 基本面(季频, 已 as-of join 做 PIT, 别自己再 shift) ──
        {"name": "roe_avg", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "净资产收益率(平均)"},
        {"name": "roe_weighted", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "净资产收益率(加权)"},
        {"name": "roa", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "总资产收益率"},
        {"name": "net_margin", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "销售净利率"},
        {"name": "operating_margin", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "营业利润率"},
        {"name": "revenue_growth", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "营收增速"},
        {"name": "profit_growth", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "利润增速"},
        {"name": "equity_growth", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "净资产增速"},
        {"name": "asset_growth", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "总资产增速"},
        {"name": "debt_to_asset", "family": "基本面", "dtype": "float", "unit": "%", "meaning": "资产负债率"},
        {"name": "current_ratio", "family": "基本面", "dtype": "float", "unit": "倍", "meaning": "流动比率"},
        {"name": "quick_ratio", "family": "基本面", "dtype": "float", "unit": "倍", "meaning": "速动比率"},
        {"name": "eps_diluted", "family": "基本面", "dtype": "float", "unit": "元", "meaning": "稀释每股收益"},
        {"name": "bvps", "family": "基本面", "dtype": "float", "unit": "元", "meaning": "每股净资产"},
        {"name": "ocfps", "family": "基本面", "dtype": "float", "unit": "元", "meaning": "每股经营现金流"},
        # ── 竞赛池 A13: ths 年报口径(⛔ 只有年报, 且已 PIT as-of join, 别自己再 shift) ──
        {"name": "ths_ebit_lyr", "family": "基本面", "dtype": "float", "unit": "元",
         "meaning": "营业利润(最近一份**年报**的年内累计值)",
         "caveat": "仅年报(2021Q3~2025Q2 窗口); 已按 pub_date 做 PIT, 别自己再 shift; "
                   "⛔ 是年内累计值, 拿两个不同季度相减无意义"},
        {"name": "ths_book_lf", "family": "基本面", "dtype": "float", "unit": "元",
         "meaning": "股东权益合计(最近一份年报, **含少数股东权益**)",
         "caveat": "已做 PIT; ⛔ 非归母净资产, 与 bvps 不同源"},
        {"name": "ths_total_debt_lyr", "family": "基本面", "dtype": "float", "unit": "元",
         "meaning": "**总负债**(最近一份年报; 实测 ≡ total_liabilities, ⛔ 非有息负债)",
         "caveat": "已做 PIT; 用它算 EV 会含应付账款等经营性负债"},
        {"name": "ths_cash_lyr", "family": "基本面", "dtype": "float", "unit": "元",
         "meaning": "货币资金(最近一份年报)", "caveat": "已做 PIT"},
        # ── 研报(盘后发布, 已 as-of join 映射 signal_date) ──
        {"name": "analyst_score", "family": "研报", "dtype": "float", "unit": "分",
         "meaning": "评级共识分(前向填充)", "caveat": "已 as-of join, 别自己再 shift"},
        {"name": "analyst_tp", "family": "研报", "dtype": "float", "unit": "元",
         "meaning": "目标价共识(前向填充, 未复权)", "caveat": "与 close_nom 同口径"},
        {"name": "upgrade", "family": "研报", "dtype": "int", "unit": "次",
         "meaning": "调高评级次数(signal_date=盘后次日, 已对齐)", "caveat": "已映射 signal_date(盘后→次日), 别自己再 shift"},
        {"name": "downgrade", "family": "研报", "dtype": "int", "unit": "次",
         "meaning": "调低评级次数(signal_date=盘后次日, 已对齐)", "caveat": "已映射 signal_date(盘后→次日), 别自己再 shift"},
        # ── finance_pit 派生(丙 · 2026-10-31 · 已在报告期层面算好并 PIT as-of join, 别自己再 shift) ──
        # ⚠ 本组十三列(首批 3 + 第二批 10)的来源都是 `finance_pit`(zzshare PIT 快照), ⛔ 不是 `fundamental_indicators`;
        #   可用日 = 载荷自带 pubDate + 1 自然日(与基本面同源约定)。详见 `src/agent/finance_pit_factors.py`。
        {"name": "fpit_sq_rev_yoy", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "单季营收同比 = 100×(本季营收/上年同季营收−1), 单季口径, 上年同季基数≤0 时 NaN",
         "caveat": "已 PIT; ⛔ 不要再做 YTD 差分(本列已是单季); ⛔ Q4/年报结构性缺失(本列实为 Q1–Q3); "
                   "北交所股票整列为 NaN; "
                   "⚠⚠ **本列的报告期不一定等于同行的 `report_date`** —— 两列来自两条独立通路"
                   "(`finance_pit` vs `fundamental_indicators`), 实测 0.19% 的行上 pit 有更新一期而 fi 没有。"
                   "⇒ ⛔ **不要拿 `report_date` 当本列的「是第几季」标签**; 要做跨列算术请先按 pit 自己的可用日重取"},
        {"name": "fpit_sale_exp_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "单季销售费用率 = 100×销售费用/营业总收入, 分母≤1e6 元时 NaN",
         "caveat": "已 PIT; 银行/保险不披露销售费用 ⇒ 金融段 NaN; ⛔ Q4 缺失(年报季沿用 Q3)"},
        {"name": "fpit_cash_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "货币资金/总资产 = 100×cash_equivalents/total_assets(点存量)",
         "caveat": "已 PIT; 金融业口径不可比(需行业中性化); ⛔ Q4 缺失(年报季沿用 Q3); 北交所整列 NaN"},
        # ── finance_pit 派生 · 第二批 10 个(丙 · 2026-10-31；同一个 `load_pit_panel` 一次产出) ──
        {"name": "fpit_sq_np_yoy", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "单季归母净利同比 = 100×(本季归母净利/上年同季−1), 单季口径, 基数≤0 时 NaN",
         "caveat": "已 PIT; ⛔ 不要再做 YTD 差分; ⛔ Q4/年报结构性缺失(实为 Q1–Q3 因子); 北交所整列 NaN; "
                   "⚠ 本列报告期不一定等于同行 `report_date`(两条独立通路), ⛔ 别拿它当季度标签"},
        {"name": "fpit_fin_exp_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "单季财务费用率 = 100×财务费用/营业总收入, **保留符号**(负=净利息收入)",
         "caveat": "已 PIT; ⛔ 不要取绝对值; 金融业不适用; ⛔ Q4 缺失(年报季沿用 Q3); 未做行业中性化"},
        {"name": "fpit_inv_income_dep", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "投资收益依赖度 = 100×投资收益/|利润总额|, 门槛 |利润总额|>0.01×总资产",
         "caveat": "已 PIT; 缺失约 10% ⇒ NaN(⛔ 不按 0 处理); 金融业依赖度结构性偏高; ⛔ Q4 缺失"},
        {"name": "fpit_nonop_dep", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "营业外依赖度 = 100×(利润总额−营业利润)/|利润总额|, 同一分母门槛",
         "caveat": "已 PIT; 金融业该式≈0 无区分度; ⛔ Q4 缺失; 与 fpit_inv_income_dep 相关性未测"},
        {"name": "fpit_wc_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "净营运资本/总资产 = 100×(流动资产−流动负债)/总资产(点存量)",
         "caveat": "已 PIT; 银行/非银不披露该划分 ⇒ NaN(⛔ 不是 0); ⛔ Q4 缺失(年报季沿用 Q3); "
                   "⚠ 与既有 `current_ratio` 不是同一式"},
        {"name": "fpit_ap_days", "family": "基本面PIT", "dtype": "float", "unit": "天",
         "meaning": "应付账款周转天数 = 91.25×应付账款/营业成本(单季成本折 91.25 天)",
         "caveat": "已 PIT; 分母是单季 `operating_cost`(⛔ 不用 total_operating_cost); ⛔ Q4 缺失; "
                   "⚠ 方向非单调(高也可能是支付困难); 金融业 NaN"},
        {"name": "fpit_intang_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "无形资产/总资产 = 100×intangible_assets/total_assets(点存量)",
         "caveat": "已 PIT; ⚠ 中国报表的无形资产大量是土地使用权(⛔ 不是技术资产) ⇒ 必须行业内看; ⛔ Q4 缺失"},
        {"name": "fpit_icf_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "投资活动现金流/总资产 = 100×net_invest_cash_flow/total_assets(负=净流出)",
         "caveat": "已 PIT; 单季流量/点存量分母; ⛔ Q4 缺失; 单季极不平滑(并购/理财到期); 金融业不可比"},
        {"name": "fpit_ncf_ratio", "family": "基本面PIT", "dtype": "float", "unit": "%",
         "meaning": "筹资活动现金流/总资产 = 100×net_finance_cash_flow/total_assets",
         "caveat": "已 PIT; 单季流量/点存量分母; ⛔ Q4 缺失; 分红与借款混在同一净额; 缺失偏金融"},
        {"name": "fpit_sue", "family": "基本面PIT", "dtype": "float", "unit": "倍",
         "meaning": "标准化预期外盈余 = (eps_t−eps_{t−4})/std(过去 4 个同季差分, 至少 3 个), eps 为单季",
         "caveat": "已 PIT; ⚠ 实测首个非空报告期 = 2018-09-30(需 t..t−16 五点); ⛔ Q4/年报结构性缺失; σ<0.01 元 → NaN; "
                   "⚠ `indicator.eps` 实测是单季(⛔ 不是 YTD 每股收益)"},
    ]


def compute_factor(df: pd.DataFrame, name: str, params: dict | None = None) -> pd.Series:
    """按名计算因子。params 覆盖默认参数。"""
    if name not in FACTORS:
        raise KeyError(f"未知因子 '{name}', 可用: {list(FACTORS)}")
    p = dict(FACTORS[name]["params"])
    # 填默认值
    for k, spec in FACTORS[name]["params"].items():
        p[k] = spec.get("default")
    if params:
        p.update(params)
    # 校验参数类型/范围
    for k, spec in FACTORS[name]["params"].items():
        v = p[k]
        if spec["type"] == "int":
            v = int(v)
            if not (spec["min"] <= v <= spec["max"]):
                raise ValueError(f"{name}.{k}={v} 超出范围 [{spec['min']},{spec['max']}]")
            p[k] = v
    return FACTORS[name]["compute"](df, **p)


# ── 组合因子(Phase 2) ───────────────────────────────────────────────────────

def _cross_sectional_zscore(s: pd.Series, df: pd.DataFrame) -> pd.Series:
    """当日内横截面 z-score: (x - 当日均值)/当日标准差。保留 df 的 index。

    只用自己的横截面(同日), 不跨日 → 无时间泄露。
    """
    tmp = pd.DataFrame({"date": df["date"].values, "v": s.values}, index=df.index)
    g = tmp.groupby("date")["v"]
    m = g.transform("mean")
    sd = g.transform("std").replace(0, np.nan)
    return (tmp["v"] - m) / sd


def compute_composite(df: pd.DataFrame, components: list[dict], weights: list[int],
                      nan_zero: bool = False) -> pd.Series:
    """组合因子 = Σ weight * zscore(component), 权重 ∈ {-1,0,+1}。

    components: [{"factor","params"}, ...]; weights: 等长 int 列表。
    每分量先当日内横截面 z-score(消量纲), 再按权重求和。
    权重 -1 = 做多该因子低值(差分), 0 = 排除该分量。
    nan_zero=True: 缺失分量填 0(缺失=中性不 tilt), 使稠密+稀疏信号可叠加。
    默认 False: NaN 传播 → 组合覆盖坍缩到最稀疏分量(保守, 反映真实可交易子集)。
    """
    if len(components) != len(weights):
        raise ValueError(f"components({len(components)}) 与 weights({len(weights)}) 长度不一致")
    if not any(w != 0 for w in weights):
        raise ValueError("组合至少一个非零权重分量")
    parts = []
    for comp, w in zip(components, weights):
        if w == 0:
            continue
        if w not in (-1, 1):
            raise ValueError(f"权重必须 ∈ {{-1,0,1}}, 得 {w}")
        fv = compute_factor(df, comp["factor"], comp.get("params"))
        zs = _cross_sectional_zscore(fv, df)
        if nan_zero:
            zs = zs.fillna(0.0)
        parts.append(w * zs)
    return sum(parts)


def composite_available_since(components: list[dict]) -> str:
    """组合因子的数据覆盖起始日 = max(各分量 available_since)。

    避免 ret(2年) + moneyflow(6月) 组合被静默截断到 6 个月还不知情。
    """
    return max(FACTORS[c["factor"]]["available_since"] for c in components)


def compute_all_factors(df: pd.DataFrame, factors: list[str] | None = None) -> pd.DataFrame:
    """返回 DataFrame[factor_name]=因子值(默认参数), index=df.index。用于算相关矩阵。"""
    names = factors or list(FACTORS)
    out = {}
    for n in names:
        p = {k: spec.get("default") for k, spec in FACTORS[n]["params"].items()}
        out[n] = compute_factor(df, n, p)
    return pd.DataFrame(out)


def factor_corr_pairs(df: pd.DataFrame, threshold: float = 0.7) -> list[tuple[str, str, float]]:
    """高相关因子对(冗余提示), 返回 [(f1, f2, r)] 按 |r| 降序。

    相关分量 = 同一信号数两次, 组合它们无增量且虚增显著性, 喂给 LLM 引导避开。
    """
    fdf = compute_all_factors(df)
    c = fdf.corr()
    pairs = []
    cols = list(c.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            r = float(c.iloc[i, j])
            if abs(r) >= threshold:
                pairs.append((cols[i], cols[j], round(r, 2)))
    pairs.sort(key=lambda x: -abs(x[2]))
    return pairs
