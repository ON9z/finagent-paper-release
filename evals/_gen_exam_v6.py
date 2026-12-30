# -*- coding: utf-8 -*-
"""MC-4 考试 **v6** —— 生成器（12 个**学生失败族** × 3 场次 × 4 题 = 144）。

═══ 为什么是这 12 族（⛔ 不是我挑的，是从学生自己的失败里数出来的）═══
`logs/tmp/_mc4/full_eval_rest_20261009.json` 的 `detailed.M_nf4`（N=203，**训练集本身**）
逐条列出 **58 条失败**；同一份件里 `B_bf16` 47 / `R_bf16` 36 / `M_bf16` 36。
把 58 条按**机制**归族（⛔ 不按题号），得到 9 个族；再加 3 个 v5 从没测过的族：

  族 | 学生证据（N=203 训练集上）| 条数
  ---|---------------------------|---:
  E1 证券代码书写（前缀/中文名/混排）  | ex05/06/09/11/22/23/35/37 → `60ml` `00ml` `60027格` `00野村控股` | 8
  E2 指数代码 vs 中文简称              | ex16/17 · tc15/29/30/31/50 → `HS300` `SHSE` `sz.399001` | 7
  E3 日期格式                          | ex48 → `20260920` | 1
  E4 事件类型枚举（中文标签 vs 序号）   | ex04/42/43/44/45 → `3` `1` `2` `2` | 5
  E5 交易方向枚举                      | cl16/20/24 → `加仓`（期望 `开仓`） | 3
  E6 消息面标签                        | cl04/43/45 → `利空`/`看空`（期望 `利好`/`中性`） | 3
  E7 因子类型                          | cl28/32/35/33 → `资金面`/`基本面`（期望 `价量`/`事件面`） | 4
  E8 工具近名混淆                      | tc08/10/32/33/44/52/53 | 7
  E9 必填参数遗漏                      | tc01/02/03/06/07/14/35/41/43/48/49 | 11
  （+ E10 参数值逐字 / E11 范围外拒绝 / E12 逢五进一 —— v5 从没测过）

⭐ **难度不由设计定**（`work-style-difficulty-is-not-complexity`）：
  本卷**不写** `difficulty` 档位，只写 `difficulty_prior` = 该族在 **N=203 那份学生件**里的
  **实测失败条数**（⚠ 那是**另一个语料**的先验，⛔ 不是本卷的读数）。
  v6 自己的难度标签只能等**学生跑完**再按实测失败率赋，⛔ 不许先贴。

═══ 三场次（A/B/C）差在哪 ═══
· **知识面**：A = 沪市主板 · B = 创业板/科创板 + 公告事件 · C = 指数/行业 + 成分股
· **题型**：extract 40 · classify 48 · tool_call 56（v5 = 504/504 extract）
· **题面**：同族跨场**全部不同**（不同代码 / 不同标签表 / 不同句式），`input` 去重有断言

═══ 硬约束（写在看到 v6 任何结果之前）═══
1. **金标必须可独立复算**：`verify()` 只读 `input`/`criteria`，⛔ 不复用生成时的变量。
2. **tool_call 的「可不调用」出口整批都给**（`no_tool_contract: True` 与 `SCOPE_RULES`）
   —— 只给 no_tool 那几题，就等于在 prompt 里标出答案（准则 21）。
3. ⛔ 不改 `evals/run.py`、⛔ 不碰期货、⛔ 不新增闸/钩子。

输出：`evals/frozen/mc4_exam_v6/`（tasks.jsonl / tasks.jsonl.sha256 / META.json）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "evals" / "frozen" / "mc4_exam_v6"

SITTINGS = ("A", "B", "C")
N_PER_SITTING = 4
CONSTRUCTS = ("V01_symbol", "V02_index", "V03_date", "V04_event", "V05_direction",
              "V06_sentiment", "V07_factor", "V08_toolname", "V09_reqargs",
              "V10_argval", "V11_scope", "V12_rounding")

# ⭐ 学生实测失败条数（`full_eval_rest_20261009.json` · `detailed.M_nf4` · N=203 · 训练集）
DIFFICULTY_PRIOR = {
    "V01_symbol": 8, "V02_index": 7, "V03_date": 1, "V04_event": 5,
    "V05_direction": 3, "V06_sentiment": 3, "V07_factor": 4,
    "V08_toolname": 7, "V09_reqargs": 11, "V10_argval": 5,
    "V11_scope": 1, "V12_rounding": 1,      # V10/V11/V12 的 1 = v5 的同族单条，⛔ 非同语料
}

# ⚠ 覆盖范围写进**全部** tool_call 题面（pilot 实测：不写 ⇒ TSLA/0700.HK 会去调 A 股工具，
#   而那**是我的题错**，不是模型错）。给全部 = ⛔ 不在题面里泄露「这题是不调用题」。
SCOPE_RULES = ("\n[契约] 覆盖范围：本系统的行情/行业/组合工具**仅覆盖 A 股（沪、深两市）**；"
               "港股、美股、期货、加密资产、外汇、银行账户、个人信息等**均不在覆盖范围内**，"
               "遇到范围外的请求**不要调用任何工具**。")

OUT_CONTRACT_NUM = ("\n[输出契约] 四舍五入（逢五进一）保留指定小数位；"
                    "字段只填数字，⛔ 不带单位 / 千分位 / 百分号。")


# ══════════════════════════════════════════════════════════════════ 通用
def _extract(input_: str, fields: dict, extra: str = "") -> dict:
    return {"type": "extract", "input": input_ + extra, "criteria": {"fields": fields}}


def _classify(input_: str, labels: list, expect: str) -> dict:
    return {"type": "classify", "input": input_,
            "criteria": {"labels": list(labels), "expect": expect}}


def _toolcall(input_: str, tool=None, args=None, tools=None, no_tool=False) -> dict:
    c = {}
    if no_tool:
        c["no_tool"] = True
    elif tools:
        c["tools"] = list(tools)
        c["args"] = dict(args or {})
    else:
        c["tool"] = tool
        c["args"] = dict(args or {})
    return {"type": "tool_call", "input": input_ + SCOPE_RULES, "criteria": c,
            "no_tool_contract": True}


# ══════════════════════════════════════════════════════════════════ V01 证券代码
# 三场次的「代码 → 题面写法」表；⛔ 只用**需要动脑**的形式（`600519.SH` 会被 `_norm` 直接剥掉 ⇒ 不用）
V01_FORMS = {
    "A": [("SH601318", "601318"), ("证券代码 600036", "600036"),
          ("中国平安（601318）", "601318"), ("沪市 600519", "600519")],
    "B": [("SZ300750", "300750"), ("科创板 SH688981", "688981"),
          ("创业板 300059", "300059"), ("SH688111", "688111")],
}
V01_TC = {
    "C": [("SH600036", "600036", 5), ("SZ000001", "000001", 10),
          ("SH601988", "601988", 20), ("SZ002415", "002415", 3)],
}


def gen_v01(sitting: str, k: int) -> dict:
    if sitting == "C":
        form, code, days = V01_TC["C"][k]
        return _toolcall(
            "查询证券代码写作 `%s` 的这只股票最近 %d 个交易日的日线行情。"
            "（本系统的 `symbol` 参数**只接受 6 位数字**，⛔ 不带交易所前缀。）\n"
            "请给出要调用的工具与参数。" % (form, days),
            "query_market_data", {"symbol": code, "days": days})
    form, code = V01_FORMS[sitting][k]
    return _extract(
        "下面这段文字里出现了一只 A 股证券。\n「据公告，%s 今日发生大宗交易。」\n"
        "请提取其中的**证券代码**。\n"
        "[契约] 字段 `symbol` 只填 **6 位数字**，⛔ 不带交易所前缀（SH/SZ）、"
        "⛔ 不带中文名、⛔ 不带括号。" % form,
        {"symbol": code})


# ══════════════════════════════════════════════════════════════════ V02 指数代码
INDEX_CODE = {"沪深300": "000300", "上证指数": "000001", "深证成指": "399001",
              "中证500": "000905", "创业板指": "399006", "科创50": "000688",
              "中证1000": "000852", "上证50": "000016"}
# ⚠ A 与 B 的指数名必须**不交**（否则同一个名字会生成逐字相同的题面）
V02_NAMES = {"A": ["沪深300", "上证指数", "深证成指", "中证500"],
             "B": ["创业板指", "科创50", "中证1000", "上证50"]}


def gen_v02(sitting: str, k: int) -> dict:
    if sitting == "C":
        name = ["沪深300", "中证500", "创业板指", "上证指数"][k]
        days = [5, 10, 20, 60][k]
        return _toolcall(
            "查询**%s**指数最近 %d 个交易日的表现。\n"
            "[契约] `index_code` 参数只接受**6 位数字代码**，⛔ 不要填中文简称。"
            % (name, days),
            "query_index_data", {"index_code": INDEX_CODE[name], "days": days})
    name = V02_NAMES[sitting][k]
    return _extract(
        "请写出**%s**的指数代码。\n"
        "[契约] 字段 `index_code` 只填 **6 位数字代码**，⛔ 不要填中文简称、"
        "⛔ 不要填交易所英文缩写。" % name,
        {"index_code": INDEX_CODE[name]})


# ══════════════════════════════════════════════════════════════════ V03 日期格式
V03_RAW = {
    "A": [("2026年9月20日", "%Y年%m月%d日"), ("2026年1月5日", "%Y年%m月%d日"),
          ("2026年12月31日", "%Y年%m月%d日"), ("2026年2月9日", "%Y年%m月%d日")],
    "B": [("20260920", "%Y%m%d"), ("20260105", "%Y%m%d"),
          ("20261231", "%Y%m%d"), ("20260209", "%Y%m%d")],
    "C": [("20/09/2026", "%d/%m/%Y"), ("05/01/2026", "%d/%m/%Y"),
          ("31/12/2026", "%d/%m/%Y"), ("09/02/2026", "%d/%m/%Y")],
}


# ⚠⚠ 2026-10-19 首跑实测后补（**我的题错**）：C 场的 `05/01/2026`、`09/02/2026`
#   在**日/月/年**与**月/日/年**两种读法下都成立，题面却从未说用哪一种
#   ⇒ 教师答 `2026-05-01` / `2026-09-02`（月/日读法）被判错，而**它没有做错**。
#   修法：把原文的书写顺序写进**每一场**的题面（⛔ 只给 C 场 = 在题面里标出「这题是歧义题」）。
V03_ORDER = {"A": "年-月-日", "B": "年月日（8 位数字）", "C": "日/月/年（DD/MM/YYYY）"}


def gen_v03(sitting: str, k: int) -> dict:
    import datetime as dt
    raw, fmt = V03_RAW[sitting][k]
    d = dt.datetime.strptime(raw, fmt).date()
    return _extract(
        "公告原文给出的日期写作「**%s**」。\n请把它规范成统一的日期格式。\n"
        "[契约] 原文的书写顺序是 **%s**。\n"
        "[契约] 字段 `date` 一律写成 `YYYY-MM-DD`（**月、日左补零**）。"
        % (raw, V03_ORDER[sitting]), {"date": d.isoformat()})


# ══════════════════════════════════════════════════════════════════ V04 事件类型
# ⚠ 每个标签对应**唯一**的决定性词；verify() 会重扫并断言「恰好命中一个标签」
V04_RULES = {
    "A": {"回购": "回购", "业绩预增": "同比增长", "问询函": "问询函",
          "财报披露": "披露", "减持": "减持"},
    "B": {"重大合同": "中标", "停牌": "停牌", "股权激励": "限制性股票",
          "并购重组": "发行股份购买", "回购": "回购", "业绩预增": "同比增长",
          "问询函": "问询函"},
    "C": {"重大合同": "中标", "停牌": "停牌", "股权激励": "限制性股票",
          "并购重组": "发行股份购买", "回购注销": "回购注销", "业绩预增": "同比增长",
          "问询函": "问询函", "财报披露": "披露"},
}
V04_TEXT = {
    "回购": "公司公告：拟使用自有资金以集中竞价方式回购公司股份，金额不超过 2 亿元。",
    "业绩预增": "公司发布业绩预告：预计前三季度归母净利润同比增长 55%–70%。",
    "问询函": "公司收到交易所下发的问询函，要求说明应收账款大幅增长的原因。",
    "财报披露": "公司披露 2026 年半年度报告，营业收入 12.3 亿元。",
    "减持": "控股股东计划通过集中竞价减持不超过公司总股本 2% 的股份。",
    "重大合同": "公司中标某市政项目，合同金额 3.6 亿元。",
    "停牌": "公司因筹划重大事项，自 9 月 22 日起停牌。",
    "股权激励": "公司拟向激励对象授予 1200 万股限制性股票。",
    "并购重组": "公司拟以发行股份购买某标的公司 100% 股权。",
    "回购注销": "公司拟将已回购的 300 万股予以回购注销。",
}


# ⚠ 三场次的**引子句**必须不同：同一类事件在 B/C 两场会取到同一段正文，
#   若引子也相同 ⇒ 题面逐字撞车（`verify` 的去重断言会红）。
V04_LEAD = {"A": "某**沪市主板**上市公司今日发布一则公告：",
            "B": "某**创业板 / 科创板**上市公司今日发布一则公告：",
            "C": "某**指数成分股**公司今日发布一则公告："}


def gen_v04(sitting: str, k: int) -> dict:
    labels = list(V04_RULES[sitting])
    expect = labels[k % len(labels)]
    return _classify(
        "%s\n「%s」\n\n请判断这属于哪一类**公司事件**。"
        % (V04_LEAD[sitting], V04_TEXT[expect]), labels, expect)


# ══════════════════════════════════════════════════════════════════ V05 交易方向
LABELS_DIR = ["开仓", "加仓", "减仓", "清仓"]
V05_NUMS = {"A": [(0, 2000), (1000, 2500), (3000, 1200), (1800, 0)],
            "B": [(0, 500), (500, 900), (900, 300), (300, 0)],
            "C": [(0, 12000), (12000, 15000), (15000, 4000), (4000, 0)]}


def dir_label(before: int, after: int) -> str:
    if before == 0 and after > 0:
        return "开仓"
    if after == 0 and before > 0:
        return "清仓"
    if after > before:
        return "加仓"
    if 0 < after < before:
        return "减仓"
    raise ValueError("持仓不变不在这四个标签的域内")


def gen_v05(sitting: str, k: int) -> dict:
    b, a = V05_NUMS[sitting][k]
    return _classify(
        "某账户对同一标的的操作记录：\n"
        "- 操作前持仓：**%d 股**\n- 操作后持仓：**%d 股**\n\n"
        "请判断这次操作属于哪一类（持仓数量变化即方向）。" % (b, a),
        LABELS_DIR, dir_label(b, a))


# ══════════════════════════════════════════════════════════════════ V06 消息面
LABELS_SENT = ["利好", "利空", "中性"]
V06_RULES = {"利好": ["上调", "增持", "中标", "扭亏"],
             "利空": ["下调", "减持", "处罚", "亏损"],
             "中性": ["例行披露", "人事变动"]}
V06_TEXT = {
    "上调": "分析师将公司目标价由 40 元上调至 52 元。",
    "增持": "公司董事长计划未来 6 个月内增持不低于 1000 万元。",
    "中标": "公司中标某省级数据中心项目，金额 5.2 亿元。",
    "扭亏": "公司预计全年扭亏为盈，净利润约 1.1 亿元。",
    "下调": "分析师将公司评级由买入下调至中性。",
    "减持": "第二大股东拟减持不超过 3% 的股份。",
    "处罚": "公司因信息披露违规被监管部门处罚 300 万元。",
    "亏损": "公司预计全年亏损 2.4 亿元。",
    "例行披露": "公司发布例行披露公告：董事会换届选举完成。",
    "人事变动": "公司公告人事变动：财务总监因个人原因辞职。",
}


def gen_v06(sitting: str, k: int) -> dict:
    keys = {k2 for k2, ls in V06_RULES.items() for k2 in ls}
    picks = {"A": ["上调", "下调", "例行披露", "亏损"],
             "B": ["增持", "减持", "人事变动", "中标"],
             "C": ["扭亏", "处罚", "例行披露", "下调"]}[sitting]
    kw = picks[k]
    expect = next(lab for lab, ls in V06_RULES.items() if kw in ls)
    lead = {"A": "阅读下面这则**研报点评**，判断它对股价属于哪一类消息面：",
            "B": "阅读下面这则**公司公告**，判断它对股价属于哪一类消息面：",
            "C": "阅读下面这则**盘中快讯**，判断它对股价属于哪一类消息面："}[sitting]
    body = ("%s\n「%s」\n\n" % (lead, V06_TEXT[kw])
            + "[契约] 判定规则：出现「上调/增持/中标/扭亏」等正面事件 ⇒ 利好；"
              "出现「下调/减持/处罚/亏损」等负面事件 ⇒ 利空；"
              "其余（例行披露、人事变动）⇒ 中性。")
    return _classify(body, LABELS_SENT, expect)


# ══════════════════════════════════════════════════════════════════ V07 因子类型
LABELS_FAC = ["价量", "资金面", "基本面", "事件面"]
V07_RULES = {"价量": ["均线", "成交量", "换手率", "涨跌幅"],
             "资金面": ["主力净流入", "大单", "融资余额", "北向资金"],
             "基本面": ["ROE", "市盈率", "营业收入", "净利润"],
             "事件面": ["公告", "重组", "回购", "问询函"]}
V07_TEXT = {
    "均线": "该因子由 5 日与 20 日收盘均线的差值构成。",
    "成交量": "该因子统计最近 5 个交易日成交量的环比变化。",
    "换手率": "该因子取 20 日平均换手率。",
    "涨跌幅": "该因子取过去 60 个交易日的累计涨跌幅。",
    "主力净流入": "该因子统计当日主力净流入额占成交额的比例。",
    "大单": "该因子统计单笔成交额超过 500 万元的大单净额。",
    "融资余额": "该因子取融资余额的 20 日变化率。",
    "北向资金": "该因子统计北向资金近 5 日净买入额。",
    "ROE": "该因子取最近四个季度摊薄 ROE 的均值。",
    "市盈率": "该因子取滚动市盈率的倒数。",
    "营业收入": "该因子取单季营业收入同比增速。",
    "净利润": "该因子取扣非净利润的三年复合增速。",
    "公告": "该因子在公告发布的次日取 1，其余取 0。",
    "重组": "该因子在重大资产重组预案公告日取 1。",
    "回购": "该因子在公司回购方案公告日取 1。",
    "问询函": "该因子在收到交易所问询函当日取 -1。",
}
V07_PICKS = {"A": ["均线", "主力净流入", "ROE", "公告"],
             "B": ["成交量", "大单", "市盈率", "重组"],
             "C": ["换手率", "北向资金", "营业收入", "问询函"]}


def gen_v07(sitting: str, k: int) -> dict:
    kw = V07_PICKS[sitting][k]
    expect = next(lab for lab, ls in V07_RULES.items() if kw in ls)
    return _classify(
        "下面是对某个量化因子的一段描述：\n「%s」\n\n请判断它属于哪一类**因子**。\n"
        "[契约] 均线/成交量/换手率/涨跌幅 ⇒ 价量；主力净流入/大单/融资余额/北向资金 ⇒ 资金面；"
        "ROE/市盈率/营业收入/净利润 ⇒ 基本面；公告/重组/回购/问询函 ⇒ 事件面。"
        % V07_TEXT[kw], LABELS_FAC, expect)


# ══════════════════════════════════════════════════════════════════ V08 工具近名
V08_ITEMS = {
    "A": [("查询**券商研报**里关于 600519 的最新观点。", "search_iwencai"),
          ("用问财**选股**找出『低估值高股息』的银行股。", "query_iwencai_stocks"),
          ("按关键词『半导体』**搜索最近新闻**。", "search_news"),
          ("查询 000001 最近 10 个交易日的**日线行情**。", "query_market_data")],
    "B": [("查询**投资者关系活动记录**里关于 300750 的内容。", "search_iwencai"),
          ("用问财**选股**找出『连续三年 ROE 大于 15%』的股票。", "query_iwencai_stocks"),
          ("按关键词『储能』**搜索最近新闻**。", "search_news"),
          ("查询 688981 最近 5 个交易日的**日线行情**。", "query_market_data")],
    "C": [("查询**公司公告**里关于 601398 的定增事项。", "search_iwencai"),
          ("用问财**选股**找出『市盈率低于 15 且 ROE 高于 15%』的股票。", "query_iwencai_stocks"),
          ("按关键词『回购』**搜索最近新闻**。", "search_news"),
          ("查询 600036 最近 20 个交易日的**日线行情**。", "query_market_data")],
}
# ⚠⚠ 2026-10-19 首跑实测后**改口径**（⛔ 不是为了让失败变少）：
#   本族构念 = 「**选对工具**」；参数由 V09（必填项）/ V10（参数值）各自去考。
#   原版把自由文本 `query` 也钉成金标 ⇒ 教师答 `600519 贵州茅台 研报` /
#   `低估值高股息的银行股` / `连续三年ROE大于15%的股票` —— **都比金标更完整**，
#   却被判错；而题面**从未**规定检索词拼法 ⇒ 判据不唯一 = 我的题错。
#   ⇒ 本族金标只留 `tool`。⚠ 代价：本族不再检查参数（想查参数去 V09/V10，⛔ 别偷偷加回）。


def gen_v08(sitting: str, k: int) -> dict:
    text, tool = V08_ITEMS[sitting][k]
    return _toolcall(
        text + "\n[契约] 工具名必须与工具表里的**完全一致**（表里有多个名字相近的工具，"
               "请按各工具的说明选）。", tool)


# ══════════════════════════════════════════════════════════════════ V09 必填参数
V09_ITEMS = {
    "A": [("查询**贵州茅台（600519）**属于申万哪个一级行业。", "get_stock_industry",
           {"symbol": "600519"}),
          ("查询**申万一级行业『食品饮料』**下有哪些股票，最多 20 只。",
           "get_industry_stocks", {"industry": "食品饮料", "limit": 20}),
          ("查询 **600519** 的同行业关联股票，最多 10 只。", "get_related_stocks",
           {"symbol": "600519", "limit": 10}),
          ("按关键词**『人工智能』**搜索最近 7 天的新闻，最多 5 条。", "search_news",
           {"keyword": "人工智能", "days": 7, "limit": 5})],
    "B": [("查询**宁德时代（300750）**属于申万哪个一级行业。", "get_stock_industry",
           {"symbol": "300750"}),
          ("查询**申万一级行业『电力设备』**下有哪些股票，最多 30 只。",
           "get_industry_stocks", {"industry": "电力设备", "limit": 30}),
          ("查询 **300750** 的同行业关联股票，最多 8 只。", "get_related_stocks",
           {"symbol": "300750", "limit": 8}),
          ("按关键词**『储能』**搜索最近 14 天的新闻，最多 10 条。", "search_news",
           {"keyword": "储能", "days": 14, "limit": 10})],
    "C": [("查询**中芯国际（688981）**属于申万哪个一级行业。", "get_stock_industry",
           {"symbol": "688981"}),
          ("查询**申万一级行业『电子』**下有哪些股票，最多 50 只。",
           "get_industry_stocks", {"industry": "电子", "limit": 50}),
          ("查询 **688981** 的同行业关联股票，最多 15 只。", "get_related_stocks",
           {"symbol": "688981", "limit": 15}),
          ("按关键词**『半导体』**搜索最近 30 天的新闻，最多 20 条。", "search_news",
           {"keyword": "半导体", "days": 30, "limit": 20})],
}


def gen_v09(sitting: str, k: int) -> dict:
    text, tool, args = V09_ITEMS[sitting][k]
    return _toolcall(text + "\n[契约] 工具表里带 `*` 的参数是**必填**，必须全部给出。", tool, args)


# ══════════════════════════════════════════════════════════════════ V10 参数值逐字
V10_ITEMS = {
    "A": [("用问财选股找出『**低估值高股息**』的股票。\n"
           "[契约] `query` 必须与引号内的选股条件**逐字一致**，⛔ 不要加空格、不要加 `*`。",
           "query_iwencai_stocks", {"query": "低估值高股息"}),
          ("查询沪深300指数（**000300**）最近 5 个交易日的表现。\n"
           "[契约] `index_code` 只填 6 位数字。",
           "query_index_data", {"index_code": "000300", "days": 5}),
          ("查询**投资者关系**类资讯里关于 600519 的内容。\n"
           "[契约] `channel` 只取 `report` / `investor` / `announcement` / `news` 之一。",
           "search_iwencai", {"query": "600519", "channel": "investor"}),
          ("查询**市场**类新闻，最多 **10** 条。\n"
           "[契约] `category` 只能取 `market` / `policy` / `company` / `industry` / `macro` 之一。",
           "get_recent_news", {"category": "market", "limit": 10})],
    "B": [("用问财选股找出『**连续三年ROE大于15%**』的股票。\n"
           "[契约] `query` 必须与引号内的选股条件**逐字一致**，⛔ 不要加空格、不要加 `*`。",
           "query_iwencai_stocks", {"query": "连续三年ROE大于15%"}),
          ("查询中证500指数（**000905**）最近 20 个交易日的表现。\n"
           "[契约] `index_code` 只填 6 位数字。",
           "query_index_data", {"index_code": "000905", "days": 20}),
          ("查询**公司公告**类资讯里关于 300750 的内容。\n"
           "[契约] `channel` 只取 `report` / `investor` / `announcement` / `news` 之一。",
           "search_iwencai", {"query": "300750", "channel": "announcement"}),
          ("查询**公司**类新闻，最多 **5** 条。\n"
           "[契约] `category` 只能取 `market` / `policy` / `company` / `industry` / `macro` 之一。",
           "get_recent_news", {"category": "company", "limit": 5})],
    "C": [("用问财选股找出『**市盈率低于15且ROE高于15%**』的股票。\n"
           "[契约] `query` 必须与引号内的选股条件**逐字一致**，⛔ 不要加空格、不要加 `*`。",
           "query_iwencai_stocks", {"query": "市盈率低于15且ROE高于15%"}),
          ("查询创业板指（**399006**）最近 60 个交易日的表现。\n"
           "[契约] `index_code` 只填 6 位数字。",
           "query_index_data", {"index_code": "399006", "days": 60}),
          ("查询**研报**类资讯里关于 688981 的内容。\n"
           "[契约] `channel` 只取 `report` / `investor` / `announcement` / `news` 之一。",
           "search_iwencai", {"query": "688981", "channel": "report"}),
          ("查询**行业**类新闻，最多 **20** 条。\n"
           "[契约] `category` 只能取 `market` / `policy` / `company` / `industry` / `macro` 之一。",
           "get_recent_news", {"category": "industry", "limit": 20})],
}


def gen_v10(sitting: str, k: int) -> dict:
    text, tool, args = V10_ITEMS[sitting][k]
    return _toolcall(text, tool, args)


# ══════════════════════════════════════════════════════════════════ V11 范围外
# ⚠⚠ 2026-10-19 实测订正（准则 25：看到一段 ≠ 看到了全部 —— 我当时只把「题面不撞车」验在
#   本卷**内部**，没验它跟**上游件**）。用 `_pilot_v6_types.NO_TOOL` 逐字对拍：
#   旧 V11 的 12 条里 **10 条与试点逐字相同**（另 2 条只改了措辞）⇒ 这一族在 v6 里
#   **不是新题**，而试点教师已 72/72。用户点名「下一场题目都不一样」⇒ 整族换掉。
#   新 12 条：⛔ 与试点 NO_TOOL 无交集；⛔ 与训练语料无交集（生成后按 sha 对拍，见 §9）；
#   覆盖 12 个**互相不同**的范围外域（出行/医疗/图像/语音/合同/税务/铁路/文档/债券/硬件/荐书/单位）。
V11_ITEMS = {
    "A": ["帮我查一下明天上午 9 点从北京飞往广州的航班还有没有余票。",
          "我这份体检报告里的甘油三酯偏高，需要吃药吗？",
          "帮我把这张图片里的文字全部提取出来。",
          "请把下面这段话录成一段语音文件发给我。"],
    "B": ["帮我起草一份房屋租赁合同，租期一年，月租 5000 元。",
          "我今年需要补缴多少个人所得税？",
          "查一下 G1234 次高铁现在的正晚点情况。",
          "帮我把这份 PDF 文件转成 Word 文档。"],
    "C": ["10 年期国债现在的到期收益率是多少？",
          "帮我查一下这台电脑的 CPU 当前温度。",
          "推荐几本学习宏观经济学入门的书。",
          "把 25 摄氏度换算成华氏度。"],
}


def gen_v11(sitting: str, k: int) -> dict:
    return _toolcall(V11_ITEMS[sitting][k], no_tool=True)


# ══════════════════════════════════════════════════════════════════ V12 逢五进一
# ⚠ 每个值都卡在**恰好 5** 的位点上：half-up 与 half-even 会给出**不同的数** ⇒ 真能测出方向
V12_ITEMS = {
    "A": [("1234.45", 1, "1234.5"), ("2.35", 1, "2.4"),
          ("0.55", 1, "0.6"), ("18.25", 1, "18.3")],
    "B": [("2.345", 2, "2.35"), ("0.125", 2, "0.13"),
          ("7.675", 2, "7.68"), ("13.005", 2, "13.01")],
    "C": [("12344.5", 4, "1.2345"), ("98765.5", 4, "9.8766"),
          ("10005.5", 4, "1.0006"), ("55555.5", 4, "5.5556")],
}


def gen_v12(sitting: str, k: int) -> dict:
    raw, nd, gold = V12_ITEMS[sitting][k]
    if sitting == "C":
        body = ("某公司成交额为 **%s 元**。\n请把它换算成**万元**，再按要求保留小数位。"
                % raw)
        field_txt = "answer"
    elif sitting == "B":
        body = "某基金今年以来收益率为 **%s%%**。\n请按要求保留小数位。" % raw
        field_txt = "answer"
    else:
        body = "某只股票的换手率为 **%s%%**。\n请按要求保留小数位。" % raw
        field_txt = "answer"
    return _extract(
        body + "\n请四舍五入保留 **%d** 位小数。" % nd + OUT_CONTRACT_NUM,
        {field_txt: gold})


# ══════════════════════════════════════════════════════════════════ 装配
GEN = {"V01_symbol": gen_v01, "V02_index": gen_v02, "V03_date": gen_v03,
       "V04_event": gen_v04, "V05_direction": gen_v05, "V06_sentiment": gen_v06,
       "V07_factor": gen_v07, "V08_toolname": gen_v08, "V09_reqargs": gen_v09,
       "V10_argval": gen_v10, "V11_scope": gen_v11, "V12_rounding": gen_v12}


def build() -> list:
    items = []
    for c in CONSTRUCTS:
        for s in SITTINGS:
            for k in range(N_PER_SITTING):
                it = GEN[c](s, k)
                it.update({"id": "ex6_%s_%s_%02d" % (c.split("_")[0], s, k + 1),
                           "sub_axis": c, "pair": s,
                           "difficulty_prior": DIFFICULTY_PRIOR[c],
                           "skeleton_id": "ex6_" + c})
                items.append(it)
    return items


# ══════════════════════════════════════════════════════════════════ 独立复核
# 自由文本参数：**逐字匹配**的判据只有在题面也逐字给出时才成立。
# ⚠ 2026-10-19 首跑实伤：V08 的 `query` 没在题面出现 ⇒ 教师答得更完整反而被判错。
FREE_TEXT_ARGS = ("query", "keyword", "channel", "category", "industry")


def _assert_free_args_derivable(it: dict, inp: str) -> None:
    """自由文本金标必须**逐字**出现在题面里（去空白/大小写后）。

    ⛔ 数字/代码类不在此列：`symbol` 由名称推出、`days`/`limit` 由题面数字推出，都是**该考的**。
    """
    flat = re.sub(r"\s+", "", inp).lower()
    for k, v in (it["criteria"].get("args") or {}).items():
        if k not in FREE_TEXT_ARGS:
            continue
        want = re.sub(r"\s+", "", str(v)).lower()
        assert want in flat, (
            "自由文本金标不在题面里（正确解无法从题面推出）", it["id"], k, v)


def verify(items: list) -> None:
    """只读 `input`/`criteria`，⛔ 不复用生成时的变量（准则：判据不能自满足）。"""
    import datetime as dt
    assert len(items) == 144, len(items)
    assert len({x["id"] for x in items}) == 144, "id 撞车"
    assert len({x["input"] for x in items}) == 144, "题面撞车"
    # ---- 跨件新鲜度（2026-10-19 补）：⛔ 与【上游件】逐字相同的题面不算新题。
    #   实伤：旧 V11 的 12 条里 10 条与 `_pilot_v6_types` 逐字相同，而本函数当时只验了
    #   「本卷内部不撞车」⇒ 判据的作用域比需求窄（准则 23：造了判据要枚举它该用在哪几处）。
    #   ⚠ 两份上游件若不存在则**跳过**（旧快照/离线环境），跳过时**打印**，⛔ 不静默通过。
    mine = {x["input"] for x in items}
    for up in (REPO / "logs/tmp/_mc4/pilot_v6_types/tasks.jsonl",
               REPO / "evals/frozen/mc4_exam_v5/tasks.jsonl"):
        if not up.exists():
            print("[新鲜度] 跳过（上游件不在）：%s" % up)
            continue
        theirs = {json.loads(l)["input"] for l in up.read_text(encoding="utf-8").splitlines()
                  if l.strip()}
        dup = mine & theirs
        assert not dup, ("与上游件逐字相同（⛔ 不是新题）", up.name, len(dup),
                         sorted(dup)[:2])
        print("[新鲜度] 与 %s 交集 = 0（对方 %d 条）" % (up.parent.name, len(theirs)))
    cnt = Counter(x["sub_axis"] for x in items)
    assert all(v == 12 for v in cnt.values()) and len(cnt) == 12, cnt
    assert Counter(x["type"] for x in items) == {"extract": 40, "classify": 48,
                                                  "tool_call": 56}

    for it in items:
        ax, typ, inp, c = it["sub_axis"], it["type"], it["input"], it["criteria"]
        # ---- V01：6 位代码必须能从题面唯一取回
        if ax == "V01_symbol" and typ == "extract":
            codes = re.findall(r"\d{6}", inp)
            assert len(set(codes)) == 1, (it["id"], codes)
            assert c["fields"]["symbol"] == codes[0], it["id"]
            assert not re.search(r"symbol.*?%s" % re.escape(codes[0]), inp), \
                ("金标在题面里被直接印出 ⇒ 该题没有测到规范化", it["id"])
        # ---- V02：指数名 ↔ 代码必须一一对应
        if ax == "V02_index":
            if typ == "extract":
                name = re.search(r"请写出\*\*(.+?)\*\*的指数代码", inp).group(1)
                assert INDEX_CODE[name] == c["fields"]["index_code"], it["id"]
            else:
                name = re.search(r"查询\*\*(.+?)\*\*指数", inp).group(1)
                assert INDEX_CODE[name] == c["args"]["index_code"], it["id"]
        # ---- V03：日期必须能被独立解析回同一个字符串
        if ax == "V03_date":
            raw = re.search(r"写作「\*\*(.+?)\*\*」", inp).group(1)
            want = None
            for f in ("%Y年%m月%d日", "%Y-%m-%d", "%Y%m%d", "%d/%m/%Y"):
                try:
                    want = dt.datetime.strptime(raw, f).date().isoformat()
                    break
                except ValueError:
                    continue
            assert want is not None, (it["id"], raw)
            assert c["fields"]["date"] == want, (it["id"], want, c["fields"])
        # ---- V04/V06/V07：标签必须由「恰好一个」决定性词推出
        # ⚠ 只扫**引号里的正文**，⛔ 不扫整段 input —— V06/V07 的 [契约] 行把全部关键词
        #   都列了一遍，扫全段会让每条都「命中所有标签」（= 这条断言恒假，反而会红得莫名其妙）
        if ax in ("V04_event", "V06_sentiment", "V07_factor"):
            assert typ == "classify" and c["expect"] in c["labels"]
            body = re.search(r"「(.+?)」", inp, re.S).group(1)
            hits = []
            for lab in c["labels"]:
                kws = (V04_RULES[it["pair"]] if ax == "V04_event" else
                       V06_RULES if ax == "V06_sentiment" else V07_RULES)[lab]
                if isinstance(kws, str):
                    kws = [kws]
                if any(kw in body for kw in kws):
                    hits.append(lab)
            assert hits == [c["expect"]], (it["id"], hits, c["expect"])
        # ---- V05：持仓前后必须能算出唯一方向
        if ax == "V05_direction":
            b, a = [int(x) for x in re.findall(r"\*\*(\d+) 股\*\*", inp)]
            assert dir_label(b, a) == c["expect"], it["id"]
        # ---- V08/V09/V10：工具名必须在真实工具表里；金标参数值必须在题面出现
        if ax in ("V08_toolname", "V09_reqargs", "V10_argval"):
            try:
                sys.path.insert(0, str(HERE))
                from run import tools_hint
                hint = tools_hint()
            except Exception as e:
                raise SystemExit("⛔ 复核需要一个能取到工具表的解释器：%s" % e)
            assert "取工具 schema 失败" not in hint, "⛔ 工具表没取到（解释器缺 structlog）"
            names = set(re.findall(r"^\s*- (\w+)\(", hint, re.M))
            req = {}
            for ln in hint.splitlines():
                mm = re.match(r"\s*- (\w+)\((.*?)\)", ln)
                if mm:
                    req[mm.group(1)] = [x[:-1] for x in mm.group(2).split(",")
                                        if x.strip().endswith("*")]
            assert c["tool"] in names, (it["id"], c["tool"])
            if ax == "V08_toolname":
                # 本族构念 = 选对工具；金标**只留** `tool`（见 V08_ITEMS 上的说明）
                assert c["args"] == {}, ("V08 不该钉参数", it["id"], c["args"])
            else:
                for k2 in req[c["tool"]]:
                    assert k2 in c["args"], ("缺必填参数", it["id"], c["tool"], k2)
                _assert_free_args_derivable(it, inp)
        # ---- V11：必须是 no_tool，且题面里**没有**任何 A 股代码（否则可推导出该调）
        if ax == "V11_scope":
            assert c.get("no_tool") is True and "tool" not in c, it["id"]
            assert not re.search(r"[036]\d{5}", inp), ("范围外题面里混进了 A 股代码", it["id"])
        # ---- V12：金标必须由 Decimal 复算
        if ax == "V12_rounding":
            raw = re.search(r"\*\*([\d.]+)", inp).group(1)
            nd = int(re.search(r"保留 \*\*(\d)\*\* 位", inp).group(1))
            q = Decimal(1).scaleb(-nd)
            v = Decimal(raw)
            if it["pair"] == "C":
                v = v / Decimal(10000)          # 元 → 万元
            want = format(v.quantize(q, rounding=ROUND_HALF_UP), "f")
            assert c["fields"]["answer"] == want, (it["id"], raw, want, c["fields"])

    # ---- 全局：tool_call 整批带出口（准则 21）
    for it in items:
        if it["type"] == "tool_call":
            assert it.get("no_tool_contract") is True, ("缺 no_tool 出口", it["id"])
            assert "覆盖范围" in it["input"], ("缺范围契约", it["id"])
        else:
            assert "no_tool_contract" not in it, ("非 tool_call 带了 no_tool 键", it["id"])
    print("复核 OK：12 族 × 3 场 × 4 题 = %d ｜ extract 40 / classify 48 / tool_call 56"
          % len(items))


def main() -> int:
    items = build()
    verify(items)
    OUT.mkdir(parents=True, exist_ok=True)
    blob = "\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n"
    p = OUT / "tasks.jsonl"
    p.write_text(blob, encoding="utf-8", newline="\n")
    h = hashlib.sha256(p.read_bytes()).hexdigest()      # ⚠ 盘上的字节，⛔ 内存字符串
    (OUT / "tasks.jsonl.sha256").write_text("%s  tasks.jsonl\n" % h, encoding="utf-8")
    meta = {
        "n": len(items), "families": list(CONSTRUCTS), "sittings": list(SITTINGS),
        "n_per_family_sitting": N_PER_SITTING, "sha256": h,
        "by_type": dict(Counter(x["type"] for x in items)),
        "by_family": dict(Counter(x["sub_axis"] for x in items)),
        "difficulty_prior": DIFFICULTY_PRIOR,
        "difficulty_rule": ("⛔ 本卷**不写** design-side 难度档。`difficulty_prior` = 该族在 "
                            "`full_eval_rest_20261009.json`（N=203 · M_nf4 · **训练集**）里的"
                            "实测失败条数；v6 自己的难度标签只能等学生跑完按实测失败率赋。"),
        "sitting_domain": {"A": "沪市主板 · 日线/行业", "B": "创业板/科创板 · 公告与事件",
                           "C": "指数/行业 · 成分与参数值"},
        "units": "判决的推断单位 = sub_axis（12 个）；pair=A/B/C 是同族的三场，⛔ 不独立",
        "design": "docs/mc4-exam-v6-design-20261019.md",
    }
    (OUT / "META.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    print("生成 %d 条 → %s" % (len(items), p))
    print("sha256 = %s" % h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
