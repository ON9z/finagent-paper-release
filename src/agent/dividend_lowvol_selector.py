"""红利低波个股篮子选股器 — 09-03 把四个「不输」工具串起来的那根绳。

定位: 非 alpha, 是「不输给市场」的防御底仓选股器。每月从全市场筛「高股息 + 低波动 +
过排雷护栏 + 分沪深」的个股篮子, 同时拿两样东西:
  1. 防御 β(红利低波): 跑平市场但回撤砍 1/3(见 finagent-dividend-lowvol-defensive)。
  2. 打新市值配额(个股才配售, ETF 不计入): 红利骑在市值上。

四件咬合: 现金管理(cash) → 本选股器(底仓) → 排雷护栏(过滤) → 打新提醒(骑市值)。

关键约束 / 反面(必须认清):
  - 打新只认沪深 A 股个股市值, ETF/基金/债券/可转债/北交所一律不计入 → 篮子必须个股。
  - 红利低波天然集中在银行/煤炭/电力, 而排雷护栏豁免金融业债务率 → 护栏对银行是 no-op,
    对非金融高债红利股(煤炭/电力)才有咬合力; 对银行的风险(坏账/资产质量)本数据抓不到。
  - 高股息可能是价值陷阱, 已实测三处泄漏并封死: ①一次性/特别分红(达仁堂 dv_ttm 13.29% vs
    dv_ratio 3.55% = 3.7x)→ 改用静态股息率 dv_ratio 打分 + DIV_SPIKE_RATIO 硬剔; ②崩盘式
    价值陷阱(郑煤机 6 个月 -43% 但 60 日波动已平息)→ VOL_WINDOW 250 日 + MAX_VOL 25% 抓长周期下跌;
    ③周期股红利陷阱(中远海控 5 年零分红后暴涨 / 冀中能源象征分红 0.1→1.0 元)→ _div_persistence
    分红持续性(近 6 年弱分红年≤1 且 DPS 爬坡≤3x, 反推每股分红=股息率×现价)。

用法:
  python -m src.agent.dividend_lowvol_selector          # 出当前月份沪 5 + 深 3 篮子
  python -m src.agent.dividend_lowvol_selector --date 2026-08-31
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import date, datetime

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.logging_config import get_logger

logger = get_logger(__name__)
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 默认参数(诚实标注: 都是防御取向, 非 alpha 调优)
MIN_DV_RATIO = 2.0      # 静态股息率下限(%, 用 dv_ratio 不用 dv_ttm: 静态=上一年度每股分红, 免疫一次性分红)
MIN_TOTAL_MV = 1e6      # 总市值下限(100 亿 = 1e6 万元; daily_basic total_mv 单位是万元!)
N_SH = 5                # 沪市篮子只数(沪防御股 72 只, 多放)
N_SZ = 3                # 深市篮子只数(深防御股仅 17 只, 少放; 深市值18.75万够打大部分深市新股)
GLOBAL_MAX_PER_INDUSTRY = 3  # 全局行业上限(任何行业最多 3 只; 银行硬顶也用它)
BANK_TARGET = 2         # 银行目标配额(深1+沪1): 银行从「每行业1只」互斥里拿出来单独配额, 吃确定性分红 beta
MIN_INDUSTRIES = 5      # 主动分散目标: 覆盖 ≥5 个 SW 一级行业(主要由非银行两阶段分散实现)
VOL_WINDOW = 250        # 已实现波动窗口(交易日, 约1年; 60日会漏掉 6 个月前的崩盘式价值陷阱)
MAX_VOL = 0.25          # 年化波动硬上限(25%)——「低波」没有天花板就是句空话, 32% 波动不算低波
DIV_SPIKE_RATIO = 1.5   # dv_ttm > 1.5×dv_ratio = 一次性/特别分红嫌疑(排除, 防御底仓只信可持续分红)
# 分红持续性(周期股红利陷阱过滤, 用 daily_basic_monthly 反推每股分红=股息率×现价, 价格消掉)
N_LOOKBACK = 6          # 看最近几年
MIN_YIELD_PERSIST = 2.0 # 弱分红年门槛(股息率 %)
MAX_WEAK_YEARS = 1      # 最多容忍几个弱分红年(周期股有多年零分红)
MAX_DPS_SPIKE = 3.0     # 每股分红爬坡上限(排「象征性分红→周期顶暴涨」, 如冀中能源 0.1→1.0)
MIN_HISTORY = 3         # 至少几年分红历史才可判(短历史无法证伪周期)
# 深市非银行「质量线」: 深市非银行要进防御底仓得证明自己不输银行——够高息+够低波。
# 银行天然 5-7% 股息 + 14-16% 波动; 非银行低于这条线(如中广核 2.2%/张裕 2.5%/中铁特货 2.3%)作为
# 「高息防御股」名不副实, 不如放银行或让沪市多担一只。宽松门槛(MIN_DV_RATIO=2%/MAX_VOL=25%)只进 universe,
# 质量线才是深市非银行的准入门槛(两级)。低于质量线的深市非银行一律不放 → 触发降级沪 6+深 2。
QUAL_DV = 3.0           # 深市非银行最低静态股息率(%)
QUAL_VOL = 0.20         # 深市非银行最高年化波动(20%)
# 权重方案
WEIGHTING_EQUAL = "equal"       # 等权: 每只 1/N。回测一致, 且沪市打新期望(8.5%)>深市(4.8%) → 等权已重沪踩中高期望
WEIGHTING_BALANCED = "balanced" # 沪深各半(各 50%)。⚠ 实测无打新增益(沪市打新期望反高于深市), 不建议用
# 换股纪律(季度主调仓 + 月度硬触发)
SWAP_GAP = 0.05          # 分差阈值(z-score 单位): 新入选者比被挤出的旧持仓好不到 0.05σ → 免 churn 保留旧股(篮子恒 8)
PROTECT_MONTHS = 2       # 保护期(月): 近期换入的股不参与下季度排名淘汰(免双重换手), 硬触发除外
BASKET_STATE = r"<EXCLUDED_DATA_ROOT>\dividend_basket.json"  # 篮子快照(下月换股对比)


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def market_of(code: str) -> str:
    if code.startswith(("60", "688")):
        return "沪"
    if code.startswith(("00", "30")):
        return "深"
    return "其他"  # 8/4/92 北交所 等


def _is_st_name(name) -> bool:
    """ST 判定用名字前缀(权威), 不用 stocks.is_st 列(从不填充)。

    is_st 列 880 行 NULL + 6764 行 0、从无 1(见 finagent-st-gate-dead), 用它过滤=死闸门。
    名字前缀 "ST"/"*ST" 是唯一可靠时点判定(退市风险警示 vs 其他风险警示, 二者都是防御底仓要排除的)。
    """
    if not isinstance(name, str):
        return False  # None / NaN(name 来自 left merge 可能缺) → 不当 ST
    return name.startswith("ST") or name.startswith("*ST") or name.startswith("SST")


def latest_month() -> str | None:
    c = _conn()
    r = c.execute("SELECT MAX(trade_date) FROM daily_basic_monthly").fetchone()[0]
    c.close()
    return r


def load_universe(asof: str) -> pd.DataFrame:
    """给定月末日期, 出全市场 universe: code/名称/行业/股息/波动/市值/换手/ST/退市。"""
    c = _conn()
    dv = pd.read_sql_query(
        "SELECT ts_code, dv_ttm, dv_ratio, total_mv, turnover_rate, pb, pe_ttm, close "
        "FROM daily_basic_monthly WHERE trade_date=?", c, params=(asof,))
    stk = pd.read_sql_query(
        "SELECT code, name, industry_sw_l1, is_st, delist_date FROM stocks", c)
    c.close()
    dv["code"] = dv["ts_code"].str.split(".").str[0]
    df = dv.merge(stk, on="code", how="left")

    # 250 日已实现波动(从 qfq 日线算, 取最新窗口)
    vol = _realized_vol(asof)
    df = df.merge(vol, on="code", how="left")

    # 分红持续性(周期股红利陷阱过滤)
    pers = _div_persistence(asof)
    df = df.merge(pers, on="code", how="left")
    return df


def _realized_vol(asof: str, window: int = VOL_WINDOW) -> pd.DataFrame:
    """每只股截至 asof 的近 window 日年化已实现波动。

    向量化: 只取每只股末尾 window+1 个 close(→ window 个日收益) 算 std, 免逐组 rolling(O(n×window)→O(n))。
    原版 `lambda s: s.rolling(window).std().iloc[-1]` 对 6000 只股逐组跑完整滚动, 单次 85s; 尾窗法 ~10s。
    """
    c = _conn()
    px = pd.read_sql_query(
        "SELECT code, date, close FROM stock_daily_qfq "
        "WHERE close>0 AND date<=? ORDER BY code,date", c, params=(asof,))
    c.close()
    px = px[~px["code"].str.startswith(("5", "1"))]
    tail = px.groupby("code").tail(window + 1)  # window+1 个 close → window 个日收益
    tail["ret"] = tail.groupby("code")["close"].pct_change()
    vol = tail.dropna(subset=["ret"]).groupby("code")["ret"].std() * np.sqrt(252)
    return vol.rename("vol").reset_index()  # 年化波动(日 std × √252)


def _div_persistence(asof: str) -> pd.DataFrame:
    """全宇宙「分红持续性」判定, 返回 code -> (persistent, n_weak, spike)。

    反推每股分红 = 股息率×现价(价格消掉, 与涨跌无关); 股息率取 max(dv_ratio, dv_ttm)
    (dv_ratio 的 0.0 有假零, dv_ttm 滚动口径能救)。持久 = 历史≥MIN_HISTORY 年
    且最近 N_LOOKBACK 年弱分红年≤MAX_WEAK_YEARS 且 DPS 爬坡≤MAX_DPS_SPIKE。
    只取 asof 之前的年末快照(免 look-ahead)。
    """
    c = _conn()
    ye = pd.read_sql_query(
        "SELECT ts_code, trade_date, dv_ratio, dv_ttm, close "
        "FROM daily_basic_monthly WHERE substr(trade_date,6,2)='12' AND trade_date<=?",
        c, params=(asof,))
    c.close()
    ye["code"] = ye["ts_code"].str.split(".").str[0]
    ye["year"] = ye["trade_date"].str[:4].astype(int)
    ye["yield_est"] = np.maximum(ye["dv_ratio"].fillna(0.0), ye["dv_ttm"].fillna(0.0))
    ye["dps"] = ye["yield_est"] / 100 * ye["close"]
    rows = []
    for code, g in ye.groupby("code"):
        g = g.sort_values("year")
        n_weak = int((g.tail(N_LOOKBACK)["yield_est"] < MIN_YIELD_PERSIST).sum())
        strong = g[g["yield_est"] >= MIN_YIELD_PERSIST].sort_values("year")
        spike = np.nan
        if len(strong) >= 4:
            early = strong["dps"].head(2).mean()
            recent = strong["dps"].tail(2).mean()
            spike = recent / early if early > 0 else np.inf
        persistent = (len(g) >= MIN_HISTORY and n_weak <= MAX_WEAK_YEARS
                      and (np.isnan(spike) or spike <= MAX_DPS_SPIKE))
        rows.append({"code": code, "persistent": persistent,
                     "n_weak": n_weak, "spike": spike})
    # 显式列名: rows 为空(如 asof 早于首个年末快照)时 pd.DataFrame([]) 是零列表,
    # load_universe 里 df.merge(pers, on="code") 会 KeyError 'code'。带列名的空表则安全 merge。
    return pd.DataFrame(rows, columns=["code", "persistent", "n_weak", "spike"])


def combo_score(df: pd.DataFrame) -> pd.DataFrame:
    """combo = z(静态股息率) - z(波动)。横截面 zscore, 高可持续股息+低波 = 高分。"""
    df = df.dropna(subset=["dv_ratio", "vol"]).copy()
    df["dv_z"] = (df["dv_ratio"] - df["dv_ratio"].mean()) / df["dv_ratio"].std()
    df["vol_z"] = (df["vol"] - df["vol"].mean()) / df["vol"].std()
    df["score"] = df["dv_z"] - df["vol_z"]
    return df


def _red_level(code: str, asof: str | None = None) -> str:
    try:
        from src.agent.red_flag_guard import red_flags
        return red_flags(code, asof=asof).get("level", "无数据")
    except Exception:
        # fail-safe 非 fail-silent(round-15 item 9): 排雷护栏本身抛异常(DB锁/字段缺失)时,
        # 不能静默当「无数据」放行 —— 下游 `!= "高危"` 会把「排雷失败」误当「安全」选入红利底仓。
        # 返回「高危」= 按最坏排除(宁可少选, 不放行排雷失败的股票)。
        return "高危"


def _pick(pool: pd.DataFrame, k: int, ind_cap: int, bank_cap: int,
          used: dict, qual: bool) -> tuple[list, dict]:
    """贪心取 k 只: 按 score 降序; 每行业≤ind_cap(银行单列≤bank_cap); used=跨市场已用行业计数;
    qual=True 时非银行须过质量线(dv_ratio≥QUAL_DV 且 vol≤QUAL_VOL), 银行天然合格不卡。
    返回 (picked list[Series], 更新后的 used)。"""
    picked = []
    for _, r in pool.iterrows():
        if len(picked) >= k:
            break
        ind = r["industry_sw_l1"] or "未知"
        is_bank = ind == "银行"
        cap = bank_cap if is_bank else ind_cap
        if used.get(ind, 0) >= cap:
            continue
        if not is_bank and qual and not (r["dv_ratio"] >= QUAL_DV and r["vol"] <= QUAL_VOL):
            continue  # 深市非银行须过质量线
        picked.append(r)
        used[ind] = used.get(ind, 0) + 1
    return picked, used


def _pick_sh_diverse(pool: pd.DataFrame, k: int, bank_quota: int,
                     used: dict) -> tuple[list, dict]:
    """沪市: 银行单独补到 bank_quota 只(按 score), 非银行两阶段分散(阶段1每行业1只主动分散
    + 阶段2按 score 填满到行业≤GLOBAL_MAX_PER_INDUSTRY)。
    used=跨市场已用行业计数(深市先选, 沪市补分散)。"""
    picked = []
    seen = set()  # 已选 code(三趟共用, 防重复选同一只)
    # 1) 银行: 补 bank_quota 只最高分(受全局银行硬顶 GLOBAL_MAX_PER_INDUSTRY)
    bank_picked = 0
    for _, r in pool.iterrows():
        if (r["industry_sw_l1"] or "未知") != "银行":
            continue
        if bank_picked >= bank_quota or used.get("银行", 0) >= GLOBAL_MAX_PER_INDUSTRY:
            break
        picked.append(r)
        seen.add(r["code"])
        bank_picked += 1
        used["银行"] = used.get("银行", 0) + 1
    # 2) 非银行阶段1: 主动分散——每行业取 1 只最高分, 覆盖低相关行业(电力/高速/水务/传媒/电信等)
    for _, r in pool.iterrows():
        if len(picked) >= k:
            break
        ind = r["industry_sw_l1"] or "未知"
        if ind == "银行":
            continue
        if used.get(ind, 0) >= 1:
            continue
        picked.append(r)
        seen.add(r["code"])
        used[ind] = used.get(ind, 0) + 1
    # 3) 非银行阶段2: 填满——按 score, 行业≤GLOBAL_MAX_PER_INDUSTRY
    for _, r in pool.iterrows():
        if len(picked) >= k:
            break
        if r["code"] in seen:
            continue
        ind = r["industry_sw_l1"] or "未知"
        if ind == "银行":
            continue
        if used.get(ind, 0) >= GLOBAL_MAX_PER_INDUSTRY:
            continue
        picked.append(r)
        seen.add(r["code"])
        used[ind] = used.get(ind, 0) + 1
    return picked, used


def _weight(mkt: str, n_sh: int, n_sz: int, weighting: str) -> float:
    """单只权重。equal=1/(沪+深); balanced=沪深各半(各 50%, 市场内均分)。"""
    if weighting == WEIGHTING_BALANCED:
        return (0.5 / n_sh if mkt == "沪" and n_sh else (0.5 / n_sz if n_sz else 0.0))
    n = n_sh + n_sz
    return 1.0 / n if n else 0.0


def select(asof: str | None = None, min_dv: float = MIN_DV_RATIO,
           min_mv: float = MIN_TOTAL_MV, weighting: str = WEIGHTING_EQUAL) -> dict:
    """出当前篮子: 沪 N_SH + 深 N_SZ。深市非银行若全低于质量线 → 降级为沪 N_SH+1 + 深 N_SZ-1。
    返回 {asof, 沪:[...], 深:[...], 结构, 行业覆盖, universe}。"""
    asof = asof or latest_month()
    df = load_universe(asof)
    if df.empty:
        return {"asof": asof, "error": "daily_basic_monthly 无数据, 先跑 backfill_daily_basic_dv.py"}

    # universe 过滤: 非 ST、未退市、可持续红利(静态)、够大、有波动、非北交所、剔一次性分红
    df["market"] = df["code"].map(market_of)
    df["delist"] = df["delist_date"].fillna("9999-12-31")
    u = df[
        (df["market"].isin(["沪", "深"]))
        & (~df["name"].map(_is_st_name))       # ST 用名字前缀判定(is_st 列从不填充)
        & (df["delist"] > asof)
        & (df["dv_ratio"] >= min_dv)                              # 可持续红利(静态股息率)
        & (df["dv_ttm"] <= df["dv_ratio"] * DIV_SPIKE_RATIO)      # 剔一次性/特别分红嫌疑
        & (df["total_mv"] >= min_mv)
        & (df["vol"] <= MAX_VOL)                                  # 低波硬上限(年化 25%)
        & (df["persistent"].fillna(False))                        # 分红持续性(排周期股红利陷阱)
    ].copy()
    u = combo_score(u)

    # 排雷护栏(全 universe, 跨市场约束需要全貌)
    u["red"] = u["code"].map(lambda c: _red_level(c, asof))
    u = u[u["red"] != "高危"]

    # 深市先选(约束紧): 互斥(行业≤1) + 银行≤1 + 非银行过质量线
    sz_pool = u[u["market"] == "深"].sort_values("score", ascending=False)
    used: dict = {}
    sz, used = _pick(sz_pool, N_SZ, ind_cap=1, bank_cap=1, used=used, qual=True)
    n_sz = len(sz)
    if n_sz < N_SZ:
        # 降级: 深市非银行全低于质量线 → 深市缩到 N_SZ-1 只(1银行 + 1相对最好的非银行, 不卡质量线,
        # 仍保「至少1非银行」打破全银行), 省下的仓位由沪市补足(沪 N_SH+1 + 深 N_SZ-1)。
        used = {}
        sz, used = _pick(sz_pool, N_SZ - 1, ind_cap=1, bank_cap=1, used=used, qual=False)
        n_sz = len(sz)
    n_sh = N_SH + (N_SZ - n_sz)

    # 沪市后选(约束松): 银行配额补足到 BANK_TARGET + 非银行两阶段主动分散
    bank_used = used.get("银行", 0)
    bank_quota = max(0, BANK_TARGET - bank_used)  # 沪市要补的银行数(深市互斥已选 0-1 只)
    sh_pool = u[u["market"] == "沪"].sort_values("score", ascending=False)
    sh, used = _pick_sh_diverse(sh_pool, n_sh, bank_quota=bank_quota, used=used)

    # 换股缓冲排名: 全 universe 按市场内 score 排名(1=最优), 供 rebalance_advice 判断旧持仓是否掉队
    u["rank"] = u.groupby("market")["score"].rank(ascending=False, method="first").astype(int)
    ranks = dict(zip(u["code"], u["rank"]))
    n_sh, n_sz = len(sh), len(sz)

    def _row(r, mkt):
        c = r["close"]
        close = round(float(c), 2) if c == c else None  # NaN → None(执行轨据此算股数)
        return {"code": r["code"], "name": r["name"], "industry": r["industry_sw_l1"],
                "dv_ratio": round(r["dv_ratio"], 2), "dv_ttm": round(r["dv_ttm"], 2),
                "vol": round(r["vol"] * 100, 1),  # 年化波动 %
                "total_mv": round(r["total_mv"] / 1e4, 0),  # 万元 → 亿
                "red": r["red"], "score": round(r["score"], 2),
                "close": close,
                "weight": round(_weight(mkt, n_sh, n_sz, weighting) * 100, 1)}  # 权重 %

    return {"asof": asof, "universe": len(u), "weighting": weighting,
            "沪": [_row(r, "沪") for r in sh], "深": [_row(r, "深") for r in sz],
            "结构": f"沪{n_sh} + 深{n_sz}"
                    + ("(降级: 深市非银行低于质量线)" if n_sz < N_SZ else ""),
            "行业覆盖": len(used), "ranks": ranks}


# ============ 换股纪律: 季度主调仓 + 月度硬触发 ============

def _load_state(path: str = BASKET_STATE) -> dict | None:
    """读上次篮子快照(换股对比用)。不存在/损坏 → None。"""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_state(res: dict, path: str = BASKET_STATE) -> None:
    """存本期篮子快照(只存展示需要的键, ranks 是中间量不落盘)。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    keep = {k: res[k] for k in ("asof", "weighting", "沪", "深", "结构") if k in res}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False, indent=2)


