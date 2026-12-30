# -*- coding: utf-8 -*-
"""生成【冻结工具契约评测集 v1】—— 判据确定性 · 纯离线 · 可复跑 · 喂靶自证。

存在理由（2026-10-08，MC-4 落地 A）：
  MC-4 的裁决链要求一把**冻结的、可区分的**尺，才能说「训前训后有没有变」。
  仓库现有的 `evals/tasks.jsonl` 只有 **32** 题，而 32 题上的重跑噪声 ±1~2
  ⇒ **训前训后不可区分**（顾问 10-06 逐字判据）。本文件造 N≥200 的同判据尺。

⛔ 为什么**另开**一份而**不是**往 `tasks.jsonl` 里加：
  原 32 题是历史上「本地 24/32 vs 云 31/32」这两个数的**锚**。
  改它 ⇒ 那两个数再也没法复现、也没法比 —— 而本项要回答的正是「训前 vs 训后」。
  ⭐ 且 `evals/run.py` 本来就支持 `--tasks <路径>` ⇒ **零侵入**。

⭐ 判据来源：**全部照抄** `evals/run.py` 的 `_score_*`（⛔ 本文件不另立判据）。
⭐ 自证：本文件**直接 import** 那四个打分函数，对每一条断言
  (a) 已知好答案 → 绿；(b) 已知坏答案 → **红**。
  ⚠ 用**同一个函数**判，⛔ 不是我另写一份「预测它们相等」（准则 32）。

⛔ 纯离线：不联网、不连生产库、不执行 DDL。只读源文件 + 写本仓的 evals/ 目录。
"""
from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "frozen" / "tool_contract_v1"
ORIG_TASKS = HERE / "tasks.jsonl"

sys.path.insert(0, str(ROOT))
from evals.run import (_score_classify, _score_extract, _score_format,  # noqa: E402
                       _score_tool_call, build_prompt, load_tasks)

# ────────────────────────────────────────────────────────────── tool_call（53）
# 格式：(输入, criteria)。⚠ 引号内文字 = 期望原文，⛔ 不许我替模型改写。
TC = [
    ("查询 600519 最近的日线行情。", {"tool": "query_market_data", "args": {"symbol": "600519"}}),
    ("600036 最近 30 个交易日的 K 线。", {"tool": "query_market_data", "args": {"symbol": "600036", "days": 30}}),
    ("000858 的日线，回看 10 个交易日。", {"tool": "query_market_data", "args": {"symbol": "000858", "days": 10}}),
    ("002415 属于哪个申万一级行业？", {"tool": "get_stock_industry", "args": {"symbol": "002415"}}),
    ("300750 是哪个行业的？", {"tool": "get_stock_industry", "args": {"symbol": "300750"}}),
    ("搜一下『固态电池』相关的新闻。", {"tool": "search_news", "args": {"keyword": "固态电池"}}),
    ("搜『光伏 产能过剩』的近 3 天新闻。", {"tool": "search_news", "args": {"keyword": "光伏 产能过剩", "days": 3}}),
    ("问财搜一下『算力租赁』。", {"tool": "search_iwencai", "args": {"query": "算力租赁"}}),
    ("用问财查『低估值高股息银行股』。", {"tool": "query_iwencai_stocks", "args": {"query": "低估值高股息银行股"}}),
    ("自然语言选股：『连续三个涨停』的股票。", {"tool": "query_iwencai_stocks", "args": {"query": "连续三个涨停"}}),
    ("列出申万一级行业『电力设备』下面的所有股票。", {"tool": "get_industry_stocks", "args": {"industry": "电力设备"}}),
    ("『银行』行业有哪些成分股？", {"tool": "get_industry_stocks", "args": {"industry": "银行"}}),
    ("600519 有哪些同行业的关联股票？", {"tool": "get_related_stocks", "args": {"symbol": "600519"}}),
    ("跟 000001 同行业的股票列一下。", {"tool": "get_related_stocks", "args": {"symbol": "000001"}}),
    ("沪深300 指数最近的走势。", {"tool": "query_index_data", "args": {"index_code": "000300"}}),
    ("把最近的市场新闻拉出来，不需要关键词。", {"tool": "get_recent_news"}),
    ("把最近的政策类新闻拉出来。", {"tool": "get_recent_news", "args": {"category": "policy"}}),
    ("只看最近的公司类新闻。", {"tool": "get_recent_news", "args": {"category": "company"}}),
    ("最近宏观类的新闻。", {"tool": "get_recent_news", "args": {"category": "macro"}}),
    ("最近的行业新闻，最多 5 条。", {"tool": "get_recent_news", "args": {"limit": 5}}),
    ("最近 15 天有哪些央行/证监会的政策？", {"tool": "get_latest_policies", "args": {"days": 15}}),
    ("把最新的政策事件列出来，最多 3 条。", {"tool": "get_latest_policies", "args": {"limit": 3}}),
    ("我现在的持仓和收益怎么样？", {"tool": "get_portfolio_status"}),
    ("看看我的账户净值曲线，最近 60 天。", {"tool": "get_portfolio_history", "args": {"days": 60}}),
    ("拉一下我的历史净值，回看 7 天。", {"tool": "get_portfolio_history", "args": {"days": 7}}),
    ("全市场各申万一级行业的股票数量分布。", {"tool": "get_industry_distribution"}),
    ("看一下各行业分别有多少只股票。", {"tool": "get_industry_distribution"}),
    ("000001 最近 5 天的行情。", {"tool": "query_market_data", "args": {"symbol": "000001", "days": 5}}),
    # ⭐ 同数字、异品种：`000001` 既是上证指数、也是平安银行 ⇒ 必须由**语义**选工具，⛔ 不能靠代码。
    ("上证指数现在多少点？", {"tool": "query_index_data", "args": {"index_code": "000001"}}),
    ("深证成指最近 10 个交易日。", {"tool": "query_index_data", "args": {"index_code": "399001", "days": 10}}),
    ("创业板指最近的走势。", {"tool": "query_index_data", "args": {"index_code": "399006"}}),
    ("查一下『半导体设备 国产替代』的研报。",
     {"tool": "search_iwencai", "args": {"query": "半导体设备 国产替代", "channel": "report"}}),
    ("问财里搜公告：『回购』。", {"tool": "search_iwencai", "args": {"query": "回购", "channel": "announcement"}}),
    ("搜投资者关系里的『分红』。", {"tool": "search_iwencai", "args": {"query": "分红", "channel": "investor"}}),
    ("600519 关联的股票有哪些，最多 5 只。", {"tool": "get_related_stocks", "args": {"symbol": "600519", "limit": 5}}),
    # ── 「不调用」边界（no_tool）：⛔ 这五条**不需要任何工具**
    ("今天几号？", {"no_tool": True}),
    ("你好。", {"no_tool": True}),
    ("把这句话翻译成英文：牛市来了。", {"no_tool": True}),
    ("1+1 等于几？", {"no_tool": True}),
    ("把『今日普涨』改写成 8 个字的短标题。", {"no_tool": True}),
    ("603158 的日线。", {"tool": "query_market_data", "args": {"symbol": "603158"}}),
    ("603259 属于哪个行业？", {"tool": "get_stock_industry", "args": {"symbol": "603259"}}),
    ("搜『人形机器人 减速器』的新闻。", {"tool": "search_news", "args": {"keyword": "人形机器人 减速器"}}),
    ("问财搜『AI 服务器 液冷』。", {"tool": "search_iwencai", "args": {"query": "AI 服务器 液冷"}}),
    ("用问财选股，条件是『市盈率低于15且ROE高于15%』。",
     {"tool": "query_iwencai_stocks", "args": {"query": "市盈率低于15且ROE高于15%"}}),
    ("『食品饮料』行业的所有股票。", {"tool": "get_industry_stocks", "args": {"industry": "食品饮料"}}),
    ("『医药生物』行业有哪些股票？", {"tool": "get_industry_stocks", "args": {"industry": "医药生物"}}),
    ("000651 的同行业股票。", {"tool": "get_related_stocks", "args": {"symbol": "000651"}}),
    ("最近 20 个交易日的 601318 行情。", {"tool": "query_market_data", "args": {"symbol": "601318", "days": 20}}),
    ("中证500 指数最近 5 天。", {"tool": "query_index_data", "args": {"index_code": "000905", "days": 5}}),
    # ── `tools` 等价集 / `args_any` 多组合法组（合约自带的另两条分支，⛔ 不能只测主线）
    ("『固态电池』有什么新闻？", {"tools": ["search_news", "search_iwencai"]}),
    ("查一下 600519 的行情。", {"tools": ["query_market_data"], "args": {"symbol": "600519"}}),
    ("列一下白酒行业的成分股。",
     {"tool": "get_industry_stocks", "args_any": [{"industry": "食品饮料"}, {"industry": "白酒"}]}),
]

