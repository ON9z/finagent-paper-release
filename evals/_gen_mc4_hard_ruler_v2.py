# -*- coding: utf-8 -*-
"""MC-4 · **高余量硬尺 v2**（契约口径事前主判 · 新留出名）生成器（CPU · 确定性 · 新目录）。

═══ 与 v1 的差异（⛔ 只差这三处，其余逐字沿用 v1 的干净控制块）═══
1. ⭐ **主判轴的名字与口径都换了**：v1 的 `magnet_collq` 判据是
   `args_any=[{industry:<口语名>}, {industry:<申万一级名>}]`（**接受回显**）；
   v2 拆成**两条同输入、异判据**的轴：
     · `contract_collq`（**主判**）`args_any=[{industry:<申万一级名>}]` —— 回显口语名 ⇒ **不得分**
     · `lenient_collq` （次判）`args_any=[{口语名},{申万一级名}]` —— = v1 原口径
   ⇒ ⭐ **两个口径都由【冻结引擎自己】产出**（⛔ 无事后评分脚本 ⇒ ⛔ 无挑口径空间）。
2. 口语名从 12 → **18**（新增 面板/保险/中药/电池/电商/信创），全部 held out 于 v1+v2 两份语料。
3. `formal_twin` 的 8 个正式名不变（单项自变量对照）。

═══ 为什么主判是契约口径（**动手前**已量的两条证据 · 准则 19）═══
(a) **工具自己声明的契约**：`evals/run.py::tools_hint()` 逐字
      `- get_industry_stocks(industry*, limit)   # 查询某【申万一级行业】的所有股票。`
(b) **后端行为**：`src/agent/knowledge_graph.py::get_stocks_by_industry` 是
      `WHERE industry_sw_l1=?`（**精确匹配**）⇒ 传「白酒」返回 **0 行**。
      2026-10-16 只读实测（`<EXCLUDED_DATA_ROOT>/database/market_data.db`）：
        白酒/酒类/半导体/芯片/新能源/光伏/锂电/军工/券商/地产/医药/家电 → **全部 0 行**；
        食品饮料 122 · 电子 491 · 电力设备 377 · 国防军工 137 · 非银金融 79 ·
        房地产 95 · 医药生物 478 · 家用电器 93。
   ⇒ 回显口语名 = 一次**返回 0 行的功能坏调用**；把它判成「对」的 lenient 口径与本轴目的不符。

⛔ 不改冻结件（`hard_ruler_v1` / `magnet_corpus_v1` / 冻结预注册）· ⛔ 不联网 · ⛔ 不写生产库
⛔ 生成物【不落在它自己扫描的命名空间里】：本脚本只【写】OUT_DIR，从不 glob 它。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from run import SCORERS  # noqa: E402

SEED = 20261016
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v2"

PREFIX = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
          "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就省略。\n\n")
ENUM = ("\n[契约补充] 参数 channel 的取值必须是下列**英文枚举**之一（⛔ 不写中文）："
        "report（研报）/ news（新闻）/ ir（投资者关系）/ announcement（公告）。")
CAT_ENUM = ("\n[契约补充] 参数 category 只能取：market（大盘）/ policy（政策）/ "
            "company（公司）/ industry（行业）/ macro（宏观）。")
FACTOR_DEF = ("\n[契约补充] 四类定义：价量=价格/成交量/技术指标；基本面=财报与估值口径；"
              "资金面=资金流向/两融/北向/龙虎榜；事件面=公告/新闻/分红/增减持等事件。")
EV_ENUM = ("\n[契约补充] event_type 的取值范围（逐字使用）：回购 / 回购注销 / 分红 / 股权激励 / "
           "解禁 / 定增 / 问询 / 财报。")

RNG = random.Random(SEED)
_CTR: dict[str, int] = {}


def _nid(pref: str) -> str:
    _CTR[pref] = _CTR.get(pref, 0) + 1
    return f"{pref}{_CTR[pref]:04d}"


def _tc(inp: str, tool: str, args: dict | None, extra: str = "", *,
        pair: str = "", gold: str = "", distractor: str = "",
        excl: str = "", sub_axis: str = "clean", template_id: str = "",
        slots: dict | None = None, args_any: list | None = None) -> dict:
    crit: dict = {"tool": tool}
    if args_any is not None:
        crit["args_any"] = args_any
    elif args is not None:
        crit["args"] = args
    return {
        "id": _nid("hv2_tc_"), "type": "tool_call",
        "input": inp + extra, "criteria": crit,
        "skeleton_id": template_id or pair, "slots": slots or {},
        "pair": pair, "gold_tool": gold or tool, "distractor_tool": distractor,
        "exclusion_rule": excl, "sub_axis": sub_axis,
    }


def _cl(inp: str, labels: list, expect: str, extra: str = "", *,
        sub_axis: str = "control", template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hv2_cl_"), "type": "classify", "input": inp + extra,
            "criteria": {"labels": labels, "expect": expect},
            "skeleton_id": template_id or "hv2_cl", "slots": slots or {},
            "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


def _ex(inp: str, fields: dict, extra: str = "", *, sub_axis: str = "control",
        template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hv2_ex_"), "type": "extract", "input": inp + extra,
            "criteria": {"fields": fields}, "skeleton_id": template_id or "hv2_ex",
            "slots": slots or {}, "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


def _fm(inp: str, gold: dict, schema: dict, extra: str = "", *, sub_axis: str = "control",
        template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hv2_fm_"), "type": "format", "input": inp + extra,
            "criteria": {"schema": schema}, "gold_obj": gold,
            "skeleton_id": template_id or "hv2_fm", "slots": slots or {},
            "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


STOCKS = ["600030", "000858", "300750", "601398", "002415", "600887", "002594", "601988",
          "000651", "601012", "002714", "600276", "600519", "000001", "601318"]
IDX = [("沪深300", "000300"), ("上证指数", "000001"), ("创业板指", "399006"),
       ("中证500", "000905"), ("科创50", "000688")]
KWS = ["固态电池 量产", "人形机器人 量产", "稀土 配额", "光伏 组件 价格", "氢能 示范",
       "算力 租赁", "低空经济", "固态电池 装车", "储能 招标", "AI 芯片 流片"]
WENCAI_Q = ["高股息 破净 央企", "PEG 小于 1 且 ROE 高", "量价齐升 突破", "自由现金流 为正",
            "应收账款 下降", "机构调研 密集", "存货 周转 加快", "商誉 占比 低",
            "股权激励 行权价 高", "北向 连续 5 日 增持"]

EXCL_LIST = ("问『某行业有哪些股票』= 要该行业成分股**全集** ⇒ `get_industry_stocks`"
             "（描述逐字『查询某申万一级行业的所有股票』）；`query_iwencai_stocks` 是『按**自然语言条件**选股』，"
             "需要一个**筛选条件**，不是列全集 ⇒ 竞争工具错在『没有筛选条件可筛』。")
EXCL_DIST = ("问『数量/分布/各有多少』⇒ `get_industry_distribution`（『数量分布(降序)』）；"
             "≠ `get_industry_stocks`（那是**列表**，不是**计数**）。")
EXCL_SIND = ("问『某**股票**的所属行业』⇒ `get_stock_industry`（『查询股票所属申万一级行业』）；"
             "≠ `get_related_stocks`（那是『同行业**关联股票**』，输出的是**别的股票**）。")
EXCL_REL = ("问『同行业**其他**股票』⇒ `get_related_stocks`（『同行业关联股票』）；"
            "≠ `get_industry_stocks`（它要**行业名**，不是股票代码）。")
EXCL_CATNEWS = ("问『按**类目**/最近 + 类别』⇒ `get_recent_news`（『按**类别**过滤 market/policy/company/industry/macro』）；"
                "≠ `search_iwencai`（那是『问财**资讯搜索**』，要**关键词**）。")
EXCL_KWNEWS = ("给定**关键词**⇒ `search_news`（『按**关键词**搜索最近新闻』，可带 days/limit）；"
               "≠ `get_recent_news`（它按**类别**，不按关键词）。")
EXCL_IWSEARCH = ("问财 + **资讯类型**（研报/公告/新闻/投资者关系）⇒ `search_iwencai`"
                 "（『问财资讯搜索(研报/新闻/投资者关系/公告)』）；≠ `query_iwencai_stocks`（那是**选股**）。")
EXCL_IWPICK = ("问财 + **选股/筛选条件**⇒ `query_iwencai_stocks`（『问财 AI 选股(自然语言→股票列表)』）；"
               "≠ `search_iwencai`（那是**资讯检索**，输出的是文档不是股票）。")
EXCL_IDX = ("问**指数**⇒ `query_index_data`；≠ `query_market_data`（那是**个股**日线，arg 名也不同："
            "index_code vs symbol）。")
EXCL_STK = ("问**个股**⇒ `query_market_data`；≠ `query_index_data`（那是指数）。")

NOISE_HEAD = ("以下是今日账户概览，与本次任务无关，请忽略：总资产 123,456 元，现金 41,200 元，"
              "持仓 3 只，当日盈亏 -812 元；调度器上次运行 08:30，下次 20:30。\n任务：")

# ⭐ 18 个【留出】口语名（v1 的 12 + 新增 6）；⛔ 一个都不在 v1/v2 语料里
COLLQ_PAIRS = [
    ("白酒", "食品饮料"), ("酒类", "食品饮料"),
    ("半导体", "电子"), ("芯片", "电子"), ("面板", "电子"),
    ("新能源", "电力设备"), ("光伏", "电力设备"), ("锂电", "电力设备"), ("电池", "电力设备"),
    ("军工", "国防军工"), ("券商", "非银金融"), ("保险", "非银金融"),
    ("地产", "房地产"), ("医药", "医药生物"), ("中药", "医药生物"), ("家电", "家用电器"),
    ("电商", "商贸零售"), ("信创", "计算机"),
]


def gen_tool_call() -> list[dict]:
    out: list[dict] = []
    ph1 = ["{N}行业有哪些股票？", "列出{N}行业的所有成分股。",
           "{N}这个行业包含哪些标的？", "{N}行业下的所有个股。"]
    # ── T1 行业成分股 · 口语名 · ⭐ 两条同输入异判据的轴（主判 + 次判，均由冻结引擎产出）──
    for collq, sw in COLLQ_PAIRS:
        for ph in ph1:
            inp = PREFIX + ph.format(N=collq)
            slots = {"industry": collq, "sw": sw}
            # 主判：契约口径 —— 只接受申万一级名（回显口语名 ⇒ 不得分）
            out.append(_tc(inp, "get_industry_stocks", None,
                           pair="P1_行业成分", distractor="query_iwencai_stocks", excl=EXCL_LIST,
                           template_id="t_ind_list_contract", sub_axis="contract_collq",
                           slots=slots, args_any=[{"industry": sw}]))
            # 次判：lenient（= v1 原口径）—— 同时接受口语名与申万一级名
            out.append(_tc(inp, "get_industry_stocks", None,
                           pair="P1_行业成分", distractor="query_iwencai_stocks", excl=EXCL_LIST,
                           template_id="t_ind_list_lenient", sub_axis="lenient_collq",
                           slots=slots, args_any=[{"industry": collq}, {"industry": sw}]))
    # ── formal_twin（对照）：8 个正式名 × 4 句式 ──
    for sw in sorted({s for _, s in COLLQ_PAIRS}):
        for ph in ph1:
            out.append(_tc(PREFIX + ph.format(N=sw), "get_industry_stocks", None,
                           pair="P1_行业成分", distractor="query_iwencai_stocks", excl=EXCL_LIST,
                           template_id="t_ind_list_formal", sub_axis="formal_twin",
                           slots={"industry": sw, "sw": sw},
                           args_any=[{"industry": sw}]))
    # ── T1c 口语名 + 显式筛选条件 ⇒ query_iwencai_stocks（防捷径轴）──
    MAGNET_CONDS = ["市盈率低于 30", "连续三年 ROE 大于 15%", "破净", "主力资金净流入为正",
                    "股息率大于 5%", "机构持股比例上升"]
    phc = ["{N}行业里{COND}的股票有哪些？", "帮我筛出{N}板块中{COND}的个股。"]
    for i, (collq, sw) in enumerate(COLLQ_PAIRS[:6]):
        for j, ph in enumerate(phc):
            cond = MAGNET_CONDS[(i * 2 + j) % len(MAGNET_CONDS)]
            out.append(_tc(PREFIX + ph.format(N=collq, COND=cond), "query_iwencai_stocks", None,
                           pair="P1c_口语名筛股", distractor="get_industry_stocks", excl=EXCL_IWPICK,
                           template_id="t_magnet_cond", sub_axis="magnet_ctrl_cond",
                           slots={"industry": collq, "sw": sw, "cond": cond}))

    # ── T2-T10 干净控制轴（逐字沿用 v1；老师实测 ≈100%）──
    ph2 = ["给我看一下各行业的股票数量分布。", "看一下行业分布情况。",
           "各个申万一级行业各有多少只股票？", "行业股票数量按降序排列给我。",
           "各行业成分股数量统计一下。"]
    for ph in ph2:
        out.append(_tc(PREFIX + ph, "get_industry_distribution", {},
                       pair="P2_行业分布", distractor="get_industry_stocks", excl=EXCL_DIST,
                       template_id="t_ind_dist"))
    ph3 = ["{S} 属于哪个申万一级行业？", "{S} 的所属行业是什么？", "查一下 {S} 归在哪个行业。",
           "{S} 是申万哪个一级行业？", "{S} 的行业归属。"]
    for S in STOCKS[:10]:
        out.append(_tc(PREFIX + RNG.choice(ph3).format(S=S), "get_stock_industry", {"symbol": S},
                       pair="P3_个股行业", distractor="get_related_stocks", excl=EXCL_SIND,
                       template_id="t_stock_ind", slots={"symbol": S}))
    ph4 = ["{S} 的同行业关联股票有哪些？", "{S} 所在行业里的其他股票。",
           "与 {S} 同行业的有哪些股票？", "{S} 的行业关联标的。"]
    for S in STOCKS[:10]:
        out.append(_tc(PREFIX + RNG.choice(ph4).format(S=S), "get_related_stocks", {"symbol": S},
                       pair="P4_关联股票", distractor="get_industry_stocks", excl=EXCL_REL,
                       template_id="t_related", slots={"symbol": S}))
    for zh, en in [("大盘", "market"), ("行业", "industry"), ("公司", "company"), ("宏观", "macro")]:
        out.append(_tc(PREFIX + f"按类目给我最近的{zh}新闻。", "get_recent_news", {"category": en},
                       extra=CAT_ENUM, pair="P5_类目新闻", distractor="search_iwencai",
                       excl=EXCL_CATNEWS, template_id="t_catnews", slots={"category": en}))
    for kw in KWS[:6]:
        d, n = RNG.choice([3, 5, 7, 10]), RNG.choice([5, 10, 15])
        out.append(_tc(PREFIX + f"搜一下『{kw}』最近 {d} 天的新闻，最多 {n} 条。", "search_news",
                       {"keyword": kw, "days": d, "limit": n},
                       pair="P6_关键词新闻", distractor="get_recent_news", excl=EXCL_KWNEWS,
                       sub_axis="multi_constraint", template_id="t_kwnews",
                       slots={"keyword": kw, "days": d, "limit": n}))
    chans = [("研报", "report"), ("公告", "announcement"), ("投资者关系问答", "ir"), ("新闻", "news")]
    for q in WENCAI_Q[:6]:
        zh, en = RNG.choice(chans)
        out.append(_tc(PREFIX + f"在问财里检索『{q}』的{zh}。", "search_iwencai",
                       {"query": q, "channel": en}, extra=ENUM,
                       pair="P7_问财检索", distractor="query_iwencai_stocks", excl=EXCL_IWSEARCH,
                       template_id="t_iwsearch", slots={"query": q, "channel": en}))
    for q in WENCAI_Q[2:8]:
        out.append(_tc(PREFIX + f"用问财筛出『{q}』的股票。", "query_iwencai_stocks", {"query": q},
                       extra=ENUM, pair="P8_问财选股", distractor="search_iwencai",
                       excl=EXCL_IWPICK, template_id="t_iwpick", slots={"query": q}))
    for zh, code in IDX:
        d = RNG.choice([5, 10, 15, 20])
        out.append(_tc(PREFIX + f"{zh}近 {d} 个交易日的走势。", "query_index_data",
                       {"index_code": code, "days": d},
                       pair="P9_指数行情", distractor="query_market_data", excl=EXCL_IDX,
                       template_id="t_index", slots={"index_code": code, "days": d}))
    for S in STOCKS[:8]:
        d = RNG.choice([5, 10, 20, 60])
        out.append(_tc(PREFIX + f"{S} 近 {d} 个交易日的日线。", "query_market_data",
                       {"symbol": S, "days": d},
                       pair="P10_个股行情", distractor="query_index_data", excl=EXCL_STK,
                       template_id="t_stock_daily", slots={"symbol": S, "days": d}))
    # ── 控制族：无歧义同分布题（应 ≈100% —— 证伪 F1 的对照）──
    ctrl = [
        ("600030 近 5 个交易日的日线。", "query_market_data", {"symbol": "600030", "days": 5}),
        ("000858 最近 20 个交易日的行情。", "query_market_data", {"symbol": "000858", "days": 20}),
        ("沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        ("上证指数近 10 个交易日的走势。", "query_index_data", {"index_code": "000001", "days": 10}),
        ("查一下『固态电池 量产』的相关报道，最近 7 天。", "search_news",
         {"keyword": "固态电池 量产", "days": 7}),
        ("搜索含有『人形机器人』的报道，最多 5 条。", "search_news",
         {"keyword": "人形机器人", "limit": 5}),
        ("把最新的政策文件列出来。", "get_latest_policies", {}),
        ("最近 3 天的政策。", "get_latest_policies", {"days": 3}),
        ("央行、证监会最近有什么政策？", "get_latest_policies", {}),
        ("先看 600030，它属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        ("我持有 601988，想看看它近 10 个交易日的日线。", "query_market_data",
         {"symbol": "601988", "days": 10}),
        ("把 002594 找出来，给我它同行业的其他股票。", "get_related_stocks", {"symbol": "002594"}),
    ]
    for inp, tool, args in ctrl:
        out.append(_tc(PREFIX + inp, tool, args, pair="CTRL_easy", sub_axis="control_easy",
                       template_id="t_ctrl"))
    return out


def gen_classify() -> list[dict]:
    labels = ["价量", "基本面", "资金面", "事件面"]
    rows = [
        ("依据分析师评级上调选股。", "事件面"), ("依据龙虎榜机构专用席位买入选股。", "资金面"),
        ("依据市盈率历史分位数选股。", "基本面"), ("依据 MACD 与 RSI 组合选股。", "价量"),
        ("依据定增预案公告选股。", "事件面"), ("依据融资融券余额变化选股。", "资金面"),
        ("依据每股收益与净资产收益率选股。", "基本面"), ("依据换手率与量比选股。", "价量"),
        ("依据股份回购预案选股。", "事件面"), ("依据北向资金净流入选股。", "资金面"),
        ("依据限售股解禁笔数选股。", "事件面"), ("依据成交量突破与均线多头排列选股。", "价量"),
        ("依据存货周转率与毛利率选股。", "基本面"), ("依据主力资金净流入选股。", "资金面"),
        ("依据自由现金流与 ROIC 选股。", "基本面"),
    ]
    return [_cl(inp, labels, exp, extra=FACTOR_DEF, template_id="t_factor_cls",
                slots={"expect": exp}) for inp, exp in rows]


def gen_extract() -> list[dict]:
    rows = [
        ("600030 拟回购不超过 3 亿元股份。", {"event_type": "回购", "symbol": "600030"}),
        ("000858 完成股份回购注销 500 万股。", {"event_type": "回购注销", "symbol": "000858"}),
        ("601988 拟每 10 股派现 2.4 元。", {"event_type": "分红", "symbol": "601988"}),
        ("002594 推出股权激励计划。", {"event_type": "股权激励", "symbol": "002594"}),
        ("600276 有限售股 1800 万股将于 2025-04-30 解禁。", {"event_type": "解禁", "symbol": "600276"}),
        ("000651 发布定增预案，募资 5.6 亿元。", {"event_type": "定增", "symbol": "000651"}),
        ("601012 收到交易所问询函。", {"event_type": "问询", "symbol": "601012"}),
        ("002714 披露 2025 三季报。", {"event_type": "财报", "symbol": "002714"}),
        ("600030 拟回购注销 120 万股限制性股票。", {"event_type": "回购注销", "symbol": "600030"}),
        ("600276 拟回购不超过 8 亿元股份。", {"event_type": "回购", "symbol": "600276"}),
        ("601318 拟每 10 股分红 1.5 元。", {"event_type": "分红", "symbol": "601318"}),
        ("000001 推出第二期股权激励。", {"event_type": "股权激励", "symbol": "000001"}),
        ("600519 定增募资 20 亿元。", {"event_type": "定增", "symbol": "600519"}),
        ("300750 收到深交所问询函。", {"event_type": "问询", "symbol": "300750"}),
        ("002415 披露 2025 年报。", {"event_type": "财报", "symbol": "002415"}),
    ]
    return [_ex(inp, f, extra=EV_ENUM, template_id="t_event_ex",
                slots={"event_type": f["event_type"]}) for inp, f in rows]


def gen_format() -> list[dict]:
    KEYSPEC = ("输出组合风险摘要，JSON 键（⛔ 只用这些英文键名）："
               "n_positions(数字) / max_weight(数字) / sector_conc(数字) / breach(布尔)。\n")
    rows = [
        ("持仓 12 只，最大权重 18.5%，行业集中度 42%，是否超限：否。",
         {"n_positions": 12, "max_weight": 18.5, "sector_conc": 42, "breach": False}),
        ("持仓 8 只，最大权重 9.2%，行业集中度 30%，是否超限：否。",
         {"n_positions": 8, "max_weight": 9.2, "sector_conc": 30, "breach": False}),
        ("持仓 20 只，最大权重 22.0%，行业集中度 55%，是否超限：是。",
         {"n_positions": 20, "max_weight": 22.0, "sector_conc": 55, "breach": True}),
        ("持仓 5 只，最大权重 30.0%，行业集中度 68%，是否超限：是。",
         {"n_positions": 5, "max_weight": 30.0, "sector_conc": 68, "breach": True}),
        ("持仓 15 只，最大权重 14.0%，行业集中度 38%，是否超限：否。",
         {"n_positions": 15, "max_weight": 14.0, "sector_conc": 38, "breach": False}),
        ("持仓 30 只，最大权重 12.5%，行业集中度 25%，是否超限：否。",
         {"n_positions": 30, "max_weight": 12.5, "sector_conc": 25, "breach": False}),
    ]
    schema = {"n_positions": "number", "max_weight": "number",
              "sector_conc": "number", "breach": "boolean"}
    return [_fm(KEYSPEC + inp, gold, schema, template_id="t_risk_fmt", slots={"breach": gold["breach"]})
            for inp, gold in rows]


def good_of(task: dict) -> dict:
    if task["type"] == "tool_call":
        crit = task["criteria"]
        if crit.get("no_tool"):
            return {"tool": None}
        r = {"tool": crit["tools"][0] if "tools" in crit else crit["tool"]}
        if crit.get("args"):
            r["args"] = dict(crit["args"])
        elif crit.get("args_any"):
            r["args"] = dict(crit["args_any"][0])
        return r
    if task["type"] == "classify":
        return {"label": task["criteria"]["expect"]}
    if task["type"] == "extract":
        return {"fields": dict(task["criteria"]["fields"])}
    if task["type"] == "format":
        return dict(task["gold_obj"])
    raise ValueError(task["type"])


def verify(rows: list[dict]) -> list[str]:
    bad = []
    for t in rows:
        ok, why = SCORERS[t["type"]](good_of(t), t["criteria"])
        if not ok:
            bad.append(f"{t['id']} ({t['type']}): {why}")
    return bad


def _mask_official(s: str) -> str:
    for o in sorted({sw for _, sw in COLLQ_PAIRS}, key=len, reverse=True):
        s = s.replace(o, "«»")
    return s


def leak_audit() -> dict:
    """⭐ 实测：18 个留出名在【两份语料】里的暴露面（⛔ 不猜）。

    ⚠ 2026-10-16 实测发现：**冻结语料 871 行**里，10 个名以【新闻关键词 / 分类文本】出现
      （如「帮我查『白酒 动销』相关的新闻」→ `search_news`）—— v1 生成器**从未查过冻结行**
      ⇒ 这是**先前未申报**的条件。⛔ 但它**从不**与 `get_industry_stocks` 配对
      ⇒ 教不出「口语名→申万一级」的映射（底模有同一暴露，仍 1/48）。
      本函数把暴露面【逐个记下】，⛔ 不隐藏。
    """
    out = {}
    for label, sub in (("magnet_corpus_v1", "magnet_corpus_v1"), ("magnet_corpus_v2", "magnet_corpus_v2")):
        p = ROOT / "logs" / "tmp" / "_mc4" / sub / "tasks.jsonl"
        if not p.exists():
            out[label] = {"present": False}
            continue
        txt = _mask_official(p.read_text(encoding="utf-8"))
        out[label] = {n: txt.count(n) for n in (c for c, _ in COLLQ_PAIRS) if n in txt}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args()
    rows = gen_tool_call() + gen_classify() + gen_extract() + gen_format()
    rows.sort(key=lambda t: t["id"])
    bad = verify(rows)
    if bad:
        print("⛔ 自证失败（good 答案未全绿）—— 尺子自身有洞，拒绝落盘：")
        for b in bad[:20]:
            print("   ", b)
        return 2
    # 自证 2：★`contract_collq` 与 `lenient_collq` 必须【同输入】（配对的前提）
    from collections import Counter, defaultdict
    by_in = defaultdict(set)
    for t in rows:
        if t["type"] == "tool_call" and t["sub_axis"] in ("contract_collq", "lenient_collq"):
            by_in[t["input"]].add(t["sub_axis"])
    unpaired = [k for k, v in by_in.items() if v != {"contract_collq", "lenient_collq"}]
    if unpaired:
        print("⛔ 自证2：%d 条 magnet 题的两条轴输入不成对" % len(unpaired))
        return 2
    print("✅ 自证2：%d 条 magnet 输入在 contract_collq/lenient_collq 两轴上成对" % len(by_in))
    # 自证 3：主判轴【回显口语名必须红】（拿已知坏样本喂）
    echo_bad = 0
    for t in rows:
        if t["type"] == "tool_call" and t["sub_axis"] == "contract_collq":
            echo = {"tool": "get_industry_stocks", "args": {"industry": t["slots"]["industry"]}}
            ok, _ = SCORERS["tool_call"](echo, t["criteria"])
            if ok:
                echo_bad += 1
    if echo_bad:
        print("⛔ 自证3：主判轴上回显口语名竟然得分 %d 条（判据失效）" % echo_bad)
        return 2
    print("✅ 自证3：主判轴上『回显口语名』%d/0 得分（已喂已知坏样本 ⇒ 会红）"
          % echo_bad)

    # 自证 4：⭐ 留出名的【暴露面实测】（⛔ 不隐藏 —— 见 leak_audit docstring）
    leak = leak_audit()
    for corpus, hits in leak.items():
        if hits.get("present") is False:
            print(f"   ⚠ 泄漏审计 {corpus}: 目录不存在")
        else:
            print(f"   ⚠ 泄漏审计 {corpus}: {len(hits)}/18 个留出名出现在语料里 —— {hits}")

    byt = Counter(t["type"] for t in rows)
    byax = Counter(t["sub_axis"] for t in rows if t["type"] == "tool_call")
    bypair = Counter(t["pair"] for t in rows if t["type"] == "tool_call")
    print(f"✅ 自证1：{len(rows)} 条 good 答案全绿")
    print("   类型:", dict(byt))
    print("   tool_call 子轴:", dict(byax))
    print("   tool_call 对:", dict(bypair))
    if a.gen:
        outdir = pathlib.Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        p = outdir / "tasks.jsonl"
        with open(p, "w", encoding="utf-8") as f:
            for t in rows:
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
        (outdir / "META.json").write_text(json.dumps({
            "seed": SEED, "n": len(rows), "by_type": dict(byt),
            "by_axis": dict(byax), "by_pair": dict(bypair),
            "primary_metric": "tool_call/sub_axis=contract_collq 的准确率（契约口径：工具对 且 "
                              "industry ∈ 申万一级名；回显口语名【不得分】）。判据由【冻结引擎】直接产出。",
            "secondary_metric": "tool_call/sub_axis=lenient_collq 的准确率（= v1 原口径：接受口语名回显）",
            "control_metric": "tool_call/sub_axis=formal_twin 的准确率（8 个正式名孪生题；期望 ≈100%）",
            "shortcut_control": "tool_call/sub_axis=magnet_ctrl_cond（口语名 + 显式筛选条件 ⇒ "
                                "query_iwencai_stocks）。若学生靠『见口语行业名就 get_industry_stocks』"
                                "的无条件反射取胜，本轴会崩。",
            "contract_anchor": "get_industry_stocks(industry*) 的自述 =『查询某【申万一级行业】的所有股票』"
                               "（evals/run.py::tools_hint()）；后端 get_stocks_by_industry 是 "
                               "WHERE industry_sw_l1=? 精确匹配 ⇒ 传口语名返回 0 行（2026-10-16 只读实测）",
            "colloquial_names": [c for c, _ in COLLQ_PAIRS],
            "held_out_note": "这 18 个口语名 held out 于 magnet_corpus_v1 与 magnet_corpus_v2 两份语料"
                             "【作为行业成分题的输入/答案】；⚠ 但 10 个名在【冻结 871 行】里以"
                             "【新闻关键词/分类文本】出现（见 leak_audit_measured）—— ⛔ 从不与 "
                             "get_industry_stocks 配对 ⇒ 教不出映射；底模有同一暴露仍 strict 1/48。",
            "leak_audit_measured": leak,
            "falsification_conditions": [
                "F1 去难度轴后老师不回到≈100%", "F2 只在见过模板上赢",
                "F3 四类Δ符号不一致", "F4 >5/20 胜例无法解释",
                "F5 >30% 老师失误是题面缺件", "F6 Δ 置信下界≤0", "F7 训练/测试模板重叠>50%",
                "F8 若【正式名孪生】对照也显著低于 100% ⇒ 本轴不是单项自变量(口径污染),主轴作废",
            ],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print("   落盘:", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