def hard_trigger_scan(holdings: list, asof: str) -> list:
    """月度硬触发扫描: 持仓逐只查 排雷高危/ST/退市/股息<2%/波动>25%。任一触发 → 建议换(不等人季度)。
    返回 [{code, name, triggers:[...]}]。"""
    df = load_universe(asof)
    if df.empty:
        return []
    codes = {h["code"] for h in holdings}
    cur = df[df["code"].isin(codes)].copy()
    if cur.empty:
        return [{"code": h["code"], "name": h.get("name", ""), "triggers": ["无数据(可能退市/停牌)"]}
                for h in holdings]
    cur["red"] = cur["code"].map(lambda c: _red_level(c, asof))
    out = []
    for h in holdings:
        r = cur[cur["code"] == h["code"]]
        if r.empty:
            out.append({"code": h["code"], "name": h.get("name", ""), "triggers": ["无数据(可能退市/停牌)"]})
            continue
        r = r.iloc[0]
        tr = []
        if r["red"] == "高危":
            tr.append("排雷高危")
        if _is_st_name(r["name"]) or (r["is_st"] or 0) == 1:
            tr.append("ST")
        # ⚠ NaN 在 Python 里是【真值】⇒ `or` 兜不住（账本 P2根因）2026-11-05
        _dd = r["delist_date"]
        if (str(_dd) if pd.notna(_dd) else "9999-12-31") <= asof:
            tr.append("退市")
        if pd.notna(r["dv_ratio"]) and r["dv_ratio"] < MIN_DV_RATIO:
            tr.append(f"股息率{r['dv_ratio']:.2f}%<{MIN_DV_RATIO}%")
        if pd.notna(r["vol"]) and r["vol"] > MAX_VOL:
            tr.append(f"波动{r['vol']*100:.0f}%>{MAX_VOL*100:.0f}%")
        if tr:
            out.append({"code": h["code"], "name": h.get("name", ""), "triggers": tr})
    return out