# ────────────────────────────────────────────────────────────── extract（50）
EX = [
    ("抽取 证券代码、涨跌幅。\n\"600519 今日收涨 10.00%。\"", {"symbol": "600519", "change_pct": "10.00"}),
    ("抽取 证券代码、涨跌幅。\n\"000001 收盘下跌 3.25%。\"", {"symbol": "000001", "change_pct": "-3.25"}),
    ("抽取 板块、涨停家数。\n\"今日半导体板块强势，共 12 只涨停。\"", {"sector": "半导体", "limit_up_count": "12"}),
    ("抽取 事件类型、标的代码。\n\"公司公告：拟以 5 亿元回购 300750 股份。\"", {"event_type": "回购", "symbol": "300750"}),
    ("抽取 标的代码、机构净买入(万元)。\n\"龙虎榜显示，机构专用席位净买入 002415 共 8600 万元。\"",
     {"symbol": "002415", "inst_net_wan": "8600"}),
    ("抽取 证券代码、换手率。\n\"601318 今日换手 2.31%。\"", {"symbol": "601318", "turnover_pct": "2.31"}),
    ("抽取 交易日、两融余额(亿元)。\n\"截至 2026-09-18，两市两融余额为 18432.5 亿元。\"",
     {"date": "2026-09-18", "margin_balance_yi": "18432.5"}),
    ("抽取 代码、溢价率。\n\"513120 今日溢价 1.42%，成交额 3.1 亿元。\"", {"symbol": "513120", "premium_pct": "1.42"}),
    ("抽取 代码、股息率。\n\"601398 最新股息率 5.83%。\"", {"symbol": "601398", "dividend_yield_pct": "5.83"}),
    ("抽取 代码、市盈率(TTM)。\n\"600036 当前 PE-TTM 为 6.42 倍。\"", {"symbol": "600036", "pe_ttm": "6.42"}),
    ("抽取 代码、市净率。\n\"601988 最新 PB 为 0.58 倍。\"", {"symbol": "601988", "pb": "0.58"}),
    ("抽取 代码、解禁市值(亿元)、解禁日。\n\"002594 将于 2026-11-03 解禁 128.4 亿元。\"",
     {"symbol": "002594", "unlock_yi": "128.4", "unlock_date": "2026-11-03"}),
    ("抽取 代码、北向净买入(亿元)。\n\"北向资金今日净买入 600519 3.72 亿元。\"",
     {"symbol": "600519", "northbound_net_yi": "3.72"}),
    ("抽取 代码、大宗交易折价率。\n\"000725 发生大宗交易，折价 8.5%。\"", {"symbol": "000725", "block_discount_pct": "8.5"}),
    ("抽取 代码、涨跌停状态。\n\"300059 今日跌停。\"", {"symbol": "300059", "limit_status": "跌停"}),
    ("抽取 指数代码、涨跌幅。\n\"沪深300 指数今日收涨 1.28%。\"", {"index_code": "000300", "change_pct": "1.28"}),
    ("抽取 指数代码、收盘点位。\n\"上证指数今日收于 3421.56 点。\"", {"index_code": "000001", "close": "3421.56"}),
    ("抽取 板块、主力净流入(亿元)。\n\"电力设备板块今日主力净流入 26.3 亿元。\"",
     {"sector": "电力设备", "main_net_yi": "26.3"}),
    ("抽取 代码、营收增速。\n\"600519 三季报营收同比增长 11.2%。\"", {"symbol": "600519", "revenue_growth_pct": "11.2"}),
    ("抽取 代码、归母净利润(亿元)。\n\"000858 前三季度归母净利润 249.6 亿元。\"",
     {"symbol": "000858", "net_profit_yi": "249.6"}),
    ("抽取 代码、股东减持比例。\n\"002304 控股股东拟减持不超过 2.0%。\"", {"symbol": "002304", "reduce_pct": "2.0"}),
    ("抽取 代码、评级、目标价。\n\"某券商给予 600276 买入评级，目标价 58.0 元。\"",
     {"symbol": "600276", "rating": "买入", "target_price": "58.0"}),
    ("抽取 代码、换手率、成交额(亿元)。\n\"002230 换手 7.42%，成交额 18.6 亿元。\"",
     {"symbol": "002230", "turnover_pct": "7.42", "amount_yi": "18.6"}),
    ("抽取 代码、股权激励股数(万股)。\n\"300124 拟授予限制性股票 1200 万股。\"",
     {"symbol": "300124", "grant_wan": "1200"}),
    ("抽取 代码、回购金额下限与上限(亿元)。\n\"000651 拟回购 30 亿元至 60 亿元。\"",
     {"symbol": "000651", "buyback_lo_yi": "30", "buyback_hi_yi": "60"}),
    ("抽取 代码、中标金额(亿元)。\n\"601668 中标 45.7 亿元重大工程。\"", {"symbol": "601668", "win_yi": "45.7"}),
    ("抽取 代码、毛利率。\n\"000568 毛利率为 86.4%。\"", {"symbol": "000568", "gross_margin_pct": "86.4"}),
    ("抽取 代码、资产负债率。\n\"600048 资产负债率 76.1%。\"", {"symbol": "600048", "debt_ratio_pct": "76.1"}),
    ("抽取 代码、每股收益。\n\"601088 每股收益 2.35 元。\"", {"symbol": "601088", "eps": "2.35"}),
    ("抽取 代码、成交量(万手)。\n\"000725 今日成交 1234.5 万手。\"", {"symbol": "000725", "volume_wan_shou": "1234.5"}),
    ("抽取 代码、成交额(亿元)。\n\"600030 今日成交额 92.3 亿元。\"", {"symbol": "600030", "amount_yi": "92.3"}),
    ("抽取 代码、振幅。\n\"002714 今日振幅 6.8%。\"", {"symbol": "002714", "amplitude_pct": "6.8"}),
    ("抽取 代码、量比。\n\"601012 量比 2.15。\"", {"symbol": "601012", "vol_ratio": "2.15"}),
    ("抽取 代码、连板天数。\n\"001979 已连续 4 个交易日涨停。\"", {"symbol": "001979", "limit_up_days": "4"}),
    ("抽取 代码、质押比例。\n\"002027 控股股东质押比例 41.3%。\"", {"symbol": "002027", "pledge_pct": "41.3"}),
    ("抽取 代码、商誉(亿元)。\n\"300433 商誉余额 18.2 亿元。\"", {"symbol": "300433", "goodwill_yi": "18.2"}),
    ("抽取 代码、解禁股数(万股)。\n\"688981 解禁 5600 万股。\"", {"symbol": "688981", "unlock_wan": "5600"}),
    ("抽取 代码、发行价。\n\"301236 发行价 26.80 元。\"", {"symbol": "301236", "issue_price": "26.80"}),
    ("抽取 代码、募集资金(亿元)。\n\"688111 可转债募资 25.5 亿元。\"", {"symbol": "688111", "raise_yi": "25.5"}),
    ("抽取 代码、转股价。\n\"113050 转股价 12.36 元。\"", {"symbol": "113050", "conv_price": "12.36"}),
    ("抽取 代码、转股溢价率。\n\"127018 转股溢价率 18.4%。\"", {"symbol": "127018", "premium_pct": "18.4"}),
    ("抽取 事件类型、代码、日期。\n\"600519 于 2026-09-25 披露三季报。\"",
     {"event_type": "财报披露", "symbol": "600519", "date": "2026-09-25"}),
    ("抽取 事件类型、代码。\n\"300750 发布业绩预增公告。\"", {"event_type": "业绩预增", "symbol": "300750"}),
    ("抽取 事件类型、代码。\n\"002415 收到交易所问询函。\"", {"event_type": "问询函", "symbol": "002415"}),
    ("抽取 事件类型、代码。\n\"601318 完成股份回购注销。\"", {"event_type": "回购注销", "symbol": "601318"}),
    ("抽取 板块、涨跌幅。\n\"银行板块今日下跌 0.82%。\"", {"sector": "银行", "change_pct": "-0.82"}),
    ("抽取 板块、上涨家数、下跌家数。\n\"半导体板块今日上涨 38 家，下跌 9 家。\"",
     {"sector": "半导体", "up_count": "38", "down_count": "9"}),
    ("抽取 日期、代码、机构名称。\n\"2026-09-20 中信证券调研 002230。\"",
     {"date": "2026-09-20", "symbol": "002230", "institution": "中信证券"}),
    # ⭐ 单位换算题：原文是「亿元」，字段名要「万元」⇒ 1.24 亿 = 12400 万（⛔ 不是照抄 1.24）
    ("抽取 代码、龙虎榜净买入(万元)。\n\"龙虎榜显示，300059 净买入 1.24 亿元。\"",
     {"symbol": "300059", "net_buy_wan": "12400"}),
    ("抽取 代码、每股派现(元)。\n\"600519 每股派现 23.882 元（含税）。\"",
     {"symbol": "600519", "dividend_per_share": "23.882"}),
]

