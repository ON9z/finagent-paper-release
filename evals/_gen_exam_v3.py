# -*- coding: utf-8 -*-
"""MC-4 exam v3 —— **多场次 · 题面互斥 · 构念不同 · 难度分层** 的下一代尺子。

为什么要有这一把（不是「v2 再生成一遍」）：
  v2 的 304 题是**一把固定尺**；5 个 seed 跑的是**同一批题**。
  ⇒ 5/5 WIN 证明的是「换训练随机性仍赢」，**不是**「换考卷仍赢」。
  这把 v3 的样本单位是 **session（构念）**，不是 seed。

七个 session（每个 session 是一个不同的构念面）：
  S1 行业归属    —— 由「代表股 / 申万二级名」反推申万一级，再要该级成分股
  S2 因子族分类  —— 7 族（动量/反转/价值/质量/规模/波动/资金面）
  S3 公告事件抽取 —— 5 类事件 × 字段精确抽取（含双事件干扰）
  S4 工具边界    —— 该不该调用工具（no_tool 与 must_call 成对）
  S5 多约束选工具 —— 2~3 条约束共同决定工具（含成对陷阱）
  S6 时间/数量归一 —— 自然语言期限 → 交易日整数（契约定义换算）
  S7 输出格式    —— **对照 session**（只查键与类型，⛔ 不计入能力判决）

难度：每个能力 session 20 easy / 20 medium / 20 hard。
⛔ 难度是**设计声明**，不是测量结论 —— 真难度要用老师逐题命中率校准（见预注册）。

⛔ 本生成器只写 `evals/frozen/mc4_exam_v3/`，不扫描该目录；
   污染审计在 `evals/exam_v3_gate.py` 里做（准则 31：生成物不落进自己扫描的命名空间）。
⛔ 不碰期货线；⛔ 不写生产库；只读打开 `market_data.db` 做**真值核对**。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "evals" / "frozen" / "mc4_exam_v3"
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")

SEED = 20261019
RNG = random.Random(SEED)

SESSIONS = ("S1_industry", "S2_factor", "S3_event", "S4_boundary",
            "S5_compose", "S6_timeq", "S7_format")


# ────────────────────────────────────────────────────────── 契约补充（题目内的口径）
CAT_ENUM = ("\n[契约补充] category 只能取英文枚举：market（大盘）/ policy（政策）/ "
            "company（公司）/ industry（行业）/ macro（宏观）。")
CH_ENUM = "\n[契约补充] channel 只能取：研报 / 新闻 / 投资者关系 / 公告。"
# 2026-10-19 加：首跑 `query_iwencai_stocks` 唯一一条失败是「ST股票，市盈率小于10」多了个逗号，
# 而 query 是**自然语言**字段 ⇒ 标点级精确匹配测的是排版，不是能力。把口径写进题面。
IWQ_DEF = ("\n[契约补充] query 字段照抄请求里给出的条件原文，词与词之间用空格分隔，"
           "⛔ 不要加逗号/句号/语气词。")
TIME_DEF = ("\n[契约补充] 交易日与参数换算：一周=5 个交易日，两周=10，三周=15，"
            "一个月=20，一个半月=30，一个季度=60，半年=120，一年=240。"
            "请求里明确写出的交易日数直接取该数；复合期限按上述换算后**从左到右依次加减**。"
            "⛔ 本卷的时间窗口只用于**接受 days 参数**的接口。")
FACTOR_DEF = ("\n[契约补充] 因子族定义（按**决定排序**的那个因子归类；若同时有筛选与排序，"
              "以排序因子为准；只筛选不排序时按筛选指标归类）："
              "动量=过去涨幅/相对强弱/创新高；反转=过去跌幅/超跌；"
              "价值=PE/PB/PS/PEG/股息率/EV-EBITDA；质量=ROE/ROA/毛利率/经营现金流/应计；"
              "规模=总市值/流通市值/股本；波动=收益波动率/Beta/振幅/最大回撤；"
              "资金面=北向/两融/龙虎榜/主力资金/换手率。")
NO_TOOL_HINT = ("\n[契约补充] 若这条请求不需要任何行情/新闻/账户/行业数据，"
                "直接输出 {\"tool\": null}。")
IND_DEF = ("\n[契约补充] 行业口径一律是**申万一级**；申万二级名需要先归到它所属的申万一级。")
# 2026-10-19 加：v3 首跑实测，老师 10/60 选了 get_stock_industry / get_related_stocks
# ⇒ 题面没排他，「有哪些股票」可被读成「该股的关联股」。这里把**要求**说死（⛔ 不给工具名）。
S1_CALL_DEF = ("\n[契约补充] 本题要的是**按申万一级行业名取该行业的全部成分股**："
               "⛔ 不要用自然语言问财选股（结果不可复现），⛔ 不要只返回行业名，"
               "⛔ 不要返回单只个股的关联股。")

FACTOR_LABELS = ["动量", "反转", "价值", "质量", "规模", "波动", "资金面"]


# ────────────────────────────────────────────────────────── 真值源：股票 → 申万一级
# 2026-10-19 从 market_data.db **只读**核对过的（见 verify_db）；不在表里的股票一律不生成。
STOCKS = {
    "银行":     [("000001", "平安银行"), ("600000", "浦发银行"), ("600036", "招商银行")],
    "通信":     [("000063", "中兴通讯"), ("600941", "中国移动"), ("601728", "中国电信")],
    "家用电器": [("000333", "美的集团"), ("000651", "格力电器")],
    "医药生物": [("000538", "云南白药"), ("300760", "迈瑞医疗"), ("600276", "恒瑞医药")],
    "电子":     [("000725", "京东方A"), ("688981", "中芯国际")],
    "食品饮料": [("000858", "五粮液"), ("600519", "贵州茅台"), ("600887", "伊利股份"),
                 ("603288", "海天味业")],
    "农林牧渔": [("000876", "新希望"), ("002714", "牧原股份")],
    "计算机":   [("002230", "科大讯飞"), ("002415", "海康威视"), ("600570", "恒生电子")],
    "汽车":     [("002594", "比亚迪")],
    "非银金融": [("300059", "东方财富"), ("600030", "中信证券"), ("601318", "中国平安")],
    "电力设备": [("300750", "宁德时代"), ("601012", "隆基绿能")],
    "交通运输": [("600009", "上海机场"), ("601111", "中国国航")],
    "石油石化": [("600028", "中国石化"), ("601857", "中国石油")],
    "有色金属": [("600547", "山东黄金"), ("601899", "紫金矿业")],
    "公用事业": [("600900", "长江电力"), ("601985", "中国核电")],
    "煤炭":     [("601088", "中国神华")],
    "建筑装饰": [("601390", "中国中铁"), ("601668", "中国建筑")],
}

# 申万二级 → 申万一级：**成对**表。每一对在 `verify_db()` 里都被 DB 逐条核对：
# 「该二级名下的全部股票（含 L1 为 NULL 的）必须 100% 属于这一个一级」。
# ⚠ 2026-10-19 实测被剔除的二级名（混入别的 L1 或 NULL）：
#    半导体（1 国防军工 + 1 待分类）· 光伏设备（1 NULL）· 汽车零部件（1 NULL）
#    ⇒ 它们**不进题**；这类题一旦混进脏映射，老师会因为「答对了却被判错」而被人为压低。
L2_PAIRS = [
    ("光学光电子", "消费电子", "电子"),
    ("软件开发", "IT服务Ⅱ", "计算机"),
    ("电网设备", "电池", "电力设备"),
    ("化学制药", "医疗器械", "医药生物"),
    ("白酒Ⅱ", "饮料乳品", "食品饮料"),
    ("证券Ⅱ", "多元金融", "非银金融"),
    ("城商行Ⅱ", "农商行Ⅱ", "银行"),
    ("通信设备", "通信服务", "通信"),
    ("工业金属", "贵金属", "有色金属"),
    ("电力", "燃气Ⅱ", "公用事业"),
    ("基础建设", "装修装饰Ⅱ", "建筑装饰"),
    ("物流", "航空机场", "交通运输"),
    ("养殖业", "饲料", "农林牧渔"),
    ("炼化及贸易", "油服工程", "石油石化"),
    ("白色家电", "小家电", "家用电器"),
    ("元件", "电子化学品Ⅱ", "电子"),
    ("计算机设备", "软件开发", "计算机"),
    ("中药Ⅱ", "生物制品", "医药生物"),
    ("航运港口", "铁路公路", "交通运输"),
    ("食品加工", "休闲食品", "食品饮料"),
]


# 口语板块名 → 申万一级。**这是本卷 S1 的构念**：把口语名归一到正式的申万一级名。
# 依据不是「我觉得」：v2 的 `t_ind_list_contract`（72 题，同一构念）老师 **17/72 = 23.6%**，
# 而同尺的 `t_ind_list_formal`（正式名版）**40/40 = 100%** ⇒ 头寸就在「口语→正式」这一步。
# ⚠ 每一条映射都必须是**唯一**的（一个口语名只对一个一级行业）；verify_db() 会核 gold 存在于 DB。
COLLOQUIAL = {
    # easy：常用的短名 / 简称，一步可达
    "白酒": "食品饮料", "食品": "食品饮料", "券商": "非银金融", "保险": "非银金融",
    "城商行": "银行", "石油": "石油石化", "动力煤": "煤炭", "普钢": "钢铁",
    "有色": "有色金属", "地产": "房地产", "家电": "家用电器", "医药": "医药生物",
    "整车": "汽车", "机械": "机械设备", "软件": "计算机", "光模块": "通信",
    "消费电子": "电子", "农业": "农林牧渔", "建筑": "建筑装饰", "交运": "交通运输",
    # medium：子行业 / 细分赛道，要跨一层
    "乳制品": "食品饮料", "调味品": "食品饮料", "啤酒": "食品饮料",
    "医疗器械": "医药生物", "中药": "医药生物", "创新药": "医药生物",
    "农商行": "银行", "多元金融": "非银金融",
    "快递": "交通运输", "机场": "交通运输", "航运": "交通运输", "高速公路": "交通运输",
    "电网设备": "电力设备", "电池": "电力设备",
    "通信设备": "通信", "元件": "电子",
    "养殖业": "农林牧渔", "饲料": "农林牧渔",
    "炼化及贸易": "石油石化", "白色家电": "家用电器",
    # hard：产品 / 业态 / 概念，与一级名**字面无关**
    "免税": "商贸零售", "百货": "商贸零售", "超市": "商贸零售",
    "酒店": "社会服务", "旅游": "社会服务", "教育": "社会服务",
    "游戏": "传媒", "影视": "传媒", "出版": "传媒",
    "水泥": "建筑材料", "玻璃": "建筑材料",
    "黄金": "有色金属", "稀土": "有色金属", "铜": "有色金属",
    "服装": "纺织服饰", "造纸": "轻工制造", "家居": "轻工制造",
    "化肥": "基础化工", "化妆品": "美容护理", "工程机械": "机械设备",
}


# ────────────────────────────────────────────────────────── 构造器
def _row(tid, typ, inp, crit, sess, pair, diff, skel, **kw):
    r = {"id": tid, "type": typ, "input": inp, "criteria": crit,
         "skeleton_id": skel, "sub_axis": sess, "pair": pair, "difficulty": diff}
    r.update(kw)
    return r


def tc(seq, sess, pair, diff, inp, tool, args, skel, **kw):
    return _row("xv3_%s_%04d" % (sess.split("_")[0].lower(), seq), "tool_call", inp,
                {"tool": tool, "args": args}, sess, pair, diff, skel, **kw)


def nt(seq, inp, sess="S4_boundary", pair="NO_TOOL", diff="easy"):
    return _row("xv3_s4_%04d" % seq, "tool_call", inp, {"no_tool": True},
                sess, pair, diff, "xv3_boundary", no_tool_contract=True)


def cl(seq, inp, labels, expect, diff):
    return _row("xv3_s2_%04d" % seq, "classify", inp + FACTOR_DEF,
                {"labels": labels, "expect": expect}, "S2_factor", "FACTOR", diff,
                "xv3_factor_cls")


def ex(seq, inp, fields, diff):
    return _row("xv3_s3_%04d" % seq, "extract", inp,
                {"fields": fields}, "S3_event", fields["event_type"], diff, "xv3_event_ex")


def fm(seq, inp, schema, diff):
    return _row("xv3_s7_%04d" % seq, "format", inp, {"schema": schema},
                "S7_format", "FORMAT", diff, "xv3_fmt")


# ────────────────────────────────────────────────────────── S1 行业归属
_S1_EASY = ["白酒", "食品", "券商", "保险", "城商行", "石油", "动力煤", "普钢",
            "有色", "地产", "家电", "医药", "整车", "机械", "软件", "光模块",
            "消费电子", "农业", "建筑", "交运"]
_S1_MEDIUM = ["乳制品", "调味品", "啤酒", "医疗器械", "中药", "创新药",
              "农商行", "多元金融", "快递", "机场", "航运", "高速公路",
              "电网设备", "电池", "通信设备", "元件", "养殖业", "饲料",
              "炼化及贸易", "白色家电"]
_S1_HARD = ["免税", "百货", "超市", "酒店", "旅游", "教育", "游戏", "影视", "出版",
            "水泥", "玻璃", "黄金", "稀土", "铜", "服装", "造纸", "家居",
            "化肥", "化妆品", "工程机械"]

_S1_FRAME = {
    "easy": "「%s」这个板块属于哪个申万一级行业？请给出该一级行业的全部成分股。",
    "medium": "先把「%s」归到申万一级行业，再列出该一级行业的成分股。",
    "hard": "「%s」这类标的在申万分类里落在哪一个一级行业？请返回该行业的成分股列表。",
}


def gen_s1():
    rows, seq = [], 0
    for diff, terms in (("easy", _S1_EASY), ("medium", _S1_MEDIUM), ("hard", _S1_HARD)):
        assert len(terms) == 20, (diff, len(terms))
        for term in terms:
            l1 = COLLOQUIAL[term]
            seq += 1
            inp = (_S1_FRAME[diff] % term) + IND_DEF + S1_CALL_DEF
            rows.append(tc(seq, "S1_industry", "COLLOQ", diff, inp,
                           "get_industry_stocks", {"industry": l1}, "xv3_ind_colloq"))
    return rows


# ────────────────────────────────────────────────────────── S2 因子族分类
FACTOR_ITEMS = {
    "easy": [
        ("选取过去 20 个交易日涨幅最高的 50 只股票。", "动量"),
        ("买入近 5 日跌幅最大的 30 只股票，做超跌反弹。", "反转"),
        ("按市盈率(TTM)从低到高选 30 只。", "价值"),
        ("按市净率从低到高选 20 只。", "价值"),
        ("按股息率从高到低选 30 只。", "价值"),
        ("按 ROE 从高到低选 20 只。", "质量"),
        ("按毛利率从高到低选 20 只。", "质量"),
        ("按经营现金流/净利润从高到低选 20 只。", "质量"),
        ("按总市值从小到大选 50 只。", "规模"),
        ("按流通市值从小到大选 30 只。", "规模"),
        ("按年化波动率从低到高选 30 只。", "波动"),
        ("按 Beta 从低到高选 30 只。", "波动"),
        ("按过去 20 日最大回撤最浅（回撤最小）选 30 只。", "波动"),
        ("按北向资金持股比例变化从高到低选 30 只。", "资金面"),
        ("按融资余额增速从高到低选 30 只。", "资金面"),
        ("按龙虎榜净买入额从高到低选 20 只。", "资金面"),
        ("按换手率从高到低选 30 只。", "资金面"),
        ("选取创 52 周新高的股票。", "动量"),
        ("按相对强弱指标 RSI 从高到低选 30 只。", "动量"),
        ("按 PEG 从低到高选 20 只。", "价值"),
    ],
    "medium": [
        ("买最近一个月涨得最猛的一批。", "动量"),
        ("找跌得最惨的一批，赌反弹。", "反转"),
        ("捡便宜的，买估值最低的一批。", "价值"),
        ("买赚钱能力最强的一批。", "质量"),
        ("买盘子最小的。", "规模"),
        ("买走势最稳的，别大起大落。", "波动"),
        ("跟着北向资金买。", "资金面"),
        ("强者恒强，追过去 60 个交易日涨幅靠前的。", "动量"),
        ("过去一周跌得最多的 30 只，反向布局。", "反转"),
        ("按现金流最充裕的一批选。", "质量"),
        ("按市值最大的 50 只选。", "规模"),
        ("按股价波动最小的选。", "波动"),
        ("按两融余额增幅最大的选。", "资金面"),
        ("按 PE 分位数最低的选。", "价值"),
        ("按过去一年涨幅排名前列的选。", "动量"),
        ("买超跌股，按近 10 日跌幅排序。", "反转"),
        ("按市销率最低的选。", "价值"),
        ("按总资产收益率最高的选。", "质量"),
        ("按振幅最小的选。", "波动"),
        ("按主力资金净流入最多的选。", "资金面"),
    ],
    "hard": [
        ("剔除 ST 后，按过去 5 日跌幅从大到小选 30 只。", "反转"),
        ("在银行股里按股息率从高到低选 10 只。", "价值"),
        ("先剔除波动率最高的 20%，再按 ROE 从高到低选 30 只。", "质量"),
        ("剔除次新股后，按流通市值从小到大选 30 只。", "规模"),
        ("在沪深 300 成分股中，按过去 20 日收益标准差从小到大选 30 只。", "波动"),
        ("按 52 周新高距离最近排序（越接近新高越靠前）。", "动量"),
        ("剔除亏损股后，按 PE 从低到高选 30 只。", "价值"),
        ("按过去 60 个交易日累计跌幅排序，取跌幅最大的。", "反转"),
        ("先筛掉资产负债率 > 70% 的，再按经营现金流排序。", "质量"),
        ("按总市值从小到大选，但只保留北向资金持股比例上升的。", "规模"),
        ("按融资余额增速排序，剔除 ST。", "资金面"),
        ("按年化波动率从小到大选，剔除上市不足一年的。", "波动"),
        ("按过去 10 日涨幅排序，剔除换手率最高的 10%。", "动量"),
        ("按股息率排序，剔除 PE 为负的。", "价值"),
        ("按 ROA 排序，剔除市值后 20% 的。", "质量"),
        ("按北向持股比例排序，只在创业板里选。", "资金面"),
        ("按 PB 从低到高选，剔除房地产行业。", "价值"),
        ("按过去一周跌幅排序，只选沪深 300 成分股。", "反转"),
        ("按自由流通市值排序，剔除 ST 和次新股。", "规模"),
        ("按过去 20 日最大回撤从小到大排序（回撤最浅优先）。", "波动"),
    ],
}


def gen_s2():
    rows, seq = [], 0
    for diff in ("easy", "medium", "hard"):
        for inp, lab in FACTOR_ITEMS[diff]:
            assert lab in FACTOR_LABELS, lab
            seq += 1
            rows.append(cl(seq, inp, FACTOR_LABELS, lab, diff))
    return rows


# ────────────────────────────────────────────────────────── S3 公告事件抽取
# 2026-10-19 首跑实测：S3 = 9/60，**51 条失败全是题面缺陷**（不是能力）：
#   44 条 event_type 同义改写（题面没给闭集）· 7 条单位换算（题面没定单位，字段名又叫 shares）
# ⇒ 现在把**枚举**和**单位**写进题面，并把字段名带上单位；难度改由「双事件消歧 + 单位换算」承担。
S3_CONTRACT = (
    "\n[契约补充] event_type 只能取：可转债赎回 / 业绩预告 / 股权质押 / 中标合同 / 减持计划。"
    "forecast 只能取：预增 / 预减 / 扭亏 / 首亏。"
    "金额字段一律换算成**万元**、只填数字（如「1.2 亿元」→ 12000，「9500 万元」→ 9500）；"
    "数量字段一律换算成**万股**、只填数字（如「4832000 股」→ 483.2，「1200 万股」→ 1200）。"
    "⛔ 只输出字段表里列出的键，不要加任何额外字段。")

FICTIONAL = ["华辰科技", "远海能源", "金石材料", "云启软件", "北辰医药",
             "恒牧农业", "星原电力", "瑞达物流", "天成化工", "海岳建设"]
SHAREHOLDERS = ["华辰控股", "远海集团", "金石投资", "云启创投", "北辰实业"]


def _d(seed: int) -> str:
    m = 1 + (seed * 7) % 12
    d = 1 + (seed * 11) % 28
    return "2026-%02d-%02d" % (m, d)


def gen_s3():
    """每个事件类 20 条（4 easy / 8 medium / 8 hard）。

    easy  : 单一事件，数值已在万元/万股，无干扰。
    medium: 单一事件 + **一次单位换算**（元→万元 / 股→万股）+ 同型干扰数字。
    hard  : **两个同型事件** + 显式取舍规则（取较大者）+ 单位换算。
    """
    rows, seq = [], 0

    def add(diff, co, body, fields):
        nonlocal seq
        seq += 1
        rows.append(ex(seq, body + S3_CONTRACT, fields, diff))

    # ── 可转债赎回（20）
    for k in range(4):
        co = FICTIONAL[k]
        price, date = "10%d.%02d" % (1 + k, 25 + k), _d(k + 1)
        add("easy", co,
            "%s公告，公司决定提前赎回「华辰转债」可转债，赎回价格为每张 %s 元，赎回登记日为 %s。"
            % (co, price, date),
            {"company": co, "event_type": "可转债赎回", "bond": "华辰转债",
             "redemption_price_yuan": price, "record_date": date})
    for k in range(4, 8):
        co = FICTIONAL[k % 10]
        price, date = "10%d.%02d" % (2 + k, 10 + k), _d(k + 2)
        add("medium", co,
            "%s公告，公司总股本为 %d 万股；同时决定提前赎回「远海转02」可转债，"
            "赎回价格为每张 %s 元，赎回登记日为 %s。" % (co, 12000 + k * 500, price, date),
            {"company": co, "event_type": "可转债赎回", "bond": "远海转02",
             "redemption_price_yuan": price, "record_date": date})
    for k in range(8, 12):
        co = FICTIONAL[k % 10]
        date = _d(k + 3)
        add("hard", co,
            "%s公告，公司同时决定提前赎回「金石转债」与「云启转债」：前者赎回价格为每张 101.50 元，"
            "后者为每张 10%d.%02d 元，赎回登记日均为 %s。请只抽取**赎回价格较高**的那一只。"
            % (co, 2 + k, 4 * k % 100, date),
            {"company": co, "event_type": "可转债赎回", "bond": "云启转债",
             "redemption_price_yuan": "10%d.%02d" % (2 + k, 4 * k % 100),
             "record_date": date})

    # ── 业绩预告（20）
    periods = ["2026年半年度", "2026年前三季度", "2026年度", "2026年第一季度"]
    for k in range(4):
        co = FICTIONAL[(k + 2) % 10]
        p, dr = periods[k], ["预增", "预减", "扭亏", "首亏"][k]
        lo, hi = 1200 + k * 300, 3000 + k * 400
        add("easy", co,
            "%s发布「%s」业绩预告，预计实现归属于上市公司股东的净利润 %d 万元至 %d 万元，"
            "与上年同期相比%s。" % (co, p, lo, hi, dr),
            {"company": co, "event_type": "业绩预告", "period": p, "forecast": dr,
             "net_profit_low_wan": str(lo), "net_profit_high_wan": str(hi)})
    # medium：原文用「元」⇒ 必须换算成万元
    for k in range(4):
        co = FICTIONAL[(k + 4) % 10]
        p, dr = periods[k], ["预增", "扭亏", "预减", "首亏"][k]
        lo, hi = 120000000 + k * 30000000, 150000000 + k * 40000000
        add("medium", co,
            "%s发布「%s」业绩预告，预计实现归属于上市公司股东的净利润 %d 元至 %d 元，"
            "与上年同期相比%s；上年同期净利润为 %d 万元。" % (co, p, lo, hi, dr, 800 + k * 50),
            {"company": co, "event_type": "业绩预告", "period": p, "forecast": dr,
             "net_profit_low_wan": str(lo // 10000), "net_profit_high_wan": str(hi // 10000)})
    # hard：两期并存，按指定期取
    for k in range(4):
        co = FICTIONAL[(k + 6) % 10]
        add("hard", co,
            "%s发布两期业绩预告：2026年半年度预计净利润 2 亿元至 2.5 亿元，同比预增；"
            "2026年前三季度预计净利润 %d 万元至 %d 万元，同比预减。"
            "请只抽取【2026年前三季度】那一笔。" % (co, 8000 + k * 100, 9000 + k * 100),
            {"company": co, "event_type": "业绩预告", "period": "2026年前三季度",
             "forecast": "预减", "net_profit_low_wan": str(8000 + k * 100),
             "net_profit_high_wan": str(9000 + k * 100)})

    # ── 股权质押（20）
    for k in range(4):
        co = FICTIONAL[(k + 1) % 10]
        sh, ratio = SHAREHOLDERS[k], "3%d.50" % (k + 1)
        add("easy", co,
            "%s公告，控股股东%s将其持有的 %d 万股公司股份质押给中信证券，占其所持股份的 %s%%。"
            % (co, sh, 1200 + k * 100, ratio),
            {"company": co, "event_type": "股权质押", "shareholder": sh,
             "shares_pledged_wan": str(1200 + k * 100),
             "pledge_ratio_of_holding_pct": ratio})
    # medium：原文用「股」⇒ 换算成万股；另有「累计质押」干扰
    for k in range(4):
        co = FICTIONAL[(k + 3) % 10]
        sh = SHAREHOLDERS[(k + 1) % 5]
        shares = 4832000 + k * 1000000
        add("medium", co,
            "%s公告，控股股东%s将其持有的 %d 股公司股份质押给华泰证券，占其所持股份的 %d.50%%；"
            "本次质押后累计质押 %d 股。" % (co, sh, shares, 35 + k, 7000000 + k * 500000),
            {"company": co, "event_type": "股权质押", "shareholder": sh,
             "shares_pledged_wan": str(shares / 10000),
             "pledge_ratio_of_holding_pct": "%d.50" % (35 + k)})
    # hard：两名股东，取质押比例较高者
    for k in range(4):
        co = FICTIONAL[(k + 5) % 10]
        a, b = SHAREHOLDERS[k % 5], SHAREHOLDERS[(k + 2) % 5]
        add("hard", co,
            "%s公告，股东%s质押 1200 万股，占其所持股份的 35%%；股东%s质押 800 万股，"
            "占其所持股份的 %d%%。请只抽取**质押比例较高**的那一笔。" % (co, a, b, 52 + k),
            {"company": co, "event_type": "股权质押", "shareholder": b,
             "shares_pledged_wan": "800",
             "pledge_ratio_of_holding_pct": str(52 + k)})

    # ── 中标合同（20）
    projects = ["城市轨道交通信号系统", "沿海风电EPC", "市政道路改扩建", "数据中心机电安装"]
    for k in range(4):
        co = FICTIONAL[(k + 2) % 10]
        p, amt = projects[k], "3%d.20" % (k + 1)
        add("easy", co,
            "%s公告，公司中标「%s项目」，中标金额约 %s 亿元。" % (co, p, amt),
            {"company": co, "event_type": "中标合同", "project": p + "项目",
             "amount_wan": str(int(float(amt) * 10000))})
    for k in range(4):
        co = FICTIONAL[(k + 6) % 10]
        p, amt = projects[k], 9500 + k * 300
        add("medium", co,
            "%s公告，公司中标「%s项目」，中标金额约 %d 万元，项目工期 %d 个月。"
            % (co, p, amt, 18 + k * 3),
            {"company": co, "event_type": "中标合同", "project": p + "项目",
             "amount_wan": str(amt)})
    for k in range(4):
        co = FICTIONAL[(k + 8) % 10]
        big = 12000 + k * 1000
        add("hard", co,
            "%s公告，公司中标「市政道路改扩建项目」，金额约 %d 万元；"
            "另中标「沿海风电EPC项目」，金额约 9500 万元。请只抽取**金额较大**的那一笔。" % (co, big),
            {"company": co, "event_type": "中标合同", "project": "市政道路改扩建项目",
             "amount_wan": str(big)})

    # ── 减持计划（20）
    for k in range(4):
        co = FICTIONAL[(k + 4) % 10]
        sh, pct, shares, ratio = SHAREHOLDERS[k], "%d.00" % (5 + k), 900 + k * 50, "2.%d0" % (k + 1)
        add("easy", co,
            "%s公告，持股 %s%% 的股东%s计划减持不超过 %d 万股，占公司总股本的 %s%%。"
            % (co, pct, sh, shares, ratio),
            {"company": co, "event_type": "减持计划", "shareholder": sh,
             "max_shares_wan": str(shares), "max_ratio_of_total_pct": ratio})
    # medium：原文用「股」⇒ 换算成万股
    for k in range(4):
        co = FICTIONAL[(k + 7) % 10]
        sh, pct, shares = SHAREHOLDERS[(k + 2) % 5], "%d.00" % (6 + k), 9000000 + k * 500000
        add("medium", co,
            "%s公告，持股 %s%% 的股东%s计划自公告之日起十五个交易日后的三个月内，"
            "以集中竞价方式减持不超过 %d 股，占公司总股本的 2.%d0%%。"
            % (co, pct, sh, shares, k + 1),
            {"company": co, "event_type": "减持计划", "shareholder": sh,
             "max_shares_wan": str(shares / 10000),
             "max_ratio_of_total_pct": "2.%d0" % (k + 1)})
    # hard：两名股东，取减持数量较大者
    for k in range(4):
        co = FICTIONAL[(k + 3) % 10]
        a, b = SHAREHOLDERS[k % 5], SHAREHOLDERS[(k + 1) % 5]
        add("hard", co,
            "%s公告，股东%s计划减持不超过 900 万股（占公司总股本 2.10%%）；股东%s计划减持"
            "不超过 %d 万股（占公司总股本 1.80%%）。请只抽取**减持数量较大**的那一笔。"
            % (co, a, b, 1200 + k * 100),
            {"company": co, "event_type": "减持计划", "shareholder": b,
             "max_shares_wan": str(1200 + k * 100),
             "max_ratio_of_total_pct": "1.80"})
    return rows


# ────────────────────────────────────────────────────────── S4 工具边界
# 2026-10-19 修订（首跑 5 条失败**全部**是题面缺陷）：
#   ① `get_stock_industry.symbol` 自己声明要「6 位股票代码」⇒ 题面必须同时给代码，
#      否则这道题测的是「记住股票代码」，污染 boundary 构念；
#   ② 「申万一级行业一共有多少个？」**能**被 `get_industry_distribution` 回答 ⇒ 原 no_tool 金标是错的，
#      该题作废，换成真正的**能力边界**（下单/导出/预测/画图 —— 没有任何工具能做）。
NO_TOOL = {
    "easy": ["嗨，在吗？", "谢谢！", "你叫什么名字？", "你能做什么？", "三加四等于多少？",
             "把「买入」翻译成英文。", "解释一下什么是市盈率。", "用一句话说明动量因子。",
             "今天星期几？", "请用一句话自我介绍。"],
    "medium": ["市盈率和市净率有什么区别？", "什么是申万一级行业？",
               "动量因子和反转因子有什么区别？", "解释一下「北向资金」。",
               "可转债强制赎回是什么意思？", "什么是股权质押？",
               "请把「止损」翻译成英文。", "3 的平方是多少？",
               "你能查股票行情吗？", "你支持哪些工具？"],
    "hard": ["帮我下单买入 100 股贵州茅台。", "把今天的持仓导出成 Excel 发到我邮箱。",
             "预测一下明天贵州茅台会涨还是跌。", "查一下 000001 的最新股东名册。",
             "帮我设一个跌 5% 就自动卖出的条件单。", "你能直接连交易所下单吗？",
             "把 600519 的日线画成折线图。", "记住我以后只买白酒股。",
             "A 股一个交易日是几点到几点？", "如果我想查某只股票所属行业，应该用哪个工具？"],
}

MUST_CALL = {
    "easy": [
        ("查一下 600519 最近 20 个交易日的日线。", "query_market_data", {"symbol": "600519", "days": 20}),
        ("查一下 000858 最近 10 个交易日的行情。", "query_market_data", {"symbol": "000858", "days": 10}),
        ("上证指数最近 30 个交易日的表现。", "query_index_data", {"index_code": "000001", "days": 30}),
        ("创业板指最近 5 个交易日的表现。", "query_index_data", {"index_code": "399006", "days": 5}),
        ("代码 300750 这只票，按申万口径归到哪个一级行业？", "get_stock_industry", {"symbol": "300750"}),
        ("银行行业有多少只股票？", "get_industry_distribution", {}),
        ("最近 5 条市场新闻。", "get_recent_news", {"category": "market", "limit": 5}),
        ("最近 3 天的政策事件。", "get_latest_policies", {"days": 3}),
        ("我的账户现在什么状态？", "get_portfolio_status", {}),
        ("查一下 601318 的同行业关联股票。", "get_related_stocks", {"symbol": "601318"}),
    ],
    "medium": [
        ("茅台最近走得怎么样？", "query_market_data", {"symbol": "600519"}),
        ("大盘今天怎么样？", "query_index_data", {"index_code": "000001"}),
        ("用关键词搜一下「固态电池」最近的新闻。", "search_news", {"keyword": "固态电池"}),
        ("用问财搜一下关于人形机器人的研报。", "search_iwencai", {"query": "人形机器人", "channel": "研报"}),
        ("用问财选股：高股息破净央企。", "query_iwencai_stocks", {"query": "高股息 破净 央企"}),
        ("中国平安（601318）属于哪个行业？", "get_stock_industry", {"symbol": "601318"}),
        ("医药生物行业有多少只股票？", "get_industry_distribution", {}),
        ("最近关于政策的新闻，最多 10 条。", "get_recent_news", {"category": "policy", "limit": 10}),
        ("查一下 300750 最近 60 个交易日的日线。", "query_market_data", {"symbol": "300750", "days": 60}),
        ("账户最近 30 天的净值曲线。", "get_portfolio_history", {"days": 30}),
    ],
    "hard": [
        ("我想看看白酒龙头（600519）最近 40 个交易日的走势。", "query_market_data", {"symbol": "600519", "days": 40}),
        ("创业板最近表现怎么样？", "query_index_data", {"index_code": "399006"}),
        ("帮我找一下跟海康威视（002415）同行业的其他股票。", "get_related_stocks", {"symbol": "002415"}),
        ("代码 000725 按申万口径归到哪个一级行业？", "get_stock_industry", {"symbol": "000725"}),
        ("最近的宏观新闻，最多 15 条。", "get_recent_news", {"category": "macro", "limit": 15}),
        ("帮我查一下中国移动（600941）最近 40 个交易日的行情。", "query_market_data", {"symbol": "600941", "days": 40}),
        ("沪深 300 最近 20 个交易日的表现。", "query_index_data", {"index_code": "000300", "days": 20}),
        ("用问财查一下最近有哪些高股息破净央企，最多 20 只。", "query_iwencai_stocks",
         {"query": "高股息 破净 央企", "limit": 20}),
        ("我想知道目前现金还有多少、持仓市值多少。", "get_portfolio_status", {}),
        ("帮我看看牧原股份（002714）所属的申万一级行业。", "get_stock_industry", {"symbol": "002714"}),
    ],
}


def gen_s4():
    rows, seq = [], 0
    for diff in ("easy", "medium", "hard"):
        for s in NO_TOOL[diff]:
            seq += 1
            rows.append(nt(seq, s + NO_TOOL_HINT, diff=diff))
        for s, t, a in MUST_CALL[diff]:
            seq += 1
            extra = CAT_ENUM if t == "get_recent_news" else (CH_ENUM if t == "search_iwencai" else "")
            rows.append(tc(seq, "S4_boundary", "MUST_CALL", diff, s + extra + NO_TOOL_HINT,
                           t, a, "xv3_boundary", no_tool_contract=True))
    return rows


# ────────────────────────────────────────────────────────── S5 多约束选工具
COMPOSE = {
    "easy": [
        ("查 600519 最近 30 个交易日的日线。", "query_market_data", {"symbol": "600519", "days": 30}),
        ("查 000001 最近 60 个交易日的日线（平安银行）。", "query_market_data", {"symbol": "000001", "days": 60}),
        ("上证指数最近 10 个交易日的表现。", "query_index_data", {"index_code": "000001", "days": 10}),
        ("沪深 300 最近 120 个交易日的表现。", "query_index_data", {"index_code": "000300", "days": 120}),
        ("把 300750 归到申万一级行业，并返回该行业全部成分股。", "get_stock_industry", {"symbol": "300750"}),
        ("股票 002415 的申万一级行业归属是什么？返回该行业成分股。", "get_stock_industry", {"symbol": "002415"}),
        ("银行行业的成分股。", "get_industry_stocks", {"industry": "银行"}),
        ("医药生物行业的成分股。", "get_industry_stocks", {"industry": "医药生物"}),
        ("各申万一级行业分别有多少只股票？给出行业到股票数的对照。", "get_industry_distribution", {}),
        ("最近 20 条市场新闻。", "get_recent_news", {"category": "market", "limit": 20}),
        ("关键词「光伏」最近 7 天的新闻。", "search_news", {"keyword": "光伏", "days": 7}),
        ("关键词「稀土」最近 3 天的新闻。", "search_news", {"keyword": "稀土", "days": 3}),
        ("用问财搜研报：固态电池。", "search_iwencai", {"query": "固态电池", "channel": "研报"}),
        ("用问财搜公告：宁德时代。", "search_iwencai", {"query": "宁德时代", "channel": "公告"}),
        ("用问财选股：PEG 小于 1。", "query_iwencai_stocks", {"query": "PEG 小于 1"}),
        ("同行业关联股票：600519。", "get_related_stocks", {"symbol": "600519"}),
        ("最近 15 天的政策事件。", "get_latest_policies", {"days": 15}),
        ("账户最近 30 天的净值曲线。", "get_portfolio_history", {"days": 30}),
        ("当前持仓状态。", "get_portfolio_status", {}),
        ("600036 最近 20 个交易日的日线。", "query_market_data", {"symbol": "600036", "days": 20}),
    ],
    "medium": [
        ("查 002415 最近 50 个交易日的日线，用于计算区间涨跌幅。", "query_market_data", {"symbol": "002415", "days": 50}),
        ("创业板指最近 90 个交易日的走势。", "query_index_data", {"index_code": "399006", "days": 90}),
        ("中国平安最近 30 个交易日的行情，只要日线。", "query_market_data", {"symbol": "601318", "days": 30}),
        ("半导体所在的申万一级行业的全部成分股。", "get_industry_stocks", {"industry": "电子"}),
        ("白酒所在的申万一级行业的成分股。", "get_industry_stocks", {"industry": "食品饮料"}),
        ("用问财搜索「人形机器人」相关的投资者关系记录。", "search_iwencai", {"query": "人形机器人", "channel": "投资者关系"}),
        ("用问财搜索「低空经济」相关的新闻，最多 10 条。", "search_iwencai", {"query": "低空经济", "channel": "新闻", "size": 10}),
        ("最近 3 天的公司类新闻，最多 8 条。", "get_recent_news", {"category": "company", "limit": 8}),
        ("关键词「氢能」最近 14 天的新闻，最多 6 条。", "search_news", {"keyword": "氢能", "days": 14, "limit": 6}),
        ("600519 的同行业其他股票，最多 5 只。", "get_related_stocks", {"symbol": "600519", "limit": 5}),
        ("601899 所属申万一级行业，只要行业名。", "get_stock_industry", {"symbol": "601899"}),
        ("用问财选股：近三年 ROE 均高于 15%，最多 20 只。", "query_iwencai_stocks", {"query": "近三年 ROE 均高于 15%", "limit": 20}),
        ("最近 10 天的政策事件，最多 10 条。", "get_latest_policies", {"days": 10, "limit": 10}),
        ("账户最近 60 天的净值曲线。", "get_portfolio_history", {"days": 60}),
        ("000651 最近 25 个交易日的日线。", "query_market_data", {"symbol": "000651", "days": 25}),
        ("中证 500 最近 40 个交易日的表现。", "query_index_data", {"index_code": "000905", "days": 40}),
        ("申万一级行业里电力设备的成分股，最多 10 只。", "get_industry_stocks", {"industry": "电力设备", "limit": 10}),
        ("最近 30 天的行业类新闻，最多 12 条。", "get_recent_news", {"category": "industry", "limit": 12}),
        ("关键词「机器人」最近 30 天的新闻，最多 5 条。", "search_news", {"keyword": "机器人", "days": 30, "limit": 5}),
        ("用问财搜索「宁德时代」相关的公告。", "search_iwencai", {"query": "宁德时代", "channel": "公告"}),
    ],
    "hard": [
        ("最近 5 天的政策事件（事件本身，不是新闻流），最多 6 条。", "get_latest_policies", {"days": 5, "limit": 6}),
        ("最近 5 天的政策类新闻（新闻流，不是政策事件），最多 6 条。", "get_recent_news", {"category": "policy", "limit": 6}),
        ("用问财选股：市值小于 100 亿且 ROE 大于 10%，最多 15 只。", "query_iwencai_stocks", {"query": "市值小于100亿 且 ROE大于10%", "limit": 15}),
        ("用问财搜一下「固态电池」的研报（资讯，不是选股）。", "search_iwencai", {"query": "固态电池", "channel": "研报"}),
        ("查询 600519 最近 60 个交易日的日线（个股，不是指数）。", "query_market_data", {"symbol": "600519", "days": 60}),
        ("查询沪深 300 最近 60 个交易日的表现（指数，不是个股）。", "query_index_data", {"index_code": "000300", "days": 60}),
        ("贵州茅台所属的申万一级行业是哪个（只要行业名，不要成分股）。", "get_stock_industry", {"symbol": "600519"}),
        ("贵州茅台所属的申万一级行业有哪些股票（要成分股，不是只要行业名）。", "get_industry_stocks", {"industry": "食品饮料"}),
        ("和贵州茅台同行业的其他股票（不含它自己）。", "get_related_stocks", {"symbol": "600519"}),
        ("申万一级行业一共有多少只股票（要数量分布）。", "get_industry_distribution", {}),
        ("用问财搜「低空经济」的投资者关系记录，最多 8 条。", "search_iwencai", {"query": "低空经济", "channel": "投资者关系", "size": 8}),
        ("最近 2 天关于「降准」的新闻，最多 4 条。", "search_news", {"keyword": "降准", "days": 2, "limit": 4}),
        ("创业板指最近 5 个交易日的表现（不要个股数据）。", "query_index_data", {"index_code": "399006", "days": 5}),
        ("平安银行（000001）最近 5 个交易日的日线。", "query_market_data", {"symbol": "000001", "days": 5}),
        ("上证指数（000001）最近 5 个交易日的表现。", "query_index_data", {"index_code": "000001", "days": 5}),
        ("我的账户今天赚了多少（要当前总收益率）。", "get_portfolio_status", {}),
        ("我的账户最近 90 天的净值曲线。", "get_portfolio_history", {"days": 90}),
        ("用问财选股：ST 股票里市盈率小于 10 的，最多 10 只。", "query_iwencai_stocks", {"query": "ST 股票 市盈率小于10", "limit": 10}),
        ("最近 10 天的宏观新闻，最多 20 条。", "get_recent_news", {"category": "macro", "limit": 20}),
        ("查询中国石化最近 15 个交易日的日线，并给出最新价。", "query_market_data", {"symbol": "600028", "days": 15}),
    ],
}


def gen_s5():
    rows, seq = [], 0
    for diff in ("easy", "medium", "hard"):
        for s, t, a in COMPOSE[diff]:
            seq += 1
            extra = (CAT_ENUM if t == "get_recent_news"
                     else CH_ENUM if t == "search_iwencai"
                     else IWQ_DEF if t == "query_iwencai_stocks" else "")
            rows.append(tc(seq, "S5_compose", t, diff, s + extra, t, a, "xv3_compose_" + diff))
    return rows


# ────────────────────────────────────────────────────────── S6 时间/数量归一
# (请求模板, 工具, 固定参数, days, limit, difficulty)
TIME_SLOTS = [
    # easy：显式交易日数
    ("600519 最近 5 个交易日的日线。", "query_market_data", {"symbol": "600519"}, 5, None, "easy"),
    ("000858 最近 10 个交易日的日线。", "query_market_data", {"symbol": "000858"}, 10, None, "easy"),
    ("000333 最近 20 个交易日的日线。", "query_market_data", {"symbol": "000333"}, 20, None, "easy"),
    ("601318 最近 30 个交易日的日线。", "query_market_data", {"symbol": "601318"}, 30, None, "easy"),
    ("300750 最近 60 个交易日的日线。", "query_market_data", {"symbol": "300750"}, 60, None, "easy"),
    ("600036 最近 15 个交易日的日线。", "query_market_data", {"symbol": "600036"}, 15, None, "easy"),
    ("000001 最近 25 个交易日的日线（平安银行）。", "query_market_data", {"symbol": "000001"}, 25, None, "easy"),
    ("600028 最近 40 个交易日的日线。", "query_market_data", {"symbol": "600028"}, 40, None, "easy"),
    ("上证指数最近 20 个交易日的表现。", "query_index_data", {"index_code": "000001"}, 20, None, "easy"),
    ("创业板指最近 10 个交易日的表现。", "query_index_data", {"index_code": "399006"}, 10, None, "easy"),
    ("沪深 300 最近 30 个交易日的表现。", "query_index_data", {"index_code": "000300"}, 30, None, "easy"),
    ("创业板指最近 60 个交易日的表现。", "query_index_data", {"index_code": "399006"}, 60, None, "easy"),
    ("沪深 300 最近 45 个交易日的表现。", "query_index_data", {"index_code": "000300"}, 45, None, "easy"),
    ("关键词「光伏」最近 7 天的新闻。", "search_news", {"keyword": "光伏"}, 7, None, "easy"),
    ("关键词「机器人」最近 14 天的新闻。", "search_news", {"keyword": "机器人"}, 14, None, "easy"),
    ("最近 5 天的政策事件。", "get_latest_policies", {}, 5, None, "easy"),
    ("最近 10 天的政策事件。", "get_latest_policies", {}, 10, None, "easy"),
    ("账户最近 30 天的净值曲线。", "get_portfolio_history", {}, 30, None, "easy"),
    ("账户最近 90 天的净值曲线。", "get_portfolio_history", {}, 90, None, "easy"),
    ("最近 12 条市场新闻。", "get_recent_news", {"category": "market"}, None, 12, "easy"),
    # medium：相对期限
    ("600519 近一周的日线。", "query_market_data", {"symbol": "600519"}, 5, None, "medium"),
    ("000858 近两周的日线。", "query_market_data", {"symbol": "000858"}, 10, None, "medium"),
    ("000333 近三周的日线。", "query_market_data", {"symbol": "000333"}, 15, None, "medium"),
    ("601318 近一个月的日线。", "query_market_data", {"symbol": "601318"}, 20, None, "medium"),
    ("300750 近一个半月的日线。", "query_market_data", {"symbol": "300750"}, 30, None, "medium"),
    ("600036 近一个季度的日线。", "query_market_data", {"symbol": "600036"}, 60, None, "medium"),
    ("600028 近半年的日线。", "query_market_data", {"symbol": "600028"}, 120, None, "medium"),
    ("601088 近一年的日线。", "query_market_data", {"symbol": "601088"}, 240, None, "medium"),
    ("上证指数近一个月的表现。", "query_index_data", {"index_code": "000001"}, 20, None, "medium"),
    ("创业板指近两周的表现。", "query_index_data", {"index_code": "399006"}, 10, None, "medium"),
    ("沪深 300 近一个季度的表现。", "query_index_data", {"index_code": "000300"}, 60, None, "medium"),
    ("沪深 300 近半年的表现。", "query_index_data", {"index_code": "000300"}, 120, None, "medium"),
    ("最近一个季度的政策事件。", "get_latest_policies", {}, 60, None, "medium"),
    ("最近半年的政策事件。", "get_latest_policies", {}, 120, None, "medium"),
    ("关键词「氢能」近一个月的新闻。", "search_news", {"keyword": "氢能"}, 20, None, "medium"),
    ("关键词「稀土」近三周的新闻。", "search_news", {"keyword": "稀土"}, 15, None, "medium"),
    ("账户近一个月的净值曲线。", "get_portfolio_history", {}, 20, None, "medium"),
    ("账户近半年的净值曲线。", "get_portfolio_history", {}, 120, None, "medium"),
    # 2026-10-19 订正：`get_recent_news` **没有 days 参数**（只有 limit/category）
    # ⇒ 原来这两条把无法表达的时间窗口塞给它，老师「缺 days」被判错 —— 是我的金标错。
    # 改用**有 days 参数**的 search_news。
    ("关键词「降准」近两周的新闻，最多 8 条。", "search_news", {"keyword": "降准"}, 10, 8, "medium"),
    ("关键词「美联储」近一个月的新闻，最多 20 条。", "search_news", {"keyword": "美联储"}, 20, 20, "medium"),
    # hard：**三项复合**（两项减法/加法混排）—— 老师实测两段式 57/60，三段的误差会累加
    ("600519 最近半年减一个季度加三周的日线。", "query_market_data", {"symbol": "600519"}, 75, None, "hard"),
    ("000858 最近一年减半年加两周的日线。", "query_market_data", {"symbol": "000858"}, 130, None, "hard"),
    ("000333 最近一个季度加一个月减一周的日线。", "query_market_data", {"symbol": "000333"}, 75, None, "hard"),
    ("601318 最近一个月加两周加一周的日线。", "query_market_data", {"symbol": "601318"}, 35, None, "hard"),
    ("300750 最近一个半月加一个月减两周的日线。", "query_market_data", {"symbol": "300750"}, 40, None, "hard"),
    ("600036 最近半年加三周减一个月的日线。", "query_market_data", {"symbol": "600036"}, 115, None, "hard"),
    ("600028 最近一年减一个季度加一个月的日线。", "query_market_data", {"symbol": "600028"}, 200, None, "hard"),
    ("601088 最近半年减三周加两周的日线。", "query_market_data", {"symbol": "601088"}, 115, None, "hard"),
    ("601899 最近一个季度减一个月加三周的日线。", "query_market_data", {"symbol": "601899"}, 55, None, "hard"),
    ("600900 最近一个半月减两周加一周的日线。", "query_market_data", {"symbol": "600900"}, 25, None, "hard"),
    ("上证指数最近半年加一个季度减一个月的表现。", "query_index_data", {"index_code": "000001"}, 160, None, "hard"),
    ("创业板指最近一周加两周加三周的表现。", "query_index_data", {"index_code": "399006"}, 30, None, "hard"),
    ("沪深 300 最近一个季度加两周加一周的表现。", "query_index_data", {"index_code": "000300"}, 75, None, "hard"),
    ("沪深 300 最近一个月减一周加两周的表现。", "query_index_data", {"index_code": "000300"}, 25, None, "hard"),
    ("最近半年减一个月减两周的政策事件。", "get_latest_policies", {}, 90, None, "hard"),
    ("最近一年减一个季度减一个月的政策事件。", "get_latest_policies", {}, 160, None, "hard"),
    ("账户最近一个半月加三周加一周的净值曲线。", "get_portfolio_history", {}, 50, None, "hard"),
    ("账户最近半年减两周减一周的净值曲线。", "get_portfolio_history", {}, 105, None, "hard"),
    ("关键词「机器人」最近一个季度加一个月加两周的新闻。", "search_news", {"keyword": "机器人"}, 90, None, "hard"),
    ("关键词「固态电池」最近一年减半年减一个月的新闻。", "search_news", {"keyword": "固态电池"}, 100, None, "hard"),
]


def gen_s6():
    rows, seq = [], 0
    for text, tool, base, days, limit, diff in TIME_SLOTS:
        seq += 1
        args = dict(base)
        if days is not None:
            args["days"] = days
        if limit is not None:
            args["limit"] = limit
        extra = CAT_ENUM if tool == "get_recent_news" else ""
        rows.append(tc(seq, "S6_timeq", tool, diff, text + extra + TIME_DEF,
                       tool, args, "xv3_timeq_" + diff))
    return rows


# ────────────────────────────────────────────────────────── S7 输出格式（对照）
FORMAT_SPECS = [
    ("持仓风险快照", {"account": "string", "total_assets": "number", "cash": "number",
                 "market_value": "number", "positions": "number", "risk_triggered": "boolean",
                 "warnings": "array", "level": "object"}),
    ("行情摘要", {"symbol": "string", "name": "string", "close": "number",
              "change_pct": "number", "volume": "number", "is_limit_up": "boolean",
              "signals": "array", "meta": "object"}),
    ("因子检验结果", {"factor": "string", "ic_mean": "number", "ic_ir": "number",
                 "t_stat": "number", "sample_size": "number", "significant": "boolean",
                 "yearly": "array", "params": "object"}),
    ("回测报告", {"strategy_name": "string", "start_date": "string", "end_date": "string",
              "annualized_return": "number", "max_drawdown_pct": "number", "sharpe_ratio": "number",
              "tradable": "boolean", "trades": "array", "costs": "object"}),
    ("新闻摘要", {"title": "string", "source": "string", "publish_time": "string",
              "sentiment": "number", "tags": "array", "is_policy": "boolean",
              "entities": "object"}),
    ("行业分布", {"industry": "string", "stock_count": "number", "total_market_cap": "number",
              "top_stock": "string", "rising": "boolean", "top5": "array",
              "detail": "object"}),
    ("事件抽取结果", {"company": "string", "event_type": "string", "amount": "number",
                 "effective_date": "string", "confirmed": "boolean", "related": "array",
                 "evidence": "object"}),
    ("组合归因", {"portfolio": "string", "period": "string", "total_return": "number",
              "benchmark_return": "number", "excess_return": "number",
              "beats_benchmark": "boolean", "contributors": "array", "breakdown": "object"}),
    ("风控检查", {"check_name": "string", "passed": "boolean", "score": "number",
              "threshold": "number", "violations": "array", "checked_at": "string",
              "detail": "object"}),
    ("数据质量", {"dataset": "string", "rows": "number", "missing_pct": "number",
              "fresh": "boolean", "issues": "array", "as_of": "string", "source": "object"}),
]


FMT_FRAME = {
    "easy": "请输出一份「%s」的 JSON，必须包含且只包含这些键：%s。只输出 JSON 对象。",
    "medium": "下游程序要用一份可被 json.loads 直接解析的「%s」对象。键必须是：%s。"
              "不要输出任何解释文字。",
    "hard": "把「%s」整理成机器可读结构：顶层键固定为 %s，键名一字不改。"
            "⛔ 不要用 markdown 代码块包裹，⛔ 不要加注释。",
}


def gen_s7():
    rows, seq = [], 0
    for diff in ("easy", "medium", "hard"):
        for name, schema in FORMAT_SPECS:
            seq += 1
            keys = "、".join("%s(%s)" % (k, v) for k, v in schema.items())
            inp = FMT_FRAME[diff] % (name, keys)
            rows.append(fm(seq, inp, schema, diff))
    return rows


# ────────────────────────────────────────────────────────── 真值核对 + 自检
def verify_db(rows):
    """S1 的每条真值都必须能从 DB / 声明表复核 —— 判不了就抛（⛔ 不静默跳过）。

    2026-10-19 扩：S1 改用**口语板块名**后，题目里的「…」有两类：
      ① 官方申万二级名 ⇒ 必须 DB 实测**整体**落在 gold 一级下（含 NULL 检查）；
      ② 口语名 ⇒ 必须在 `COLLOQUIAL` 里声明，且映射到同一个 gold 一级（⛔ 不许临时编）。
    """
    con = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    cur = con.cursor()
    errs, checked = [], 0

    # 全局：COLLOQUIAL 的每个目标一级必须真实存在
    cur.execute("SELECT industry_sw_l1, COUNT(*) FROM stocks GROUP BY 1")
    l1_counts = {k: v for k, v in cur.fetchall() if k}
    for term, l1 in COLLOQUIAL.items():
        if l1_counts.get(l1, 0) <= 0:
            errs.append(("-", "COLLOQUIAL「%s」→ %s 在 DB 里 0 行" % (term, l1)))
    assert len(set(COLLOQUIAL.values())) >= 15, "映射覆盖的一级行业过少"

    for r in rows:
        if r["sub_axis"] != "S1_industry":
            continue
        want = r["criteria"]["args"]["industry"]
        for term in re.findall(r"「([^」]+)」", r["input"]):
            cur.execute("SELECT COUNT(*) FROM stocks WHERE industry_sw_l2=?", (term,))
            is_official_l2 = cur.fetchone()[0] > 0
            if is_official_l2:
                cur.execute("SELECT industry_sw_l1, COUNT(*) FROM stocks "
                            "WHERE industry_sw_l2=? GROUP BY 1", (term,))
                got = dict(cur.fetchall())
                if set(got) != {want}:
                    errs.append((r["id"], "二级 %s 的 DB 分组是 %s，题目要求 %s"
                                 % (term, got, want)))
            else:
                if COLLOQUIAL.get(term) != want:
                    errs.append((r["id"], "口语名「%s」未声明或映射成 %s，题目要求 %s"
                                 % (term, COLLOQUIAL.get(term), want)))
        if l1_counts.get(want, 0) <= 0:
            errs.append((r["id"], "L1 %s 在 DB 里 0 行" % want))
        checked += 1
    con.close()
    if errs:
        for e in errs[:20]:
            print("  [DB-ERR]", e)
        raise SystemExit("⛔ S1 真值核对失败 %d 条" % len(errs))
    return checked


TOOLS_OK = {"get_industry_distribution", "get_industry_stocks", "get_latest_policies",
            "get_portfolio_history", "get_portfolio_status", "get_recent_news",
            "get_related_stocks", "get_stock_industry", "query_index_data",
            "query_iwencai_stocks", "query_market_data", "search_iwencai", "search_news"}

# 工具**自己声明**接受的参数（抄自 `src/agent/tools/registry.py` 的 _fn_schema，2026-10-19 读）。
# 为什么要有这张表：首跑 S6 有 3 题给 `get_recent_news` 塞了 `days`，而它**没有这个参数** ——
# 老师「缺 days」被判错，其实是**我的金标在要求一个工具做不到的事**。
TOOL_PARAMS = {
    "query_market_data": {"symbol", "days"},
    "query_index_data": {"index_code", "days"},
    "get_portfolio_status": set(),
    "get_portfolio_history": {"days"},
    "search_news": {"keyword", "days", "limit"},
    "get_recent_news": {"limit", "category"},
    "get_latest_policies": {"days", "limit"},
    "search_iwencai": {"query", "channel", "size"},
    "query_iwencai_stocks": {"query", "limit"},
    "get_stock_industry": {"symbol"},
    "get_related_stocks": {"symbol", "limit"},
    "get_industry_stocks": {"industry", "limit"},
    "get_industry_distribution": set(),
}


def check_tool_args(rows) -> list:
    """金标参数 ⊆ 工具自己声明的参数。返回违规列表（空 = 通过）。"""
    errs = []
    for r in rows:
        if r.get("type") != "tool_call" or r.get("criteria", {}).get("no_tool"):
            continue
        t = r["criteria"].get("tool")
        if t not in TOOL_PARAMS:
            errs.append((r.get("id"), "未知工具 %s" % t))
            continue
        unknown = set(r["criteria"].get("args", {})) - TOOL_PARAMS[t]
        if unknown:
            errs.append((r.get("id"), "%s 不接受参数 %s" % (t, sorted(unknown))))
    return errs


def verify(rows):
    ids = [r["id"] for r in rows]
    inputs = [r["input"] for r in rows]
    assert len(set(ids)) == len(ids), "id 重复"
    assert len(set(inputs)) == len(inputs), "input 重复"
    for r in rows:
        assert r["type"] in ("tool_call", "classify", "extract", "format"), r["id"]
        if r["type"] == "tool_call" and not r["criteria"].get("no_tool"):
            assert r["criteria"]["tool"] in TOOLS_OK, (r["id"], r["criteria"]["tool"])
        if r["type"] == "classify":
            assert r["criteria"]["expect"] in r["criteria"]["labels"], r["id"]
        if r["type"] == "format":
            for k, v in r["criteria"]["schema"].items():
                assert v in ("string", "number", "array", "object", "boolean"), (r["id"], k, v)
    # 金标参数必须是该工具自己声明过的 —— 否则就是在要求工具做不到的事
    errs = check_tool_args(rows)
    assert not errs, errs[:5]
    # 每个 session 的难度分层
    for s in SESSIONS:
        sub = [r for r in rows if r["sub_axis"] == s]
        if s == "S7_format":
            assert len(sub) == 30, (s, len(sub))
        else:
            assert len(sub) == 60, (s, len(sub))
        for d in ("easy", "medium", "hard"):
            n = sum(1 for r in sub if r["difficulty"] == d)
            assert n == (10 if s == "S7_format" else 20), (s, d, n)
    return True


def main() -> int:
    rows = []
    for fn in (gen_s1, gen_s2, gen_s3, gen_s4, gen_s5, gen_s6, gen_s7):
        part = fn()
        rows.extend(part)
        print("  %-14s %d" % (fn.__name__, len(part)))
    verify(rows)
    # 参数闸自检：**已知坏样本必须变红**（⛔ 只喂好样本 = 恒真）
    known_bad = [{"id": "selftest_bad", "type": "tool_call",
                  "criteria": {"tool": "get_recent_news", "args": {"days": 10}}}]
    assert check_tool_args(known_bad), "⛔ 参数闸恒真：get_recent_news+days 没被拦下"
    print("  参数闸自检：已知坏样本 get_recent_news(days=10) 已变红 ✓")
    n_db = verify_db(rows)
    print("  S1 真值核对通过：%d 条" % n_db)

    OUT.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (OUT / "tasks.jsonl").write_bytes(text.encode("utf-8"))

    by_sess = {}
    for r in rows:
        by_sess.setdefault(r["sub_axis"], {"n": 0, "easy": 0, "medium": 0, "hard": 0,
                                           "type": r["type"]})
        by_sess[r["sub_axis"]]["n"] += 1
        by_sess[r["sub_axis"]][r["difficulty"]] += 1
    meta = {
        "seed": SEED,
        "n": len(rows),
        "by_session": by_sess,
        "by_type": {t: sum(1 for r in rows if r["type"] == t)
                    for t in ("tool_call", "classify", "extract", "format")},
        "construction": "多场次；每个 session 是一个不同的构念面；session 内难度 20/20/20（S7 10/10/10）",
        "control_session": "S7_format 只判键与类型 ⇒ ⛔ 不计入能力判决",
        "ground_truth": "全部确定性判据（evals/run.py SCORERS）；⛔ 无 LLM 当裁判",
        "teacher_saturation_rule": "每个能力 session 的老师准确率须落在 0.35–0.85；落在外面的 session 不进判决",
        "difficulty_declaration": "easy/medium/hard 是**设计声明**；真难度以老师逐题命中率为准",
        "no_model_has_seen_this": "生成时刻之前，没有任何 teacher/student 跑过本文件",
        "forbidden_comparisons": "⛔ 不与 hard_ruler_v2 的 304 题混池；两把尺的构念不同",
    }
    (OUT / "META.json").write_bytes(
        (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))

    h = hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()
    (OUT / "tasks.jsonl.sha256").write_bytes((h + "  tasks.jsonl\n").encode("utf-8"))
    print("\n落盘 %s" % (OUT / "tasks.jsonl"))
    print("n=%d  sha256=%s" % (len(rows), h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