def _protected(h: dict, asof: str) -> bool:
    """保护期: 近期换入的股(距 asof ≤PROTECT_MONTHS 月)不参与排名淘汰(免双重换手)。"""
    added = h.get("added")
    if not added:
        return False
    try:
        age = (datetime.strptime(asof, "%Y-%m-%d") - datetime.strptime(added, "%Y-%m-%d")).days
        return age <= PROTECT_MONTHS * 30
    except Exception:
        return False


def _merge_added(old: dict, res: dict) -> None:
    """把旧快照的 added 日期继承到新篮子的保留股; 新股 added=本期 asof(供保护期判断)。"""
    for mkt in ("沪", "深"):
        old_added = {h["code"]: h.get("added") for h in old.get(mkt, [])}
        for h in res.get(mkt, []):
            h["added"] = old_added.get(h["code"]) or res["asof"]


def rebalance_advice(old: dict, new: dict, hard_codes: set, asof: str) -> dict:
    """对比旧持仓 vs 新篮子(季度主调仓)。分市场「配对」比较被挤出的旧股 ↔ 挤进来的新股, 按决策优先级:
      - 硬触发(排雷高危/ST/退市等) → 强制换(安全优先);
      - 保护期内(近期换入, 距 asof ≤PROTECT_MONTHS) → 不换(免双重换手);
      - 分差 < SWAP_GAP → 不换(免 churn, 旧股留、新股弃);
      - 分差 ≥ SWAP_GAP → 换(有实质改善)。
    篮子恒 8, 权重不变; 只给建议, 人工确认后执行。"""
    out = {"保留": [], "换股对": []}
    for mkt in ("沪", "深"):
        old_map = {h["code"]: h for h in old.get(mkt, [])}
        new_map = {h["code"]: h for h in new.get(mkt, [])}
        for c, h in new_map.items():
            if c in old_map:
                out["保留"].append({**h, "市场": mkt})
        dropped = sorted([old_map[c] for c in old_map if c not in new_map], key=lambda x: -x.get("score", 0))
        entered = sorted([new_map[c] for c in new_map if c not in old_map], key=lambda x: -x.get("score", 0))
        for d, e in zip(dropped, entered):
            gap = e["score"] - d["score"]
            if d["code"] in hard_codes:
                decision = "换(硬触发)"
            elif _protected(d, asof):
                decision = "不换(保护期)"
            elif gap < SWAP_GAP:
                decision = f"不换(免churn, 差{gap:+.3f}σ)"
            else:
                decision = f"换(差{gap:+.3f}σ)"
            out["换股对"].append({"市场": mkt, "出": f"{d['code']}{d['name']}",
                                  "入": f"{e['code']}{e['name']}", "决定": decision})
        for d in dropped[len(entered):]:
            out["换股对"].append({"市场": mkt, "出": f"{d['code']}{d['name']}", "入": "—", "决定": "篮子缩水"})
        for e in entered[len(dropped):]:
            out["换股对"].append({"市场": mkt, "出": "—", "入": f"{e['code']}{e['name']}", "决定": "篮子扩容"})
    return out