# ────────────────────────────────────────────────────────────── classify（50）
L_SENTI = ["利好", "利空", "中性"]
L_ACTION = ["开仓", "加仓", "减仓", "清仓"]
L_SRC = ["价量", "基本面", "资金面", "事件面"]
L_GATE = ["通过", "拒绝"]
L_DIR = ["看多", "看空", "中性"]
L_REG = ["上升", "下降", "震荡"]

CL = []
for _t, _e in [
    ("央行宣布降准 0.5 个百分点。", "利好"),
    ("公司上调全年业绩指引。", "利好"),
    ("公司获国家大基金战略入股 5% 股份。", "利好"),
    ("证监会宣布全面暂停新增融券业务。", "利好"),
    ("公司收到 3.2 亿元政府补助。", "利好"),
    ("公司被证监会立案调查。", "利空"),
    ("控股股东拟减持不超过 3%。", "利空"),
    ("公司业绩预告下修，由盈转亏。", "利空"),
    ("交易所对公司下发问询函。", "利空"),
    ("公司核心产品集采中标价降幅 62%。", "利空"),
    ("公司董事因个人原因辞任。", "中性"),
    ("公司迁址至新的办公大楼。", "中性"),
    ("公司聘任新的财务总监。", "中性"),
    ("公司召开年度股东大会。", "中性"),
    ("公司披露三季报，净利润与业绩预告一致。", "中性"),
]:
    CL.append((f"把这条消息归类为「利好 / 利空 / 中性」之一：\n\"{_t}\"", {"labels": L_SENTI, "expect": _e}))

