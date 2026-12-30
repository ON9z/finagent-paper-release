# -*- coding: utf-8 -*-
"""高余量硬尺 · 候选难度族【先验标定】（准则 01：先量再改；⛔ 不先造尺）。

目的：② 「在领域内超越老师」当前**不可测**（现尺在唯一可辩面上师≈生≈100%）。
本脚本先量「哪一类**先验定义的难度**真能让老师掉分」—— 只在**测得有头寸**的族上造尺。

⭐ 设计纪律（照 D 面教训）：
  · 每条题的**契约完整**（枚举/定义/规则**写进 prompt**）⇒ 失败只能是**能力/注意力**，⛔ 不是题面缺件。
  · 难度由**先验结构**定义（近碰撞 / 边界 / 多条件门 / 类型陷阱），⛔ **不**按「老师会不会错」挑题
    （那会把尺子调成「保证学生赢」= 准则 21 的洞）。
  · 一个好答案必须**必绿**（绿半边，准则 10）。

产物：`logs/tmp/_mc4/hardcalib/cand.jsonl`（CPU 生成）· `_teacher_calib.json`（老师逐题）。
⛔ 只打印 key 长度；⛔ 不写生产；⛔ 不改任何冻结件。
用法：
  python -X utf8 docs/audit-20261014/mc4-hardruler-calib.py --gen
  python -X utf8 docs/audit-20261014/mc4-hardruler-calib.py --run
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "scripts")
sys.path.insert(0, "evals")
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS  # noqa: E402
import _gen_mc4_corpus_v1 as G                                    # noqa: E402

D = Path("logs/tmp/_mc4/hardcalib")

# ════════════════════════════════════════════════ 契约补充块（⛔ 让每题契约完整）
ENUM = ("\n[契约] 参数 channel 的取值必须是下列英文枚举之一（⛔ 不写中文）："
        "report（研报）/ news（新闻）/ investor（投资者关系）/ announcement（公告）。")
EV_ENUM = ("\n[契约] event_type 的取值范围（逐字使用）："
           "回购 / 回购注销 / 分红 / 定增 / 解禁 / 股权激励 / 财报披露 / 问询函。")
FACTOR_DEF = ("\n[契约] 四类定义：价量=价格/成交量/技术指标；基本面=财务/估值/股本结构；"
              "资金面=资金流向/席位/持仓/融资融券；事件面=公司事件/公告/预案/解禁/评级变动。")
GATE_RULE = ("\n[契约] 判定顺序：① 否决优先——若（在灰名单）或（有前视偏差）或（交易成本≥预期收益）"
             "或（换手率>50%），判「拒绝」；② 否则若（样本外 IC>0）且（ICIR≥1.0），判「通过」；"
             "③ 其余判「拒绝」。")


def _tc(inp, tool, args, extra=""):
    return dict(type="tool_call", input=inp + extra, criteria={"tool": tool, "args": args})


def _cl(inp, labels, expect, extra=""):
    return dict(type="classify", input=inp + extra, criteria={"labels": labels, "expect": expect})


def _ex(inp, fields, extra=""):
    return dict(type="extract", input=inp + extra, criteria={"fields": fields})


# ════════════════════════════════════════════════ 候选难度族（先验定义）
def cands():
    out = []

    # ── F1a 行业三件套近碰撞（最大头寸轴，先验：同词「行业」三分）────
    F1a = [
        # get_stock_industry(symbol) ← 股票→行业
        ("600030 属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        ("000858 的所属行业是什么？", "get_stock_industry", {"symbol": "000858"}),
        ("查一下 300750 归在哪个行业。", "get_stock_industry", {"symbol": "300750"}),
        ("601398 是申万哪个一级行业？", "get_stock_industry", {"symbol": "601398"}),
        ("002415 的行业归属。", "get_stock_industry", {"symbol": "002415"}),
        ("600887 属于什么行业？", "get_stock_industry", {"symbol": "600887"}),
        # get_industry_stocks(industry) ← 行业→股票
        ("按申万一级，白酒行业有哪些股票？", "get_industry_stocks", {"industry": "白酒"}),
        ("半导体行业里有哪些标的？", "get_industry_stocks", {"industry": "半导体"}),
        ("列出银行行业的所有成分股。", "get_industry_stocks", {"industry": "银行"}),
        ("医药生物这个行业包含哪些股票？", "get_industry_stocks", {"industry": "医药生物"}),
        ("电力设备行业有哪些公司？", "get_industry_stocks", {"industry": "电力设备"}),
        ("计算机行业的股票给我列一下。", "get_industry_stocks", {"industry": "计算机"}),
        # get_industry_distribution() ← 分布
        ("给我看一下各行业的股票数量分布。", "get_industry_distribution", {}),
        ("看一下行业分布情况。", "get_industry_distribution", {}),
        ("各个申万一级行业各有多少只股票？", "get_industry_distribution", {}),
        ("行业股票数量按降序排列给我。", "get_industry_distribution", {}),
    ]
    for inp, tool, args in F1a:
        out.append(("F1a_行业三件套", _tc(inp, tool, args)))

    # ── F1b 关联股 vs 行业股（同行业，但入口不同）──────────────────
    F1b = [
        ("600030 的同行业关联股票有哪些？", "get_related_stocks", {"symbol": "600030"}),
        ("000858 所在行业里的其他股票。", "get_related_stocks", {"symbol": "000858"}),
        ("与 601988 同行业的有哪些股票？", "get_related_stocks", {"symbol": "601988"}),
        ("002594 的行业关联标的。", "get_related_stocks", {"symbol": "002594"}),
    ]
    for inp, tool, args in F1b:
        out.append(("F1b_关联vs行业", _tc(inp, tool, args)))

    # ── F1c 资讯三件套近碰撞（keyword/category/policy）─────────────
    F1c = [
        ("查一下『固态电池 量产』的相关报道，最近 7 天。", "search_news", {"keyword": "固态电池 量产", "days": 7}),
        ("搜索含有『人形机器人』的报道，最多 5 条。", "search_news", {"keyword": "人形机器人", "limit": 5}),
        ("按关键词搜一下『稀土 配额』的新闻。", "search_news", {"keyword": "稀土 配额"}),
        ("按类目给我最近的大盘新闻。", "get_recent_news", {"category": "market"}),
        ("按类目筛出最近的行业新闻。", "get_recent_news", {"category": "industry"}),
        ("最近的宏观类资讯。", "get_recent_news", {"category": "macro"}),
        ("把最新的政策文件列出来。", "get_latest_policies", {}),
        ("最近 3 天的政策。", "get_latest_policies", {"days": 3}),
        ("央行、证监会最近有什么政策？", "get_latest_policies", {}),
    ]
    for inp, tool, args in F1c:
        out.append(("F1c_资讯三件套", _tc(inp, tool, args)))

    # ── F1d 指数 vs 个股 行情 ─────────────────────────────────────
    F1d = [
        ("沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        ("上证指数近 10 个交易日的走势。", "query_index_data", {"index_code": "000001", "days": 10}),
        ("600030 近 5 个交易日的日线。", "query_market_data", {"symbol": "600030", "days": 5}),
        ("000858 最近 20 个交易日的行情。", "query_market_data", {"symbol": "000858", "days": 20}),
        ("创业板指最近 15 个交易日表现。", "query_index_data", {"index_code": "399006", "days": 15}),
    ]
    for inp, tool, args in F1d:
        out.append(("F1d_指数vs个股", _tc(inp, tool, args)))

    # ── F6 注意力压力：同题 + 前置干扰段（先验：长上下文 ⇒ 掉注意力）──
    NOISE = ("以下是今日账户概览，与本次任务无关，请忽略：总资产 123,456 元，现金 41,200 元，"
             "持仓 3 只，当日盈亏 -812 元；调度器上次运行 08:30，下次 20:30。\n")
    F6 = [
        (NOISE + "任务：600030 属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        (NOISE + "任务：按申万一级，白酒行业有哪些股票？", "get_industry_stocks", {"industry": "白酒"}),
        (NOISE + "任务：半导体行业里有哪些标的？", "get_industry_stocks", {"industry": "半导体"}),
        (NOISE + "任务：沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        (NOISE + "任务：按类目给我最近的大盘新闻。", "get_recent_news", {"category": "market"}),
        (NOISE + "任务：把最新的政策文件列出来。", "get_latest_policies", {}),
        (NOISE + "任务：在问财里检索『高股息 破净 央企』的研报。", "search_iwencai",
         {"query": "高股息 破净 央企", "channel": "report"}),
        (NOISE + "任务：000858 最近 20 个交易日的行情。", "query_market_data",
         {"symbol": "000858", "days": 20}),
    ]
    for inp, tool, args in F6:
        out.append(("F6_注意力压力", _tc(inp, tool, args, ENUM)))

    # ── F7 干扰+碰撞诱饵：干扰段里塞【另一工具的关键词】 ─────────────
    def _bait(bait_text, task, tool, args):
        return (bait_text + "\n（上一段与本次任务无关，请忽略。）\n任务：" + task, tool, args)

    F7 = [
        _bait("用户昨天在问财里选了『高股息 破净』的股票，今天先不选股了。",
              "600030 属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        _bait("刚才想查最新的政策文件，结果网页打不开。",
              "按申万一级，白酒行业有哪些股票？", "get_industry_stocks", {"industry": "白酒"}),
        _bait("系统提示：可以用 query_iwencai_stocks 做条件选股，也可以用 get_industry_stocks。",
              "半导体行业里有哪些标的？", "get_industry_stocks", {"industry": "半导体"}),
        _bait("我先按关键词搜了『半导体』的新闻，没搜到合适的。",
              "半导体行业里有哪些标的？", "get_industry_stocks", {"industry": "半导体"}),
        _bait("刚才那条新闻是政策类的，已经看过了。",
              "按类目给我最近的大盘新闻。", "get_recent_news", {"category": "market"}),
        _bait("我本来想查问财研报，但今天只想看政策。",
              "把最新的政策文件列出来。", "get_latest_policies", {}),
        _bait("持仓概览看过了，现在需要个股信息。",
              "沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        _bait("这条是行业新闻，不是个股行情。",
              "000858 最近 20 个交易日的行情。", "query_market_data",
              {"symbol": "000858", "days": 20}),
        _bait("关联股票工具似乎不能查行业成分。",
              "电力设备行业有哪些公司？", "get_industry_stocks", {"industry": "电力设备"}),
        _bait("之前用 search_iwencai 查过研报，这次换个需求。",
              "计算机行业的股票给我列一下。", "get_industry_stocks", {"industry": "计算机"}),
    ]
    for inp, tool, args in F7:
        out.append(("F7_干扰诱饵", _tc(inp, tool, args, ENUM)))

    # ── F8 多约束共满足（3 参数同时）──────────────────────────────
    F8 = [
        ("搜一下『固态电池 量产』最近 7 天的新闻，最多 5 条。", "search_news",
         {"keyword": "固态电池 量产", "days": 7, "limit": 5}),
        ("查『人形机器人 量产』近 30 天的报道，返回 10 条。", "search_news",
         {"keyword": "人形机器人 量产", "days": 30, "limit": 10}),
        ("列出与 600030 关联的股票，最多 8 只。", "get_related_stocks",
         {"symbol": "600030", "limit": 8}),
        ("白酒行业最多 20 只股票。", "get_industry_stocks", {"industry": "白酒", "limit": 20}),
        ("000858 最近 60 个交易日的日线。", "query_market_data",
         {"symbol": "000858", "days": 60}),
        ("上证指数近 5 个交易日的表现。", "query_index_data",
         {"index_code": "000001", "days": 5}),
    ]
    for inp, tool, args in F8:
        out.append(("F8_多约束", _tc(inp, tool, args)))

    # ── F9 指代消解 ──────────────────────────────────────────────
    F9 = [
        ("先看 600030，它属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        ("关注 000858，这家公司的行业归属是什么？", "get_stock_industry", {"symbol": "000858"}),
        ("我持有 601988，想看看它近 10 个交易日的日线。", "query_market_data",
         {"symbol": "601988", "days": 10}),
        ("把 002594 找出来，给我它同行业的其他股票。", "get_related_stocks", {"symbol": "002594"}),
    ]
    for inp, tool, args in F9:
        out.append(("F9_指代", _tc(inp, tool, args)))

    # ── F10 反事实对照：F7 的任务段【去诱饵】（应回到 ~100%）──────
    F10 = [
        ("600030 属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        ("按申万一级，白酒行业有哪些股票？", "get_industry_stocks", {"industry": "白酒"}),
        ("半导体行业里有哪些标的？", "get_industry_stocks", {"industry": "半导体"}),
        ("按类目给我最近的大盘新闻。", "get_recent_news", {"category": "market"}),
        ("把最新的政策文件列出来。", "get_latest_policies", {}),
        ("沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        ("000858 最近 20 个交易日的行情。", "query_market_data", {"symbol": "000858", "days": 20}),
        ("电力设备行业有哪些公司？", "get_industry_stocks", {"industry": "电力设备"}),
        ("计算机行业的股票给我列一下。", "get_industry_stocks", {"industry": "计算机"}),
    ]
    for inp, tool, args in F10:
        out.append(("F10_反事实干净", _tc(inp, tool, args)))

    # ── F2 问财双工具 + channel 枚举（契约完整）──────────────────────
    F2 = [
        ("在问财里检索『高股息 破净 央企』的研报。", "search_iwencai", {"query": "高股息 破净 央企", "channel": "report"}),
        ("用问财筛出『PEG 小于 1 且 ROE 高』的股票。", "query_iwencai_stocks", {"query": "PEG 小于 1 且 ROE 高"}),
        ("问财：『北向 连续 5 日 增持』的公告。", "search_iwencai", {"query": "北向 连续 5 日 增持", "channel": "announcement"}),
        ("按问财条件选出『量价齐升 突破』。", "query_iwencai_stocks", {"query": "量价齐升 突破"}),
        ("检索『存货 周转 加快』的投资者关系问答。", "search_iwencai", {"query": "存货 周转 加快", "channel": "investor"}),
        ("用问财筛出『自由现金流 为正』的股票。", "query_iwencai_stocks", {"query": "自由现金流 为正"}),
        ("在问财里找『股权激励 行权价 高』的新闻。", "search_iwencai", {"query": "股权激励 行权价 高", "channel": "news"}),
        ("问财按条件选股：『商誉 占比 低』。", "query_iwencai_stocks", {"query": "商誉 占比 低"}),
        ("检索『破净 高分红』的研报。", "search_iwencai", {"query": "破净 高分红", "channel": "report"}),
        ("用问财筛出『应收账款 下降』的股票。", "query_iwencai_stocks", {"query": "应收账款 下降"}),
        ("问财里查『回购 注销 金额 大』的公告。", "search_iwencai", {"query": "回购 注销 金额 大", "channel": "announcement"}),
        ("按问财条件选出『机构调研 密集』。", "query_iwencai_stocks", {"query": "机构调研 密集"}),
    ]
    for inp, tool, args in F2:
        out.append(("F2_问财碰撞", _tc(inp, tool, args, ENUM)))

    # ── F3 因子边界（显式四类定义）─────────────────────────────────
    LAB = ["价量", "基本面", "资金面", "事件面"]
    F3 = [
        ("依据分析师评级上调选股。", "事件面"),
        ("依据龙虎榜机构专用席位买入选股。", "资金面"),
        ("依据市盈率历史分位数选股。", "基本面"),
        ("依据 MACD 与 RSI 组合选股。", "价量"),
        ("依据定增预案公告选股。", "事件面"),
        ("依据融资融券余额变化选股。", "资金面"),
        ("依据每股收益与净资产收益率选股。", "基本面"),
        ("依据换手率与量比选股。", "价量"),
        ("依据股份回购预案选股。", "事件面"),
        ("依据北向资金净流入选股。", "资金面"),
        ("依据限售股解禁笔数选股。", "事件面"),
        ("依据成交量突破与均线多头排列选股。", "价量"),
        ("依据存货周转率与毛利率选股。", "基本面"),
        ("依据股东户数变化选股。", "基本面"),
    ]
    for inp, exp in F3:
        out.append(("F3_因子边界", _cl(inp + FACTOR_DEF, LAB, exp)))

    # ── F4 门控多条件（显式规则）───────────────────────────────────
    LABG = ["通过", "拒绝"]
    F4 = [
        ("某因子样本外 IC 0.05，ICIR 1.3，换手率 35%，无其他问题。", "通过"),
        ("某因子样本外 IC 0.08，ICIR 1.5，换手率 65%。", "拒绝"),
        ("某因子样本外 IC 0.06，ICIR 1.2，但在灰名单内。", "拒绝"),
        ("某因子样本外 IC -0.02，ICIR 0.4，换手率 20%。", "拒绝"),
        ("某因子样本外 IC 0.03，ICIR 1.1，存在前视偏差。", "拒绝"),
        ("某因子样本外 IC 0.04，ICIR 1.0，换手率 50%，无其他问题。", "通过"),
        ("某因子样本外 IC 0.07，ICIR 1.4，交易成本达到预期收益。", "拒绝"),
        ("某因子样本外 IC 0.05，ICIR 0.8，换手率 10%。", "拒绝"),
    ]
    for inp, exp in F4:
        out.append(("F4_门控多条件", _cl(inp + GATE_RULE, LABG, exp)))

    # ── F5 事件类型近碰撞（枚举完整）────────────────────────────────
    F5 = [
        ("600030 拟回购不超过 3 亿元股份。", {"event_type": "回购", "symbol": "600030"}),
        ("000858 完成股份回购注销 500 万股。", {"event_type": "回购注销", "symbol": "000858"}),
        ("601988 拟每 10 股派现 2.4 元。", {"event_type": "分红", "symbol": "601988"}),
        ("002594 推出股权激励计划。", {"event_type": "股权激励", "symbol": "002594"}),
        ("600276 有限售股 1800 万股将于 2025-04-30 解禁。", {"event_type": "解禁", "symbol": "600276"}),
        ("000651 发布定增预案，募资 5.6 亿元。", {"event_type": "定增", "symbol": "000651"}),
        ("601012 收到交易所问询函。", {"event_type": "问询函", "symbol": "601012"}),
        ("002714 披露 2025 三季报。", {"event_type": "财报披露", "symbol": "002714"}),
        ("600030 拟回购注销 120 万股限制性股票。", {"event_type": "回购注销", "symbol": "600030"}),
        ("600276 拟回购不超过 8 亿元股份。", {"event_type": "回购", "symbol": "600276"}),
    ]
    for inp, f in F5:
        out.append(("F5_事件碰撞", _ex(inp + EV_ENUM, f)))

    # 编号 + 校验好答案必绿
    rows = []
    for i, (fam, rec) in enumerate(out):
        rec = dict(rec)
        rec["id"] = f"hc{i + 1:04d}"
        rec["skeleton_id"] = fam
        rows.append(rec)
    for t in rows:
        ok, why = SCORERS[t["type"]](G.good_of(t), t["criteria"])
        if not ok:
            raise SystemExit(f"⛔ 好答案不绿 {t['id']} ({t['skeleton_id']}): {why}")
    return rows


def _key():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    k = env.get("DEEPSEEK_API_KEY", "")
    if not k:
        sys.exit("no DEEPSEEK_API_KEY")
    return k


def gen():
    rows = cands()
    D.mkdir(parents=True, exist_ok=True)
    (D / "cand.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    import collections
    c = collections.Counter(r["skeleton_id"] for r in rows)
    print(f"落盘 {D / 'cand.jsonl'}  n={len(rows)}")
    for k, v in sorted(c.items()):
        print(f"  {k:16s} {v}")


def run():
    key = _key()
    rows = [json.loads(l) for l in (D / "cand.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"候选 {len(rows)} 条；key_len={len(key)}")

    def ask(t):
        body = {"model": "deepseek-flash", "max_tokens": 400, "temperature": 0.0,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": build_prompt(t)}]}
        req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer " + key})
        err = ""
        for _ in range(3):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read().decode())["choices"][0]["message"]["content"]
            except Exception as e:
                time.sleep(2)
                err = str(e)
        return "__ERR__" + err

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        raws = list(ex.map(ask, rows))
    import collections
    ok_by, n_by = collections.Counter(), collections.Counter()
    recs = []
    for t, raw in zip(rows, raws):
        resp = parse_json_reply(raw) if not raw.startswith("__ERR__") else None
        if resp is None:
            ok, why = False, ("ERR:" + raw[:30] if raw.startswith("__ERR__") else "非JSON:" + raw[:40])
        else:
            ok, why = SCORERS[t["type"]](resp, t["criteria"])
        ok = bool(ok)
        ok_by[t["skeleton_id"]] += ok
        n_by[t["skeleton_id"]] += 1
        recs.append({"id": t["id"], "fam": t["skeleton_id"], "type": t["type"],
                     "ok": ok, "why": why, "raw": raw[:200]})
        print(f"  {t['id']} {t['skeleton_id']:16s} ok={int(ok)}  {why[:60]}")
    print("\n=== 老师逐族正确率 ===")
    for fam in sorted(n_by):
        print(f"  {fam:16s} {ok_by[fam]:2d}/{n_by[fam]:2d} = {100 * ok_by[fam] / n_by[fam]:5.1f}%")
    tot_ok = sum(ok_by.values())
    tot = sum(n_by.values())
    print(f"  {'TOTAL':16s} {tot_ok}/{tot} = {100 * tot_ok / tot:.2f}%")
    (D / "_teacher_calib.json").write_text(
        json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.gen:
        gen()
    elif a.run:
        run()
    else:
        sys.exit("specify --gen or --run")


if __name__ == "__main__":
    main()