def final_target(old: dict, new: dict, hard_codes: set, asof: str) -> dict:
    """季度主调仓后的最终目标篮子(应用换股纪律), 与 rebalance_advice 同决策但直接输出 code。

    返回 {沪:[{code,name,industry,close}], 深:[...]} —— 执行轨据此生成 BUY/SELL。
    「保留」= 旧新交集; 换股对按 dropped/entered(score 降序) 配对, 决策规则与 rebalance_advice 一致:
    硬触发→换, 保护期/免churn→留旧, 否则换新。"""
    target = {"沪": [], "深": []}
    for mkt in ("沪", "深"):
        old_map = {h["code"]: h for h in old.get(mkt, [])}
        new_map = {h["code"]: h for h in new.get(mkt, [])}
        kept = set(old_map) & set(new_map)
        dropped = sorted([old_map[c] for c in old_map if c not in new_map],
                         key=lambda x: -x.get("score", 0))
        entered = sorted([new_map[c] for c in new_map if c not in old_map],
                         key=lambda x: -x.get("score", 0))
        final = [new_map.get(c) or old_map[c] for c in kept]
        for d, e in zip(dropped, entered):
            if d["code"] in hard_codes:
                final.append(e)                        # 换(硬触发)
            elif _protected(d, asof):
                final.append(d)                        # 不换(保护期)
            elif e["score"] - d["score"] < SWAP_GAP:
                final.append(d)                        # 不换(免churn)
            else:
                final.append(e)                        # 换
        for d in dropped[len(entered):]:
            pass                                        # 篮子缩水: 出局, 不加入
        for e in entered[len(dropped):]:
            final.append(e)                             # 篮子扩容: 加入
        seen, rows = set(), []
        for h in final:
            if h["code"] in seen:
                continue
            seen.add(h["code"])
            rows.append({"code": h["code"], "name": h.get("name", ""),
                         "industry": h.get("industry", ""), "close": h.get("close")})
        target[mkt] = rows
    return target