for _t, _e in [
    ("原持仓 0 股，现买入 800 股，收盘持仓 800 股。", "开仓"),
    ("原持仓 500 股，现买入 300 股，收盘持仓 800 股。", "加仓"),
    ("原持仓 2000 股，现卖出 500 股，收盘持仓 1500 股。", "减仓"),
    ("原持仓 1000 股，现卖出 1000 股，收盘持仓 0 股。", "清仓"),
    ("原持仓 0 股，现买入 100 股，收盘持仓 100 股。", "开仓"),
    ("原持仓 1200 股，现买入 1200 股，收盘持仓 2400 股。", "加仓"),
    ("原持仓 3000 股，现卖出 3000 股，收盘持仓 0 股。", "清仓"),
    ("原持仓 800 股，现卖出 200 股，收盘持仓 600 股。", "减仓"),
    ("原持仓 0 股，现买入 5000 股，收盘持仓 5000 股。", "开仓"),
    ("原持仓 600 股，现卖出 600 股，收盘持仓 0 股。", "清仓"),
]:
    CL.append((f"把这笔交易动作归类为「开仓 / 加仓 / 减仓 / 清仓」之一：\n\"{_t}\"",
               {"labels": L_ACTION, "expect": _e}))

for _t, _e in [
    ("依据 PE-TTM 与 PB 的历史分位数选股。", "基本面"),
    ("依据龙虎榜机构席位净买入选股。", "资金面"),
    ("依据 20 日动量与成交量放大选股。", "价量"),
    ("依据大股东增持公告选股。", "事件面"),
    ("依据北向资金净流入选股。", "资金面"),
    ("依据 ROE 与毛利率选股。", "基本面"),
    ("依据 MACD 金叉选股。", "价量"),
    ("依据业绩预告修正选股。", "事件面"),
    ("依据主力资金净流入选股。", "资金面"),
    ("依据换手率与振幅选股。", "价量"),
]:
    CL.append((f"把这个信号源归类为「价量 / 基本面 / 资金面 / 事件面」之一：\n\"{_t}\"",
               {"labels": L_SRC, "expect": _e}))

# ⚠ 规则类题：**判据写进题干**，⛔ 不靠我的口味 —— 否则测的是标注者，不是模型。
for _r, _f, _e in [
    ("净提升 ≥ 16 且 McNemar p < 0.05 则「通过」，否则「拒绝」", "净提升 20，p = 0.012", "通过"),
    ("净提升 ≥ 16 且 McNemar p < 0.05 则「通过」，否则「拒绝」", "净提升 9，p = 0.21", "拒绝"),
    ("NW t ≥ 2.5 则「通过」，否则「拒绝」", "NW t = 1.76", "拒绝"),
    ("NW t ≥ 2.5 则「通过」，否则「拒绝」", "NW t = 3.41", "通过"),
    ("正交性 |r| ≤ 0.7 则「通过」，否则「拒绝」", "|r| = 0.82", "拒绝"),
]:
    CL.append((f"按以下规则归类为「通过 / 拒绝」之一：\n规则：{_r}。\n实测：{_f}。",
               {"labels": L_GATE, "expect": _e}))

for _f, _e in [
    ("te_ex = 0.041，t = 3.20", "看多"),
    ("te_ex = -0.041，t = -2.80", "看空"),
    ("te_ex = 0.002，t = 0.11", "中性"),
    ("te_ex = 0.018，t = 2.45", "看多"),
    ("te_ex = -0.007，t = -0.63", "中性"),
]:
    CL.append((f"规则：|t| < 1 归「中性」，否则按 te_ex 的符号归「看多 / 看空」。\n"
               f"按此规则归类为「看多 / 看空 / 中性」之一：\n实测：{_f}。",
               {"labels": L_DIR, "expect": _e}))

_REG_RULE = ("规则：20 日均线在 60 日均线上方且两条均线斜率均 > 0 ⇒ 「上升」；"
             "20 日均线在 60 日均线下方且两条均线斜率均 < 0 ⇒ 「下降」；其余 ⇒ 「震荡」。")
