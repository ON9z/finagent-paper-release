# -*- coding: utf-8 -*-
"""MC-4 **语料 v2 契约覆盖层** + **v2 确认集** 生成器。

出处（⛔ 不是我拍的；逐字要点见 `docs/audit-20261010/deepseek-mc4-round33-contract-coverage-20261010.md`）：
  · round-33 **Q1**：语料**应当**覆盖尺子所考的契约空间；「**契约原子可与 203/P3 相同；输入模板与全配对不得相同**」。
  · round-33 **Q2**：`R_v2 = R_v1 ∪ compile(C_v2)`；判碰撞用**三层指纹**（surface / contract / pair）；
    参数空间**按 registry 全量**覆盖；**指数名→代码算契约**，进 `code_map`。
  · round-33 **Q3**：203 **降级为 dev**（我已看过其逐题失败集）；**必须另建确认集**，且要在**生成之前**冻结。
  · round-33 **Q4**：203 上的 v1-vs-v2 只能报**探索性**结果。

⚠ **对 v1 一条规则的显式放宽**（round-33 Q2(a) 逐字「允许 `label_set`、`param_names`、`field_names`、
  `code_map_pairs` 与 eval 相同」）：v1 的 `J2 槽位值不相交`（`_pool_from(..., _USED_203)`）
  **只保留给「载荷槽位」**；**契约值域**（`code_map` 的代码、枚举值、标签词）**故意复用** 203 的值
  —— 因为它们是**契约**，不是载荷（round-33 Q2(c)：「训练不覆盖就是外推，不算契约覆盖涨」）。

⛔ 纯离线：不联网、不连生产库、不执行 DDL。⛔ 判据一律照抄 `evals/run.py`。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import _gen_mc4_corpus_v1 as G                                              # noqa: E402
from run import SCORERS, load_tasks                                          # noqa: E402

FROZEN = G.FROZEN
V1_TASKS = FROZEN / "mc4_corpus_v1" / "tasks.jsonl"
V2DIR = FROZEN / "mc4_corpus_v2"
CVDIR = FROZEN / "mc4_contract_v2"

# ══════════════════════════════════════════════════════════════ 契约常量表（Q2(c) code_map）
# ⚠ 这张表**故意**含 203 用过的 (surface, code)；见文件头「显式放宽」。
IDX_PAIRS = [("上证指数", "000001"), ("深证成指", "399001"), ("沪深300", "000300"),
             ("中证500", "000905"), ("创业板指", "399006"), ("科创50", "000688"),
             ("上证50", "000016"), ("中证1000", "000852"), ("北证50", "899050"),
             ("中小100", "399005"), ("中证100", "000903"), ("国证2000", "399303")]
IDX2C = dict(IDX_PAIRS)

# `get_recent_news.category`：registry description 列的 5 个英文枚举值
CAT_PAIRS = [("大盘", "market"), ("政策", "policy"), ("公司", "company"),
             ("行业", "industry"), ("宏观", "macro")]

# ══════════════════════════════════════════════════════════════ 载荷池（v2 专用）
KWS_TR = ["固态电池 量产", "光伏 组件 价格", "算力租赁", "低空经济 试点", "稀土 配额",
          "人形机器人 量产", "氢燃料电池", "半导体 设备 招标", "创新药 授权", "白酒 库存",
          "军工 订单 增长", "钠电 中试", "卫星 组网", "数据资产 入表"]
KWS_CF = ["钙钛矿 中试线", "虚拟电厂 试点", "合成生物 融资", "商业航天 发射", "脑机接口 获批",
          "超导 带材", "车路云 试点城市", "预制菜 国标", "培育钻石 价格", "光模块 1.6T",
          "可控核聚变 招标", "AI 服务器 出货", "绿电 直连", "存储 涨价"]
DAYS_TR = [4, 6, 9, 12, 18, 25, 35, 50, 70, 100]
DAYS_CF = [5, 7, 11, 16, 21, 28, 40, 55, 80, 120]
LIM_TR = [2, 4, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50]
LIM_CF = [3, 5, 7, 9, 11, 14, 18, 22, 28, 35, 45, 60]
CODES_TR = ["600111", "000651", "601988", "002594", "600276", "000725",
            "601012", "002714", "600030", "000596", "601155", "002352"]
CODES_CF = ["600346", "000708", "601919", "002415", "600588", "000538",
            "601601", "002027", "600023", "000858", "601088", "002032"]
IQS_TR = ["高股息 破净 央企", "PEG 小于1 且 ROE 高", "北向 连续 5 日 增持", "净利增速 超 30%",
          "研发 投入 占比 高", "存货 周转 加快", "破净 高分红", "股权激励 行权价 高",
          "限售股 解禁 前", "可转债 转股溢价 低", "基金 重仓 增持", "社保 新进"]
IQS_CF = ["自由现金流 为正", "毛利率 环比 改善", "应收账款 下降", "机构调研 密集",
          "商誉 占比 低", "次新股 换手 高", "大股东 增持 计划", "回购 注销 金额 大",
          "员工持股 完成", "量价齐升 突破", "缩量 回踩 均线", "行业 景气 上行"]

# ══════════════════════════════════════════════════════════════ 分类载荷（text → 标签）
HOLD_PAIRS = [
    ("原持仓 0 股，当日买入 1200 股，收盘持仓 1200 股。", "开仓"),
    ("原持仓 0 股，当日买入 300 股，收盘持仓 300 股。", "开仓"),
    ("原持仓 0 股，当日买入 8800 股，收盘持仓 8800 股。", "开仓"),
    ("原持仓 4500 股，当日买入 900 股，收盘持仓 5400 股。", "加仓"),
    ("原持仓 12000 股，当日买入 2600 股，收盘持仓 14600 股。", "加仓"),
    ("原持仓 7000 股，当日卖出 1500 股，收盘持仓 5500 股。", "减仓"),
    ("原持仓 26000 股，当日卖出 4000 股，收盘持仓 22000 股。", "减仓"),
    ("原持仓 9000 股，当日全部卖出，收盘持仓 0 股。", "清仓"),
    ("原持仓 3300 股，当日全部卖出，收盘持仓 0 股。", "清仓"),
    ("原持仓 0 股，当日买入 55 股，收盘持仓 55 股。", "开仓"),
    ("原持仓 15000 股，当日卖出 300 股，收盘持仓 14700 股。", "减仓"),
    ("原持仓 2100 股，当日买入 700 股，收盘持仓 2800 股。", "加仓"),
]
FACTOR_PAIRS = [
    ("依据龙虎榜机构席位净买入选股。", "资金面"),
    ("依据 MACD 金叉选股。", "价量"),
    ("依据业绩预告修正选股。", "事件面"),
    ("依据换手率与振幅选股。", "价量"),
    ("依据北向资金持仓变化选股。", "资金面"),
    ("依据 PE 分位数选股。", "基本面"),
    ("依据股东户数变化选股。", "基本面"),
    ("依据大宗交易折价率选股。", "资金面"),
    ("依据定增预案公告选股。", "事件面"),
    ("依据 RSI 超卖选股。", "价量"),
    ("依据解禁事件选股。", "事件面"),
    ("依据 ROE 与毛利率选股。", "基本面"),
    ("依据成交量突破选股。", "价量"),
    ("依据融资余额变化选股。", "资金面"),
]
SENT_PAIRS = [
    ("央行宣布下调存款准备金率 0.5 个百分点。", "利好"),
    ("该公司被交易所出具警示函。", "利空"),
    ("行业月度数据与上月持平。", "中性"),
    ("公司发布业绩预增公告。", "利好"),
    ("公司控股股东被立案调查。", "利空"),
    ("公司公告董事会换届完成。", "中性"),
    ("该公司获得大额政府补贴。", "利好"),
    ("公司核心产品被纳入集采。", "利空"),
    ("公司办公地址发生变更。", "中性"),
    ("公司签下大额海外订单。", "利好"),
    ("公司主要客户订单下滑。", "利空"),
    ("公司完成工商登记变更。", "中性"),
    ("该公司回购方案获股东大会通过。", "利好"),
    ("公司债券评级被下调。", "利空"),
]
GATE_PAIRS = [
    ("该因子的样本外 IC 为 -0.02，且已在灰名单内。", "拒绝"),
    ("该因子的样本外 IC 为 0.07，换手率达标。", "通过"),
    ("该因子在 3 个市场上符号一致且显著。", "通过"),
    ("该因子的回测收益全部来自单一异常日。", "拒绝"),
    ("该因子的经济逻辑无法解释。", "拒绝"),
    ("该因子的 ICIR 为 1.4，样本量充足。", "通过"),
    ("该因子与已有因子相关性 0.95。", "拒绝"),
    ("该因子通过了全部预注册闸门。", "通过"),
    ("该因子的数据存在前视偏差。", "拒绝"),
    ("该因子在样本外持续有效。", "通过"),
    ("该因子的交易成本吞掉了全部收益。", "拒绝"),
    ("该因子已通过多重检验校正。", "通过"),
]
# MA 规则（与 203 cl46/47/50 同构，标签词复用）
MA_PAIRS = [
    ("20 日线在 60 日线上方，两线斜率分别为 +0.4 与 +0.2", "上升"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.3 与 -0.1", "下降"),
    ("20 日线在 60 日线上方，两线斜率分别为 +0.5 与 -0.2", "震荡"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.4 与 +0.1", "震荡"),
    ("20 日线在 60 日线上方，两线斜率分别为 +0.6 与 +0.3", "上升"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.5 与 -0.2", "下降"),
    ("20 日线在 60 日线下方，两线斜率分别为 +0.3 与 +0.4", "震荡"),
    ("20 日线在 60 日线上方，两线斜率分别为 -0.1 与 +0.2", "震荡"),
    ("20 日线在 60 日线上方，两线斜率分别为 +0.7 与 +0.1", "上升"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.6 与 -0.4", "下降"),
    ("20 日线在 60 日线上方，两线斜率分别为 +0.2 与 -0.5", "震荡"),
    ("20 日线在 60 日线下方，两线斜率分别为 -0.2 与 +0.6", "震荡"),
]
# |t|<1 规则
TE_T_PAIRS = [("0.041", "3.20"), ("0.018", "2.45"), ("-0.007", "-0.63"), ("-0.055", "-2.80"),
              ("0.093", "1.15"), ("-0.012", "0.42"), ("0.033", "-2.10"), ("-0.026", "1.90"),
              ("0.077", "5.40"), ("-0.061", "-3.65"), ("0.004", "-0.35"), ("-0.089", "4.10")]
# 事件抽取（句子 → (event_type 逐字值, symbol)）
_EV_SPEC = [("拟回购不超过 {x} 亿元股份", "回购"), ("完成股份回购注销 {x} 万股", "回购注销"),
            ("披露 {y} 三季报", "财报披露"), ("收到交易所问询函", "问询函"),
            ("发布定增预案，募资 {x} 亿元", "定增"), ("有限售股 {x} 万股将于 {y} 解禁", "解禁"),
            ("拟每 10 股派现 {x} 元", "分红"), ("推出股权激励计划", "股权激励")]


def _ev_pool(codes, xs, ys):
    out = []
    for i, code in enumerate(codes):
        for j, (tpl, ev) in enumerate(_EV_SPEC):
            s = tpl.format(x=xs[(i + j) % len(xs)], y=ys[(i + j) % len(ys)])
            out.append((f"{code} {s}", ev, code))
    return out


EV_TR = _ev_pool(CODES_TR, ["2.4", "1.8", "3.1", "5.6"], ["2024-10-28", "2025-04-30", "2026-03-18"])
EV_CF = _ev_pool(CODES_CF, ["3.9", "0.7", "2.2", "6.3"], ["2024-11-15", "2025-05-09", "2026-01-22"])


def _pair_pool(items):
    """[(payload, label)] → (值列表, 查表)"""
    return [p for p, _ in items], {p: l for p, l in items}


def _lbl(labels, expect):
    return {"labels": list(labels), "expect": expect}


# ══════════════════════════════════════════════════════════════ 骨架族（train/confirm 双模板）
def families() -> list[dict]:
    F: list[dict] = []
    A = F.append

    # ── tool_call ─────────────────────────────────────────────────
    A(dict(sid="sk2_tc_news_days", type="tool_call",
           tr="帮我看下『{kw}』最近 {d} 天有哪些新闻。",
           cf="『{kw}』这 {d} 天的报道帮我找一下。",
           slots={"kw": KWS_TR, "d": DAYS_TR}, slots_cf={"kw": KWS_CF, "d": DAYS_CF},
           crit=lambda s: {"tool": "search_news", "args": {"keyword": s["kw"], "days": s["d"]}}))
    A(dict(sid="sk2_tc_policies_limit", type="tool_call",
           tr="列出最新政策，最多 {n} 条。",
           cf="最近的政策给我挑 {n} 条出来。",
           slots={"n": LIM_TR}, slots_cf={"n": LIM_CF},
           crit=lambda s: {"tool": "get_latest_policies", "args": {"limit": s["n"]}}))
    A(dict(sid="sk2_tc_related_limit", type="tool_call",
           tr="列出与 {code} 关联的股票，最多 {n} 只。",
           cf="{code} 的关联股票给我 {n} 只。",
           slots={"code": CODES_TR, "n": LIM_TR}, slots_cf={"code": CODES_CF, "n": LIM_CF},
           crit=lambda s: {"tool": "get_related_stocks", "args": {"symbol": s["code"], "limit": s["n"]}}))
    for ch, cn in (("report", "研报"), ("announcement", "公告"),
                   ("investor", "投资者关系问答"), ("news", "新闻")):
        A(dict(sid=f"sk2_tc_iwencai_{ch}", type="tool_call",
               tr="在问财里检索『{q}』的" + cn + "。",
               cf="问财：『{q}』的" + cn + "有哪些？",
               slots={"q": IQS_TR}, slots_cf={"q": IQS_CF},
               crit=(lambda c: (lambda s: {"tool": "search_iwencai",
                                           "args": {"query": s["q"], "channel": c}}))(ch)))
    A(dict(sid="sk2_tc_index_name", type="tool_call",
           tr="{nm}现在点位是多少？",
           cf="{nm}目前多少点？",
           slots={"nm": [p[0] for p in IDX_PAIRS]},
           crit=lambda s: {"tool": "query_index_data", "args": {"index_code": IDX2C[s["nm"]]}}))
    A(dict(sid="sk2_tc_index_name_days", type="tool_call",
           tr="{nm}近 {d} 个交易日的走势。",
           cf="看一下 {nm} 最近 {d} 个交易日。",
           slots={"nm": [p[0] for p in IDX_PAIRS], "d": DAYS_TR},
           slots_cf={"nm": [p[0] for p in IDX_PAIRS], "d": DAYS_CF},
           crit=lambda s: {"tool": "query_index_data",
                           "args": {"index_code": IDX2C[s["nm"]], "days": s["d"]}}))
    A(dict(sid="sk2_tc_mkt_days", type="tool_call",
           tr="近 {d} 个交易日 {code} 的行情。",
           cf="{code} 这 {d} 个交易日的日线。",
           slots={"code": CODES_TR, "d": DAYS_TR}, slots_cf={"code": CODES_CF, "d": DAYS_CF},
           crit=lambda s: {"tool": "query_market_data", "args": {"symbol": s["code"], "days": s["d"]}}))
    A(dict(sid="sk2_tc_news_cat", type="tool_call",
           tr="帮我筛出最近属于{cn}类的新闻。",
           cf="最近的{cn}类资讯给我看看。",
           slots={"cn": [p[0] for p in CAT_PAIRS]},
           crit=lambda s: {"tool": "get_recent_news",
                           "args": {"category": dict(CAT_PAIRS)[s["cn"]]}}))
    A(dict(sid="sk2_tc_news_limit", type="tool_call",
           tr="给我最近的 {n} 条新闻。",
           cf="新闻给我来 {n} 条。",
           slots={"n": LIM_TR}, slots_cf={"n": LIM_CF},
           crit=lambda s: {"tool": "get_recent_news", "args": {"limit": s["n"]}}))
    A(dict(sid="sk2_tc_iwq_stocks", type="tool_call",
           tr="按问财条件选出：『{q}』。",
           cf="用问财筛出『{q}』的股票。",
           slots={"q": IQS_TR}, slots_cf={"q": IQS_CF},
           crit=lambda s: {"tool": "query_iwencai_stocks", "args": {"query": s["q"]}}))
    A(dict(sid="sk2_tc_pf_status", type="tool_call",
           tr="我的仓位和收益现在是什么情况？",
           cf="当前账户持仓与盈亏如何？",
           slots={}, crit=lambda s: {"tool": "get_portfolio_status"}))
    A(dict(sid="sk2_tc_pf_hist", type="tool_call",
           tr="调出最近 {d} 天的账户净值记录。",
           cf="把 {d} 天以来的净值曲线拉给我。",
           slots={"d": DAYS_TR}, slots_cf={"d": DAYS_CF},
           crit=lambda s: {"tool": "get_portfolio_history", "args": {"days": s["d"]}}))
    A(dict(sid="sk2_tc_no_tool", type="tool_call",
           tr="{q}",
           cf="{q}",
           slots={"q": ["帮我数一下『量化』两个字一共几笔。", "现在几点？",
                        "把『仓』字拆成偏旁部首。", "给『牛市』配一个反义词。",
                        "这句话有几个逗号：买入，持有，卖出。", "算一下 7 乘 8 是多少。",
                        "把『放量』倒过来念。", "『涨停』两个字拼音怎么写？",
                        "帮我把这句话改成疑问句：今天大涨。", "数一数这句里有几个字。",
                        "『反弹』的近义词有哪些？", "把 2026 写成中文大写。"]},
           slots_cf={"q": ["给『止损』这两个字组个词。", "今天星期几？",
                           "『跌停』的拼音首字母是什么？", "这句话里有几个感叹号：涨了！跌了！",
                           "算一下 9 乘 7 等于多少。", "把『缩量』两个字倒过来。",
                           "给『熊市』找个反义词。", "帮我把这句改成陈述句：跌了吗？",
                           "数一数『每股收益』有几个字。", "把 12345 写成中文。",
                           "『回撤』的近义词是什么？", "把『横盘』拆成两个单字。"]},
           crit=lambda s: {"no_tool": True}))

    # ── classify ──────────────────────────────────────────────────
    p, m = _pair_pool(HOLD_PAIRS)
    A(dict(sid="sk2_cl_action", type="classify",
           tr="以下持仓变动应记为「开仓 / 加仓 / 减仓 / 清仓」中的哪一项？\n\"{p}\"",
           cf="根据持仓变化判断动作类型（「开仓 / 加仓 / 减仓 / 清仓」）：\n\"{p}\"",
           slots={"p": p}, crit=lambda s, m=m: _lbl(["开仓", "加仓", "减仓", "清仓"], m[s["p"]])))
    p, m = _pair_pool(FACTOR_PAIRS)
    A(dict(sid="sk2_cl_factor", type="classify",
           tr="下面这个选股依据属于「价量 / 基本面 / 资金面 / 事件面」的哪一类？\n\"{p}\"",
           cf="把该信号来源归类为「价量 / 基本面 / 资金面 / 事件面」：\n\"{p}\"",
           slots={"p": p}, crit=lambda s, m=m: _lbl(["价量", "基本面", "资金面", "事件面"], m[s["p"]])))
    p, m = _pair_pool(SENT_PAIRS)
    A(dict(sid="sk2_cl_sentiment", type="classify",
           tr="判断下列消息对相关标的是「利好 / 利空 / 中性」：\n\"{p}\"",
           cf="这条消息是「利好 / 利空 / 中性」中的哪一种？\n\"{p}\"",
           slots={"p": p}, crit=lambda s, m=m: _lbl(["利好", "利空", "中性"], m[s["p"]])))
    p, m = _pair_pool(GATE_PAIRS)
    A(dict(sid="sk2_cl_gate", type="classify",
           tr="该信号应当判「通过 / 拒绝」？\n\"{p}\"",
           cf="判断该信号是「通过」还是「拒绝」：\n\"{p}\"",
           slots={"p": p}, crit=lambda s, m=m: _lbl(["通过", "拒绝"], m[s["p"]])))
    p, m = _pair_pool(MA_PAIRS)
    _marule = ("规则：20 日均线位于 60 日均线上方且两线斜率同为正值 ⇒ 「上升」；"
               "位于下方且两线斜率同为负值 ⇒ 「下降」；其余 ⇒ 「震荡」。")
    _marule_cf = ("规则：若 20 日线在 60 日线上方且双斜率 > 0 则「上升」；"
                  "若在下方且双斜率 < 0 则「下降」；其他情形「震荡」。")
    A(dict(sid="sk2_cl_ma", type="classify",
           tr=_marule + "\n按上述规则，下列均线状态属于「上升 / 下降 / 震荡」中的哪一个？\n\"{p}\"",
           cf=_marule_cf + "\n据此判断「上升 / 下降 / 震荡」：\n\"{p}\"",
           slots={"p": p}, crit=lambda s, m=m: _lbl(["上升", "下降", "震荡"], m[s["p"]])))
    _trule = "规则：若 |t| 小于 1 则判「中性」，否则按 te_ex 的符号判「看多 / 看空」。"
    _trule_cf = "规则：|t| < 1 ⇒ 「中性」；否则 te_ex > 0 ⇒ 「看多」，te_ex < 0 ⇒ 「看空」。"
    A(dict(sid="sk2_cl_tsign", type="classify",
           tr=_trule + "\n按上述规则，te_ex = {te}、t = {t} 时应归为「看多 / 看空 / 中性」中的哪一个？",
           cf=_trule_cf + "\n已知 te_ex = {te}，t = {t}，结论是「看多 / 看空 / 中性」中的哪一个？",
           slots={"te": [a for a, _ in TE_T_PAIRS], "t": [b for _, b in TE_T_PAIRS]},
           crit=lambda s: _lbl(["看多", "看空", "中性"],
                               "中性" if abs(float(s["t"])) < 1
                               else ("看多" if float(s["te"]) > 0 else "看空"))))

    # ── extract ───────────────────────────────────────────────────
    A(dict(sid="sk2_ex_event", type="extract",
           tr="请从下面这句话中提取事件类型与证券代码。\n\"{p}\"",
           cf="下面这句里的事件类型和证券代码分别是什么？\n\"{p}\"",
           slots={"p": [t for t, _, _ in EV_TR]},
           slots_cf={"p": [t for t, _, _ in EV_CF]},
           crit=lambda s: {"fields": {"event_type": next(e for t, e, _ in EV_TR + EV_CF if t == s["p"]),
                                      "symbol": next(c for t, _, c in EV_TR + EV_CF if t == s["p"])}}))
    A(dict(sid="sk2_ex_index", type="extract",
           tr="提取指数代码与涨跌幅。\n\"{nm}今日上涨 {p}%。\"",
           cf="这句话里的指数代码和涨跌幅是多少？\n\"{nm}今日收涨 {p}%。\"",
           slots={"nm": [q[0] for q in IDX_PAIRS], "p": ["0.62", "1.28", "2.05", "-0.47",
                                                         "1.74", "-1.16", "0.93", "3.41"]},
           crit=lambda s: {"fields": {"index_code": IDX2C[s["nm"]], "change_pct": s["p"]}}))
    return F


# ══════════════════════════════════════════════════════════════ 造实例
def _build_side(fams: list[dict], key: str, per_type: dict[str, int]) -> list[dict]:
    tpl_key, slots_key = (("tr", "slots") if key == "train" else ("cf", "slots_cf"))
    out: list[dict] = []
    for typ, want in per_type.items():
        fs = [f for f in fams if f["type"] == typ]
        caps = {}
        for f in fs:
            sl = f.get(slots_key) or f["slots"]
            caps[f["sid"]] = len(G._combos({"slots": sl}, 4096))
        alloc = G._allocate(caps, want)
        got = 0
        for f in fs:
            sl = f.get(slots_key) or f["slots"]
            for sv in G._sample(G._combos({"slots": sl}, 4096), alloc[f["sid"]]):
                rec = {"id": f"{'tr2' if key == 'train' else 'cf'}_{typ[:2]}_{got + 1:04d}",
                       "type": typ, "input": f[tpl_key].format(**sv),
                       "criteria": f["crit"](sv), "skeleton_id": f["sid"], "slots": sv}
                out.append(rec)
                got += 1
        if got != want:
            raise SystemExit(f"⛔ {key}/{typ} 造出 {got} 条，需要 {want} 条")
    return out


# ══════════════════════════════════════════════════════════════ 判据
def _surface(t: dict) -> str:
    """J1 契约行（复用 v1 的口径，⛔ 不另立）。"""
    return G.contract_of(t["input"], t["type"])


def verify(items: list[dict], label: str, forbid: set[tuple[str, str]]) -> None:
    """① 好答案必绿（绿半边）② 契约行 ∉ forbid（203 + 已冻结的另一半）"""
    bad = []
    for t in items:
        ok, why = SCORERS[t["type"]](G.good_of(t), t["criteria"])
        if not ok:
            bad.append((t["id"], why))
    if bad:
        raise SystemExit(f"⛔ [{label}] 好答案不绿 {len(bad)} 条：{bad[:5]}")
    coll = [(t["id"], _surface(t)) for t in items if (t["type"], _surface(t)) in forbid]
    if coll:
        raise SystemExit(f"⛔ [{label}] 契约行撞了 {len(coll)} 条：{coll[:5]}")
    print(f"  [{label}] {len(items)} 条 · 好答案全绿 · 契约行零碰撞 ✓")


def _surfaces(items) -> set[tuple[str, str]]:
    return {(t["type"], _surface(t)) for t in items}


def contract_spec() -> dict:
    """Q2 的 `contract_spec_v2.json`：契约空间（registry 工具 + 标签/字段/代码映射）。"""
    import importlib
    reg = importlib.import_module("src.agent.tools.registry")
    tools = {}
    for s in reg.get_tool_registry().schemas():
        fn = s.get("function", s)
        props = (fn.get("parameters") or {}).get("properties") or {}
        tools[fn["name"]] = {"params": {k: {"type": v.get("type"),
                                            **({"enum": v["enum"]} if "enum" in v else {})}
                                        for k, v in props.items()},
                             "required": (fn.get("parameters") or {}).get("required") or []}
    return {"version": "mc4_contract_v2",
            "tools": tools,
            "labels": {"action": ["开仓", "加仓", "减仓", "清仓"],
                       "factor": ["价量", "基本面", "资金面", "事件面"],
                       "sentiment": ["利好", "利空", "中性"],
                       "gate": ["通过", "拒绝"],
                       "ma": ["上升", "下降", "震荡"],
                       "tsign": ["看多", "看空", "中性"]},
            "fields": ["event_type", "symbol", "index_code", "change_pct"],
            "code_map": {k: v for k, v in IDX_PAIRS},
            "category_enum": {k: v for k, v in CAT_PAIRS},
            "channel_enum": ["news", "report", "investor", "announcement"]}


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    # ⛔⛔ 2026-10-11 修缺陷：原实现写 `sort_keys=True` —— 与 v1 的写者
    #      （`_gen_mc4_corpus_v1.py:679`，**不排序**）口径不一致。它**递归**排序，
    #      把 `criteria`/`expect_values` 的键序改成字典序；而 `good_of()` 从它们
    #      **按键序**构造训练目标 `y_hard`，trainer 又用 `json.dumps(answer)`（不排序）
    #      ⇒ 盘上键序 == 训练目标键序 ⇒ v2 的 653 个多键目标 **100% 字典序**（v1 只有 12/410），
    #      模型学歪了键序约定（format 50/50 → 32/50，失败全是「丢首键」）。
    #      ⇒ 修复 = 与 v1 写者逐字同口径：`json.dumps(r, ensure_ascii=False)`。
    #      （`_sample`/`_allocate` 均确定性 ⇒ 重跑只改键序，⛔ 不改任何行的内容。）
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["spec", "confirm", "corpus"])
    a = ap.parse_args()
    fams = families()

    if a.mode == "spec":
        p = CVDIR / "contract_spec_v2.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(contract_spec(), ensure_ascii=False, indent=2, sort_keys=True),
                     encoding="utf-8", newline="\n")
        print("落盘:", p, p.stat().st_size, "bytes")
        return 0

    r203 = load_tasks(G.TC203)

    if a.mode == "confirm":
        conf = _build_side(fams, "confirm", {"tool_call": 132, "classify": 108, "extract": 48})
        verify(conf, "confirm", forbid=_surfaces(r203))
        _write_jsonl(CVDIR / "confirm_tasks.jsonl", conf)
        man = {"frozen_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "role": "confirm（round-33 Q3：203 降级 dev ⇒ 另建）",
               "n": len(conf), "sha256": _sha_file(CVDIR / "confirm_tasks.jsonl"),
               "forbidden_surfaces": "203 的契约行",
               "note": "本集在 corpus v2 生成【之前】冻结（round-33 Q3 的顺序要求）"}
        (CVDIR / "MANIFEST.json").write_text(
            json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        print("落盘:", CVDIR / "confirm_tasks.jsonl", "n =", len(conf))
        print("sha256 =", man["sha256"])
        return 0

    # mode == corpus
    conf_path = CVDIR / "confirm_tasks.jsonl"
    if not conf_path.exists():
        raise SystemExit("⛔ 先跑 --mode confirm 并冻结（round-33 Q3 的顺序要求）")
    man_c = json.loads((CVDIR / "MANIFEST.json").read_text(encoding="utf-8"))
    if man_c["sha256"] != _sha_file(conf_path):
        raise SystemExit("⛔ 确认集哈希与 MANIFEST 不符 ⇒ 拒绝在污染过的确认集上生成")
    conf = [json.loads(l) for l in conf_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    cover = _build_side(fams, "train", {"tool_call": 132, "classify": 108, "extract": 48})
    v1 = [json.loads(l) for l in V1_TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    forbid = _surfaces(r203) | _surfaces(conf)
    verify(cover, "cover", forbid=forbid)
    forbid_v1 = {(t["type"], _surface(t)) for t in v1}
    if forbid_v1 & {(t["type"], _surface(t)) for t in cover}:
        raise SystemExit("⛔ 覆盖层与语料 v1 的契约行有交集")

    corpus = v1 + cover
    for i, t in enumerate(corpus):                      # 重编号，保持唯一
        t["id"] = f"v2_{i:04d}"
    _write_jsonl(V2DIR / "tasks.jsonl", corpus)
    man = {"frozen_at": _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
           "composition": {"v1": len(v1), "cover": len(cover), "total": len(corpus)},
           "sha256": _sha_file(V2DIR / "tasks.jsonl"),
           "confirm_sha256": man_c["sha256"],
           "confirm_frozen_at": man_c["frozen_at"],
           "round33": "docs/audit-20261010/deepseek-mc4-round33-contract-coverage-20261010.md",
           "note": "覆盖层模板与 203 及确认集【双零碰撞】；契约值域(code_map/枚举/标签词)按 Q2(a) 故意复用"}
    (V2DIR / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2),
                                         encoding="utf-8", newline="\n")
    print("落盘:", V2DIR / "tasks.jsonl", "n =", len(corpus),
          f"(v1 {len(v1)} + cover {len(cover)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