def rebalance_plan(asof: str, held: list[str]) -> dict:
    """月末调仓计划(研究轨输出, 执行轨据此下单)。

    - 季度(3/6/9/12)或首次(空账本): 全量重选 + 换股纪律 → 目标篮子 target + 硬触发 hard。
    - 非季度: 只扫硬触发 hard(持仓漂移出质量线/排雷/ST/退市)。
    返回 {ok, asof, quarter, hard:[{code,name,triggers}],
          target:{沪:[{code,name,industry,close}],深:[...]}|None, 结构}。
    target=None 表示非季度不重选, 执行轨只卖 hard。
    注: `or not held` 是首次建仓时序修复(09-06)——空账本在非季度月末也要当季度处理,
    否则首个非季度月末只建国债、权益要干等到下个季度月末才建仓。"""
    old = _load_state(BASKET_STATE)
    quarter = asof[5:7] in ("03", "06", "09", "12") or old is None or not held

    if quarter:
        new = select(asof=asof)
        if new.get("error"):
            return {"ok": False, "asof": asof, "quarter": True, "reason": new["error"]}
        # 硬触发扫「实际持仓」(ledger held), 非 BASKET_STATE 旧快照
        hard = hard_trigger_scan([{"code": c, "name": ""} for c in held], asof) if held else []
        hard_codes = {t["code"] for t in hard}
        if old and held:
            # 有上期篮子 AND 有实际持仓 → 套换股纪律(保护期/免churn 才有意义)
            _merge_added(old, new)
            target = final_target(old, new, hard_codes, asof)
        else:
            # 首次建仓(空账本)或首次运行 → 当期纯篮子, 不套换股纪律
            target = {"沪": new["沪"], "深": new["深"]}
        _save_state(new, BASKET_STATE)
        return {"ok": True, "asof": asof, "quarter": True, "hard": hard,
                "target": target, "结构": new.get("结构", "")}

    hard = hard_trigger_scan([{"code": c, "name": ""} for c in held], asof) if held else []
    return {"ok": True, "asof": asof, "quarter": False, "hard": hard, "target": None}