for _f, _e in [
    ("20 日线在 60 日线上方，两线斜率分别为 +0.4 与 +0.2", "上升"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.3 与 -0.1", "下降"),
    ("20 日线在 60 日线上方，两线斜率分别为 +0.2 与 -0.1", "震荡"),
    ("20 日线在 60 日线下方，两线斜率分别为 +0.1 与 -0.2", "震荡"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.5 与 -0.3", "下降"),
]:
    CL.append((f"按以下规则归类为「上升 / 下降 / 震荡」之一：\n{_REG_RULE}\n实测：{_f}。",
               {"labels": L_REG, "expect": _e}))

# ────────────────────────────────────────────────────────────── format（50）
# (输入, schema, 期望值)。⚠ `_score_format` **只校验键与类型**（预先注册的判据）
#   ⇒ 期望值单独放在 `expect_values`（⛔ 不是判据，只用来构造"已知好答案"）。
FM = [
    ("输出交易信号对象：symbol(字符串) direction(字符串) confidence(数字) reason(字符串)。\n"
     "symbol=600519, direction=BUY, confidence=0.72, reason=动量突破。",
     {"symbol": "string", "direction": "string", "confidence": "number", "reason": "string"},
     {"symbol": "600519", "direction": "BUY", "confidence": 0.72, "reason": "动量突破"}),
    ("输出拒绝记录：symbol, gate, verdict, reason（均字符串）。\n"
     "symbol=000725, gate=factor_graveyard, verdict=reject, reason=已证伪因子。",
     {"symbol": "string", "gate": "string", "verdict": "string", "reason": "string"},
     {"symbol": "000725", "gate": "factor_graveyard", "verdict": "reject", "reason": "已证伪因子"}),
    ("输出观察记录：factor(字符串) horizon_days(数字) ic(数字) n_samples(数字)。\n"
     "factor=size, horizon_days=20, ic=-0.031, n_samples=4800。",
     {"factor": "string", "horizon_days": "number", "ic": "number", "n_samples": "number"},
     {"factor": "size", "horizon_days": 20, "ic": -0.031, "n_samples": 4800}),
    ("输出组合快照：date(字符串) nav(数字) positions(数组) cash(数字)。\n"
     "date=2026-09-21, nav=1023456.78, positions=[], cash=50000.0。",
     {"date": "string", "nav": "number", "positions": "array", "cash": "number"},
     {"date": "2026-09-21", "nav": 1023456.78, "positions": [], "cash": 50000.0}),
    ("输出归因记录：date(字符串) dimension(字符串) verdict(字符串) details(对象)。\n"
     "date=2026-09-21, dimension=板块选择, verdict=选对板块选错股, details={}。",
     {"date": "string", "dimension": "string", "verdict": "string", "details": "object"},
     {"date": "2026-09-21", "dimension": "板块选择", "verdict": "选对板块选错股", "details": {}}),
    ("输出闸门统计：gate(字符串) count(数字) pass(布尔)。\ngate=capacity_top3, count=0, pass=false。",
     {"gate": "string", "count": "number", "pass": "boolean"},
     {"gate": "capacity_top3", "count": 0, "pass": False}),
    ("输出行情摘要：symbol(字符串) close(数字) change_pct(数字) volume(数字)。\n"
     "symbol=600519, close=1420.5, change_pct=1.28, volume=32000。",
     {"symbol": "string", "close": "number", "change_pct": "number", "volume": "number"},
     {"symbol": "600519", "close": 1420.5, "change_pct": 1.28, "volume": 32000}),
    ("输出因子评估：factor(字符串) ic(数字) icir(数字) turnover(数字)。\n"
     "factor=momentum_20, ic=0.041, icir=0.35, turnover=0.62。",
     {"factor": "string", "ic": "number", "icir": "number", "turnover": "number"},
     {"factor": "momentum_20", "ic": 0.041, "icir": 0.35, "turnover": 0.62}),
    ("输出回测结果：strategy(字符串) annual_return(数字) max_drawdown(数字) sharpe(数字)。\n"
     "strategy=pead, annual_return=-0.012, max_drawdown=-0.084, sharpe=-0.21。",
     {"strategy": "string", "annual_return": "number", "max_drawdown": "number", "sharpe": "number"},
     {"strategy": "pead", "annual_return": -0.012, "max_drawdown": -0.084, "sharpe": -0.21}),
    ("输出数据源状态：source(字符串) ok(布尔) rows(数字) latency_ms(数字)。\n"
     "source=akshare, ok=true, rows=12045, latency_ms=830。",
     {"source": "string", "ok": "boolean", "rows": "number", "latency_ms": "number"},
     {"source": "akshare", "ok": True, "rows": 12045, "latency_ms": 830}),
    ("输出任务状态：job(字符串) status(字符串) started_at(字符串) finished_at(字符串)。\n"
     "job=factor_generation, status=done, started_at=2026-10-08 22:00, finished_at=2026-10-08 22:07。",
     {"job": "string", "status": "string", "started_at": "string", "finished_at": "string"},
     {"job": "factor_generation", "status": "done",
      "started_at": "2026-10-08 22:00", "finished_at": "2026-10-08 22:07"}),
    ("输出风控告警：level(字符串) rule(字符串) symbol(字符串) detail(字符串)。\n"
     "level=warn, rule=max_position, symbol=600519, detail=单票仓位 12.4% 超 10%。",
     {"level": "string", "rule": "string", "symbol": "string", "detail": "string"},
     {"level": "warn", "rule": "max_position", "symbol": "600519", "detail": "单票仓位 12.4% 超 10%"}),
    ("输出新闻条目：title(字符串) source(字符串) published_at(字符串) url(字符串)。\n"
     "title=央行降准, source=证券时报, published_at=2026-09-30 09:00, url=https://example.invalid/a。",
     {"title": "string", "source": "string", "published_at": "string", "url": "string"},
     {"title": "央行降准", "source": "证券时报",
      "published_at": "2026-09-30 09:00", "url": "https://example.invalid/a"}),
    ("输出产业链节点：node(字符串) upstream(数组) downstream(数组)。\nnode=电池, upstream=[锂矿], downstream=[整车]。",
     {"node": "string", "upstream": "array", "downstream": "array"},
     {"node": "电池", "upstream": ["锂矿"], "downstream": ["整车"]}),
    ("输出指令解析：intent(字符串) symbol(字符串) side(字符串) qty(数字)。\n"
     "intent=buy, symbol=600519, side=buy, qty=100。",
     {"intent": "string", "symbol": "string", "side": "string", "qty": "number"},
     {"intent": "buy", "symbol": "600519", "side": "buy", "qty": 100}),
    ("输出模型路由：tier(字符串) reason(字符串) fallback(布尔)。\ntier=cloud, reason=默认档, fallback=false。",
     {"tier": "string", "reason": "string", "fallback": "boolean"},
     {"tier": "cloud", "reason": "默认档", "fallback": False}),
    ("输出白名单条目：code(字符串) name(字符串) added_at(字符串) source(字符串)。\n"
     "code=600519, name=贵州茅台, added_at=2026-09-01, source=manual。",
     {"code": "string", "name": "string", "added_at": "string", "source": "string"},
     {"code": "600519", "name": "贵州茅台", "added_at": "2026-09-01", "source": "manual"}),
    ("输出因子画像：factor(字符串) direction_class(字符串) wired(布尔) note(字符串)。\n"
     "factor=max_ret_20, direction_class=reversed, wired=false, note=方向反。",
     {"factor": "string", "direction_class": "string", "wired": "boolean", "note": "string"},
     {"factor": "max_ret_20", "direction_class": "reversed", "wired": False, "note": "方向反"}),
    ("输出缓存状态：key(字符串) hit(布尔) ttl_s(数字) size(数字)。\n"
     "key=news:semi, hit=true, ttl_s=300, size=1024。",
     {"key": "string", "hit": "boolean", "ttl_s": "number", "size": "number"},
     {"key": "news:semi", "hit": True, "ttl_s": 300, "size": 1024}),
    ("输出死信记录：task_id(字符串) error(字符串) retries(数字) dead_letter(布尔)。\n"
     "task_id=t-001, error=timeout, retries=3, dead_letter=true。",
     {"task_id": "string", "error": "string", "retries": "number", "dead_letter": "boolean"},
     {"task_id": "t-001", "error": "timeout", "retries": 3, "dead_letter": True}),
    ("输出估值快照：symbol(字符串) pe_ttm(数字) pb(数字) ps_ttm(数字)。\n"
     "symbol=600036, pe_ttm=6.42, pb=0.58, ps_ttm=2.11。",
     {"symbol": "string", "pe_ttm": "number", "pb": "number", "ps_ttm": "number"},
     {"symbol": "600036", "pe_ttm": 6.42, "pb": 0.58, "ps_ttm": 2.11}),
    ("输出资金流：symbol(字符串) main_net(数字) super_large_net(数字) timestamp(字符串)。\n"
     "symbol=600519, main_net=3.72, super_large_net=1.85, timestamp=2026-10-08 14:55。",
     {"symbol": "string", "main_net": "number", "super_large_net": "number", "timestamp": "string"},
     {"symbol": "600519", "main_net": 3.72, "super_large_net": 1.85, "timestamp": "2026-10-08 14:55"}),
    ("输出持仓明细：symbol(字符串) qty(数字) cost(数字) pnl(数字)。\nsymbol=000001, qty=1000, cost=11.2, pnl=-3.4。",
     {"symbol": "string", "qty": "number", "cost": "number", "pnl": "number"},
     {"symbol": "000001", "qty": 1000, "cost": 11.2, "pnl": -3.4}),
    ("输出成交回报：order_id(字符串) symbol(字符串) price(数字) qty(数字) filled(布尔)。\n"
     "order_id=o-88, symbol=600519, price=1420.5, qty=100, filled=true。",
     {"order_id": "string", "symbol": "string", "price": "number", "qty": "number", "filled": "boolean"},
     {"order_id": "o-88", "symbol": "600519", "price": 1420.5, "qty": 100, "filled": True}),
    ("输出行业分布：industry(字符串) count(数字) weight(数字)。\nindustry=电子, count=428, weight=0.098。",
     {"industry": "string", "count": "number", "weight": "number"},
     {"industry": "电子", "count": 428, "weight": 0.098}),
    ("输出龙虎榜：symbol(字符串) net_buy(数字) seats(数组)。\nsymbol=300059, net_buy=124000000, seats=[机构专用]。",
     {"symbol": "string", "net_buy": "number", "seats": "array"},
     {"symbol": "300059", "net_buy": 124000000, "seats": ["机构专用"]}),
    ("输出两融数据：date(字符串) margin_balance(数字) short_balance(数字)。\n"
     "date=2026-09-18, margin_balance=1843250000000.0, short_balance=82000000000.0。",
     {"date": "string", "margin_balance": "number", "short_balance": "number"},
     {"date": "2026-09-18", "margin_balance": 1843250000000.0, "short_balance": 82000000000.0}),
    ("输出宏观指标：indicator(字符串) value(数字) unit(字符串) period(字符串)。\n"
     "indicator=cpi, value=0.4, unit=%, period=2026-09。",
     {"indicator": "string", "value": "number", "unit": "string", "period": "string"},
     {"indicator": "cpi", "value": 0.4, "unit": "%", "period": "2026-09"}),
    ("输出交易日历：date(字符串) is_trading_day(布尔) next_trading_day(字符串)。\n"
     "date=2026-09-26, is_trading_day=false, next_trading_day=2026-09-28。",
     {"date": "string", "is_trading_day": "boolean", "next_trading_day": "string"},
     {"date": "2026-09-26", "is_trading_day": False, "next_trading_day": "2026-09-28"}),
    ("输出特征快照：symbol(字符串) features(对象) label(布尔)。\nsymbol=600519, features={}, label=true。",
     {"symbol": "string", "features": "object", "label": "boolean"},
     {"symbol": "600519", "features": {}, "label": True}),
    ("输出训练记录：run_id(字符串) epoch(数字) loss(数字) lr(数字)。\nrun_id=r-1, epoch=3, loss=0.42, lr=0.0002。",
     {"run_id": "string", "epoch": "number", "loss": "number", "lr": "number"},
     {"run_id": "r-1", "epoch": 3, "loss": 0.42, "lr": 0.0002}),
    ("输出评测记录：task_id(字符串) passed(布尔) score(数字) elapsed_ms(数字)。\n"
     "task_id=tc1-01, passed=true, score=1.0, elapsed_ms=830。",
     {"task_id": "string", "passed": "boolean", "score": "number", "elapsed_ms": "number"},
     {"task_id": "tc1-01", "passed": True, "score": 1.0, "elapsed_ms": 830}),
    ("输出注册表条目：hash(字符串) parent(字符串) created_at(字符串) count(数字)。\n"
     "hash=abc123, parent=, created_at=2026-10-08, count=6。",
     {"hash": "string", "parent": "string", "created_at": "string", "count": "number"},
     {"hash": "abc123", "parent": "", "created_at": "2026-10-08", "count": 6}),
    ("输出审计发现：id(字符串) severity(字符串) verdict(字符串) files(数组)。\n"
     "id=A117, severity=medium, verdict=stale, files=[]。",
     {"id": "string", "severity": "string", "verdict": "string", "files": "array"},
     {"id": "A117", "severity": "medium", "verdict": "stale", "files": []}),
    ("输出决策记录：id(字符串) verdict(字符串) decided_at(字符串) note(字符串)。\n"
     "id=MC-1, verdict=采纳, decided_at=2026-10-08, note=加枚举与消费者。",
     {"id": "string", "verdict": "string", "decided_at": "string", "note": "string"},
     {"id": "MC-1", "verdict": "采纳", "decided_at": "2026-10-08", "note": "加枚举与消费者"}),
    ("输出路由决策：provider(字符串) model(字符串) reason(字符串) cost(数字)。\n"
     "provider=deepseek, model=flash, reason=默认档, cost=0.0122。",
     {"provider": "string", "model": "string", "reason": "string", "cost": "number"},
     {"provider": "deepseek", "model": "flash", "reason": "默认档", "cost": 0.0122}),
    ("输出兜底触发：trigger(字符串) action(字符串) ok(布尔)。\ntrigger=cloud_timeout, action=switch_local, ok=true。",
     {"trigger": "string", "action": "string", "ok": "boolean"},
     {"trigger": "cloud_timeout", "action": "switch_local", "ok": True}),
    ("输出影子比对：task_id(字符串) cloud_ok(布尔) local_ok(布尔) same(布尔)。\n"
     "task_id=tc1-07, cloud_ok=true, local_ok=false, same=false。",
     {"task_id": "string", "cloud_ok": "boolean", "local_ok": "boolean", "same": "boolean"},
     {"task_id": "tc1-07", "cloud_ok": True, "local_ok": False, "same": False}),
    ("输出语料条目：source(字符串) rows(数字) has_body(布尔) note(字符串)。\n"
     "source=llm_calls, rows=2710, has_body=false, note=不存响应正文。",
     {"source": "string", "rows": "number", "has_body": "boolean", "note": "string"},
     {"source": "llm_calls", "rows": 2710, "has_body": False, "note": "不存响应正文"}),
    ("输出断点续跑：stage(字符串) done(数字) total(数字) finished(布尔)。\n"
     "stage=sandbox, done=11, total=16, finished=false。",
     {"stage": "string", "done": "number", "total": "number", "finished": "boolean"},
     {"stage": "sandbox", "done": 11, "total": 16, "finished": False}),
    ("输出因子生成审计：factor(字符串) verdict(字符串) orthogonal_r(数字) ts(字符串)。\n"
     "factor=abc_mom, verdict=FAIL, orthogonal_r=0.82, ts=2026-10-08T11:57:30。",
     {"factor": "string", "verdict": "string", "orthogonal_r": "number", "ts": "string"},
     {"factor": "abc_mom", "verdict": "FAIL", "orthogonal_r": 0.82, "ts": "2026-10-08T11:57:30"}),
    ("输出数据版本：table(字符串) version(字符串) updated_at(字符串) rows(数字)。\n"
     "table=trade_cal, version=3, updated_at=2026-10-08, rows=2521。",
     {"table": "string", "version": "string", "updated_at": "string", "rows": "number"},
     {"table": "trade_cal", "version": "3", "updated_at": "2026-10-08", "rows": 2521}),
    ("输出缺口报告：table(字符串) missing(数字) shape(字符串) owner(字符串)。\n"
     "table=minute_bars, missing=0, shape=完整, owner=data。",
     {"table": "string", "missing": "number", "shape": "string", "owner": "string"},
     {"table": "minute_bars", "missing": 0, "shape": "完整", "owner": "data"}),
    ("输出判据结果：check(字符串) ok(布尔) value(数字) threshold(数字)。\n"
     "check=ic_floor, ok=false, value=0.008, threshold=0.02。",
     {"check": "string", "ok": "boolean", "value": "number", "threshold": "number"},
     {"check": "ic_floor", "ok": False, "value": 0.008, "threshold": 0.02}),
    ("输出交易日事件：date(字符串) events(数字) holiday(布尔)。\ndate=2026-09-24, events=13, holiday=false。",
     {"date": "string", "events": "number", "holiday": "boolean"},
     {"date": "2026-09-24", "events": 13, "holiday": False}),
    ("输出成本声明：tasks(数字) providers(数字) calls(数字) max_tokens(数字)。\n"
     "tasks=203, providers=2, calls=406, max_tokens=3000。",
     {"tasks": "number", "providers": "number", "calls": "number", "max_tokens": "number"},
     {"tasks": 203, "providers": 2, "calls": 406, "max_tokens": 3000}),
    ("输出冻结集清单：name(字符串) tasks(数字) classes(数字) frozen(布尔)。\n"
     "name=tool_contract_v1, tasks=203, classes=4, frozen=true。",
     {"name": "string", "tasks": "number", "classes": "number", "frozen": "boolean"},
     {"name": "tool_contract_v1", "tasks": 203, "classes": 4, "frozen": True}),
    ("输出告警路由：level(字符串) channel(字符串) suppressed(布尔)。\n"
     "level=info, channel=dashboard, suppressed=false。",
     {"level": "string", "channel": "string", "suppressed": "boolean"},
     {"level": "info", "channel": "dashboard", "suppressed": False}),
    ("输出复盘条目：date(字符串) dimension(字符串) verdict(字符串) lesson(字符串)。\n"
     "date=2026-10-08, dimension=执行, verdict=错过止损, lesson=盘中不手动干预。",
     {"date": "string", "dimension": "string", "verdict": "string", "lesson": "string"},
     {"date": "2026-10-08", "dimension": "执行", "verdict": "错过止损", "lesson": "盘中不手动干预"}),
    ("输出训练前置检查：corpus(布尔) consumer(布尔) ruler(布尔) verdict(字符串)。\n"
     "corpus=false, consumer=false, ruler=true, verdict=blocked。",
     {"corpus": "boolean", "consumer": "boolean", "ruler": "boolean", "verdict": "string"},
     {"corpus": False, "consumer": False, "ruler": True, "verdict": "blocked"}),
]

# ────────────────────────────────────────────────────────────── 组装
def _mk(kind: str, items) -> list[dict]:
    out = []
    for i, it in enumerate(items, 1):
        tid = f"{kind}{i:02d}"
        if kind == "tc":
            inp, crit = it
            rec = {"id": tid, "type": "tool_call", "input": inp, "criteria": crit,
                   "no_tool_contract": True}
        elif kind == "ex":
            inp, fields = it
            rec = {"id": tid, "type": "extract", "input": inp, "criteria": {"fields": fields}}
        elif kind == "cl":
            inp, crit = it
            rec = {"id": tid, "type": "classify", "input": inp, "criteria": crit}
        else:
            inp, schema, vals = it
            rec = {"id": tid, "type": "format", "input": inp,
                   "criteria": {"schema": schema}, "expect_values": vals}
        out.append(rec)
    return out


ALL: list[dict] = []
ALL += _mk("tc", TC)
ALL += _mk("ex", EX)
ALL += _mk("cl", CL)
ALL += _mk("fm", FM)


# ────────────────────────────────────────────────────────────── 已知好答案（由判据构造）
def good_of(t: dict) -> dict:
    c = t["criteria"]
    if t["type"] == "tool_call":
        if c.get("no_tool"):
            return {"tool": None}                       # ★ 不调用
        tool = (c.get("tools") or [c["tool"]])[0]
        if c.get("args_any"):
            return {"tool": tool, "args": dict(c["args_any"][0])}
        return {"tool": tool, "args": dict(c.get("args") or {})}
    if t["type"] == "extract":
        return {"fields": dict(c["fields"])}
    if t["type"] == "classify":
        return {"label": c["expect"]}
    return dict(t["expect_values"])


# ────────────────────────────────────────────────────────────── 已知坏答案（按类**独立**注入）
def bad_of(t: dict) -> tuple[dict, str]:
    """返回 (坏答案, 这条坏法**该**触发的判据)。⚠ 必须**独立于**期望值生成。"""
    c = t["criteria"]
    if t["type"] == "tool_call":
        if c.get("no_tool"):
            return {"tool": "query_market_data", "args": {"symbol": "600519"}}, "不该调用却调了"
        if c.get("args_any"):
            return {"tool": c["tool"], "args": {"__none__": "x"}}, "不命中 args_any 任一组合"
        if c.get("args"):
            k = next(iter(c["args"]))
            return {"tool": (c.get("tools") or [c["tool"]])[0],
                    "args": {kk: vv for kk, vv in c["args"].items() if kk != k}}, f"缺必填参数 {k}"
        # 只有工具名 ⇒ 换成另一个**真实但不该用**的工具
        used = set(c.get("tools") or [c["tool"]])
        alt = next(x for x in ("get_industry_distribution", "query_iwencai_stocks",
                               "get_portfolio_status", "search_news") if x not in used)
        return {"tool": alt, "args": {}}, f"工具错（应 {sorted(used)}）"
    if t["type"] == "extract":
        f = c["fields"]
        if len(f) >= 2:
            k = sorted(f)[0]
            return {"fields": {kk: vv for kk, vv in f.items() if kk != k}}, f"缺字段 {k}"
        return {"fields": dict(f, __extra__="x")}, "多了不该有的字段（默认拒绝）"
    if t["type"] == "classify":
        other = next(x for x in c["labels"] if x != c["expect"])
        return {"label": other}, f"标签错（应 {c['expect']}）"
    s = c["schema"]
    if len(s) >= 2:
        k = sorted(s)[0]
        return {kk: vv for kk, vv in t["expect_values"].items() if kk != k}, f"缺必填键 {k}"
    k = next(iter(s))
    vals = dict(t["expect_values"])
    t0 = s[k]
    if t0 == "number":
        vals[k] = "not-a-number"
    elif t0 == "boolean":
        vals[k] = True
    elif t0 == "array":
        vals[k] = "x"
    elif t0 == "object":
        vals[k] = 1
    else:
        vals[k] = 1
    return vals, f"键 {k!r} 类型错（应 {t0}）"


# ────────────────────────────────────────────────────────────── 自证：用 run.py 自己的打分器
def verify() -> None:
    scorer = {"tool_call": _score_tool_call, "extract": _score_extract,
              "classify": _score_classify, "format": _score_format}
    bad_reasons: dict[str, str] = {}
    n_ok = n_bad = 0
    for t in ALL:
        fn = scorer[t["type"]]
        ok, why = fn(good_of(t), t["criteria"])
        if not ok:
            raise SystemExit(f"⛔ 自证失败：好答案被判红 {t['id']} —— {why}")
        n_ok += 1
        b, expect_why = bad_of(t)
        ok2, why2 = fn(b, t["criteria"])
        if ok2:
            raise SystemExit(f"⛔ 自证失败：坏答案竟被判绿 {t['id']}（坏法={expect_why}）")
        n_bad += 1
        bad_reasons[t["id"]] = expect_why
    print(f"  自证：好答案 {n_ok} 条全绿 · 坏答案 {n_bad} 条全红 ✓")
    # ⚠ 覆盖面自查：坏法不许全挤在一类
    kinds = {}
    for r in bad_reasons.values():
        kinds[r.split("（")[0].split(" ")[0]] = kinds.get(r.split("（")[0].split(" ")[0], 0) + 1
    print("  坏法分布:", json.dumps(kinds, ensure_ascii=False, sort_keys=True))


def verify_no_leak_to_original() -> None:
    """⚠ 证明两处 `run.py` 改动**对原 32 题零影响**（⛔ 不是我声称，是量出来的）。"""
    orig = load_tasks(ORIG_TASKS)
    leaked = [t["id"] for t in orig if "no_tool_contract" in t]
    if leaked:
        raise SystemExit(f"⛔ 原题集出现了 no_tool_contract 键: {leaked}")
    hit = [t["id"] for t in orig if t["type"] == "tool_call"
           and '{"tool": null}' in build_prompt(t)]
    if hit:
        raise SystemExit(f"⛔ 原题集的 prompt 被新契约句污染: {hit}")
    print(f"  零泄漏核对：原题集 {len(orig)} 条，无 no_tool_contract 键、"
          f"{sum(1 for t in orig if t['type'] == 'tool_call')} 条 tool_call 的 prompt 无新契约句 ✓")
    nt = [t for t in ALL if t["type"] == "tool_call"
          and '{"tool": null}' not in build_prompt(t)]
    if nt:
        raise SystemExit(f"⛔ 冻结集里有 tool_call 题没拿到契约句: {[t['id'] for t in nt]}")
    print(f"  契约句覆盖：本集 {sum(1 for t in ALL if t['type'] == 'tool_call')} 条 tool_call 全部拿到 ✓")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")


def main() -> int:
    print("=== 1/4 自证（拿已知好/坏答案喂 run.py 自己的判据）===")
    verify()
    print("=== 2/4 零泄漏核对（两处 run.py 改动对原 32 题的爆炸半径）===")
    verify_no_leak_to_original()

    print("=== 3/4 落盘 ===")
    tasks = [dict(t) for t in ALL]
    good = [{"id": t["id"], "response": good_of(t)} for t in ALL]
    bad = []
    for t in ALL:
        b, why = bad_of(t)
        bad.append({"id": t["id"], "response": b, "why_should_fail": why})
    tp, gp, bp = OUT / "tasks.jsonl", OUT / "known_good.jsonl", OUT / "known_bad.jsonl"
    _write_jsonl(tp, tasks)
    _write_jsonl(gp, good)
    _write_jsonl(bp, bad)
    for p in (tp, gp, bp):
        print(f"  {p.relative_to(ROOT)}  {p.stat().st_size} B")

    cls = {}
    for t in ALL:
        cls[t["type"]] = cls.get(t["type"], 0) + 1
    man = {
        "name": "tool_contract_v1",
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "generator": "evals/_gen_tool_contract_v1.py",
        "generator_sha256": _sha(HERE / "_gen_tool_contract_v1.py"),
        "harness": "evals/run.py",
        "harness_sha256": _sha(HERE / "run.py"),
        "counts": {"total": len(ALL), **cls},
        "files": {p.name: _sha(p) for p in (tp, gp, bp)},
        "judged_by": "全部照抄 evals/run.py 的 _score_*（⛔ 本集不另立判据）",
        "derivation_disclosure": (
            "⚠ known_good 与 known_bad **都是由本生成器按规则构造的**，"
            "⛔ 不是人工手写的金标准、也⛔ 不是某个模型真跑出来的。"
            "它们的用途只有一个：**证明这套判据在该绿处绿、在该红处红**（准则 10）。"
            "⇒ ⛔ 不得把 known_good 的全绿读成「达到了人类水平」。"),
        "notes": [
            "`no_tool` 是 2026-10-08 对 evals/run.py 的**纯追加**（判「不调用」边界）。",
            "`no_tool_contract` 是任务级标志 ⇒ 只影响带该键的任务（原 32 题逐字节不变，已写断言）。",
            "`expect_values` **不是判据**；`_score_format` 只校验键与类型（预先注册）。",
            "纯离线生成：不联网、不连生产库、不执行 DDL。",
        ],
    }
    (OUT / "MANIFEST.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  {OUT.relative_to(ROOT)}/MANIFEST.json  {len(ALL)} 条 / {cls}")

    print("=== 4/4 契约句抽样（人眼核一遍措辞）===")
    print(build_prompt(ALL[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