def _render_checklist(triggers: list) -> str:
    if not triggers:
        return "  [月度硬触发] 无持仓触发硬条件(排雷高危/ST/退市/股息<2%/波动>25%)。"
    lines = ["  [月度硬触发] 以下持仓触发硬条件, 建议换股(人工确认):"]
    for t in triggers:
        lines.append(f"    ⚠ {t['code']} {t['name']}: " + "; ".join(t["triggers"]))
    return "\n".join(lines)


def _render_advice(adv: dict) -> str:
    lines = ["  [季度换股建议(人工确认, 不自动执行)]"]
    kept = adv.get("保留", [])
    pairs = adv.get("换股对", [])
    for mkt in ("沪", "深"):
        k = [h for h in kept if h["市场"] == mkt]
        if k:
            lines.append(f"    保留{len(k)}只: " + ", ".join(f"{h['code']}{h['name']}" for h in k))
    for p in pairs:
        lines.append(f"    [{p['市场']}] 出 {p['出']} → 入 {p['入']}: {p['决定']}")
    n_swap = sum(1 for p in pairs if p["决定"].startswith("换"))
    lines.append(f"    (合计 {len(pairs)} 个配对, 建议换 {n_swap} 个, 免churn {len(pairs)-n_swap} 个)")
    return "\n".join(lines)


def render(res: dict) -> str:
    if res.get("error"):
        return f"[红利低波篮子] {res['error']}"
    wlabel = "等权" if res.get("weighting") != WEIGHTING_BALANCED else "沪深各半"
    lines = [f"== 红利低波防御底仓篮子 (月末 {res['asof']}, {res['结构']}, {wlabel}, "
             f"universe {res['universe']} 只, 覆盖 {res['行业覆盖']} 行业) =="]
    for mkt, label in (("沪", "沪市"), ("深", "深市")):
        lines.append(f"  [{label}] (打新市值配售: {label}额度)")
        for s in res[mkt]:
            tag = {"高危": "🔴", "关注": "🟡", "正常": "🟢", "无数据": "⚪"}.get(s["red"], "?")
            lines.append(f"    {tag} {s['code']} {s['name']} ({s['industry']}) "
                         f"静态股息{s['dv_ratio']}% 波动{s['vol']}% 市值{s['total_mv']}亿 权重{s['weight']}%")
        if not res[mkt]:
            lines.append("    (无候选: 收紧条件或跑 backfill_daily_basic_dv.py 刷新)")
    lines.append("  注: 个股才计入打新市值(ETF 不计入); 科创板 688 需 50 万/创业板 30 需 10 万权限; "
                 "已过四道价值陷阱过滤(静态股息率/一次性分红剔除/250日低波/分红持续性) + 排雷护栏; "
                 "约束: 全局行业≤3 + 银行配额2(深1+沪1) + 深市互斥(行业不重) + 深市非银行过质量线(股息≥3%且波动≤20%); "
                 "换股纪律: 季度主调仓 + 月度硬触发(高危/ST/退市/股息<2%/波动>25%), 换股建议人工确认, 等额替换保持沪深结构。")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD 月末, 默认最新")
    ap.add_argument("--weighting", default=WEIGHTING_EQUAL,
                    choices=[WEIGHTING_EQUAL, WEIGHTING_BALANCED],
                    help="权重方案: equal 等权(推荐) / balanced 沪深各半(实测无打新增益)")
    ap.add_argument("--save", action="store_true", help="把本期篮子存入快照, 供下月换股对比")
    ap.add_argument("--state", default=BASKET_STATE, help="篮子快照 JSON 路径")
    args = ap.parse_args()
    res = select(asof=args.date or None, weighting=args.weighting)
    print(render(res))

    old = _load_state(args.state)
    if old:
        _merge_added(old, res)
        # 月度硬触发扫「旧持仓」(持有期间可能漂移出质量线/排雷/ST/退市), 非新篮子(新篮子已过滤干净不会触发)
        old_holdings = [h for mkt in ("沪", "深") for h in old.get(mkt, [])]
        hard = hard_trigger_scan(old_holdings, res["asof"])
        print(_render_checklist(hard))
        hard_codes = {t["code"] for t in hard}
        print(_render_advice(rebalance_advice(old, res, hard_codes, res["asof"])))
    else:
        print("  [换股对比] 首次运行无快照: 用 --save 存本期篮子, 下月起可对比换股/扫描硬触发。")

    if args.save:
        _save_state(res, args.state)
        print(f"  [已存快照] {args.state}")


if __name__ == "__main__":
    main()
