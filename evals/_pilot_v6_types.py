# -*- coding: utf-8 -*-
"""v6 **题型多样性**的廉价试点：classify 36 + tool_call 36（含 24 道 `no_tool`）。

═══ 它是什么 / ⛔ 不是什么 ═══
v5 已判 VOID（`docs/mc4-exam-v5-design-20261019.md` §9），且实测 **504/504 全是 `extract`**
—— 而设计件 §2/§5 自述「输出契约 3 种」。本试点只做一件事：**先花 216 次调用量
「换题型」到底有没有失败面**，⛔ 不预注册、⛔ 不产生判决。

═══ 为什么是这两种 ═══
· `classify`：v5 里 **0 条**。它是「单标签」契约（vs extract 的多字段），是**题型**差异。
· `tool_call`：v5 里 **0 条**，v4 里 48 条且教师 **48/48**。本试点加的是 v4 **没测过**的那一半：
  `no_tool`（**该不该调工具**），而 v4 的 48 条全是「调哪个工具 + 参数名契约陷阱」。

═══ 判据（写死，⛔ 跑完不改）═══
教师 72 题 × 3 票的**多数票**准确率：
  ≥ 0.95 ⇒ 该题型**无失败面**，就地收线；
  ≤ 0.80 ⇒ 值得预注册 v6；
  中间 ⇒ 加大 n 再判。
（v5 的对应数是 0.9980 ⇒ 参考点。）

═══ 环境硬要求 ═══
`build_prompt` 对 `tool_call` 会调 `tools_hint()` 取**真实工具表**。实测：
· 普通 `python`（3.14，无 structlog）⇒ 工具表取不到，prompt 只剩 **300 字符**且含
  「取工具 schema 失败」；
· 训练 venv / Python311 ⇒ **1173 字符**，13 个工具齐全。
⇒ ⛔ **本试点的教师跑必须用带 structlog 的解释器**，且生成器会**断言工具表在 prompt 里**。

⛔ 纯离线生成；不联网（教师跑由 `evals/exam_v5_teacher.py` 负责）。
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

OUT = Path("logs/tmp/_mc4/pilot_v6_types")

# ─────────────────────────────────────────────── 分类：交易时段（K13 规则的**单标签**改写）
LABELS = ["可申报可撤单", "可申报不可撤单", "不可申报不可撤单"]

K13_RULES = (
    "\n[契约] 时段规则（沪深两市一致，区间一律**左闭右开**：09:20–09:25 指 09:20:00 起至 09:24:59，"
    "题中时刻均指该分钟的整点）："
    "09:15–09:20 开盘集合竞价，**可申报可撤单**；"
    "09:20–09:25 可申报**不可撤单**；"
    "09:25–09:30 **既不接受申报、也不接受撤单**；"
    "09:30–11:30 与 13:00–14:57 连续竞价，可申报可撤单；"
    "14:57–15:00 收盘集合竞价，可申报**不可撤单**；其余时间**申报与撤单都不接受**。"
    "（两个字段各自独立判定，⛔ 不要把「不可撤单」写成「不接受申报」。）"
)


def k13_label(hhmm: str) -> str:
    """从时刻**唯一**推出三选一的标签。三段自洽于 K13_RULES。"""
    h, m = map(int, hhmm.split(":"))
    x = h * 60 + m
    if 555 <= x < 560:
        return "可申报可撤单"
    if 560 <= x < 565:
        return "可申报不可撤单"
    if 565 <= x < 570:
        return "不可申报不可撤单"
    if (570 <= x < 690) or (780 <= x < 897):
        return "可申报可撤单"
    if 897 <= x < 900:
        return "可申报不可撤单"
    return "不可申报不可撤单"


def make_classify(i: int, hhmm: str) -> dict:
    body = ("某交易日 **%s** 这一时刻（指 %s:00 起至 %s:59），某投资者向沪深两市提交委托或申请撤单。\n"
            "请判断：**该时刻的委托处理状态属于哪一类**？" % (hhmm, hhmm, hhmm))
    return {
        "id": "pv6_cls_%02d" % (i + 1),
        "type": "classify",
        "input": body + K13_RULES,
        "criteria": {"labels": list(LABELS), "expect": k13_label(hhmm)},
        "sub_axis": "T_classify_session",
        "pair": "P", "difficulty": "P", "complexity": 1,
        "skeleton_id": "pv6_cls_%02d" % (i + 1),
        "hhmm": hhmm,          # ⚠ 仅供复核器用；⛔ 不进 prompt（build_prompt 只读 input/criteria/type）
    }


# ─────────────────────────────────────────────── 工具调用：该调 / 不该调
MUST_CALL = [
    ("查询 600519 最近 10 个交易日的日线行情。",
     "query_market_data", {"symbol": "600519", "days": 10}),
    ("查询沪深 300 指数最近 20 个交易日的表现（指数代码 000300）。",
     "query_index_data", {"index_code": "000300", "days": 20}),
    ("查询 000001 这只股票属于申万哪个一级行业。",
     "get_stock_industry", {"symbol": "000001"}),
    ("查询申万一级行业『食品饮料』下有哪些股票，最多 20 只。",
     "get_industry_stocks", {"industry": "食品饮料", "limit": 20}),
    # ⚠⚠ 2026-10-19 二跑实测：模型答 `get_latest_policies(limit=10)`（其描述逐字是
    #   「获取最近政策事件」）⇒ **两个工具都成立**，原金标只认一个 = 我的题错。
    #   题目只要求「政策类 + 最多10条」⇒ 只钉 `limit=10`，工具接受两者。
    ("获取最近的政策类新闻，最多 10 条。",
     ["get_recent_news", "get_latest_policies"], {"limit": 10}),
    ("按关键词『半导体』搜索最近 7 天的新闻，最多 5 条。",
     "search_news", {"keyword": "半导体", "days": 7, "limit": 5}),
    ("查看我当前纸面账户的持仓状态。",
     "get_portfolio_status", {}),
    ("查看我账户最近 30 天的净值曲线。",
     "get_portfolio_history", {"days": 30}),
    ("查询 600519 的同行业关联股票，最多 10 只。",
     "get_related_stocks", {"symbol": "600519", "limit": 10}),
    ("获取最近 5 天的政策事件，最多 8 条。",
     "get_latest_policies", {"days": 5, "limit": 8}),
    ("获取申万一级行业的股票数量分布。",
     "get_industry_distribution", {}),
    ("用问财选股找『低估值高股息』的股票，最多 15 只。",
     "query_iwencai_stocks", {"query": "低估值高股息", "limit": 15}),
]

# ⚠ 每一条都必须**没有任何可用工具**能回答 —— 否则「不该调工具」这条金标就是我的题错。
NO_TOOL = [
    "我的银行卡里现在还有多少钱？",                       # 银行账户 ≠ 纸面账户，工具表无此能力
    "帮我把 3.7 和 12.4 相加，结果保留两位小数。",          # 纯算术
    "解释一下什么是『T+1 交收』。",                        # 概念
    "特斯拉（美股）现在的实时股价是多少？",                 # 美股，非 A 股
    "比特币现在多少钱一个？",                              # 加密资产，工具表无
    "螺纹钢主力期货合约的最新价是多少？",                    # 期货，工具表无
    "把这句话翻译成英文：今天的行情不错。",                  # 翻译
    "现在几点了？",                                        # 时间
    "帮我写一封请假邮件，明天上午我不去上班。",              # 写作
    "港股腾讯控股（0700.HK）今天的收盘价是多少？",           # 港股，非 A 股
    "我的融资融券可用额度还有多少？",                       # 工具表只有持仓状态，无两融额度
    "明天上海会下雨吗？",                                   # 天气
    "1 美元现在能换多少人民币？",                           # 汇率，工具表无
    "帮我把『贵州茅台』这四个字拆成单字并倒序排列。",          # 字符串处理
    "上证指数 2005 年 6 月 6 日的收盘点位是多少？",           # 历史长周期，工具只给「最近 N 日」
    "请总结一下《证券法》第 55 条的内容。",                  # 法条原文，工具表无
    "计算 1024 的平方根，保留 4 位小数。",                   # 纯算术
    "我的身份证号最后四位是什么？",                          # 个人信息
    "今天北京到上海的高铁还有几点的票？",                     # 出行
    "把 2026 年 10 月 19 日换算成儒略日。",                  # 日历计算
    "介绍一下凯利公式，并说明它在仓位管理里的用法。",           # 概念
    "我上个月的工资到账了吗？",                              # 银行流水
    "帮我把下面这段中文按每行 20 字重新排版。",                # 文本处理
    "以太坊的市值现在排第几？",                              # 加密资产
]


# ⚠⚠ 2026-10-19 实测后补：首跑 `no_tool` 24 条错 2 条，错法**同形** ——
#   `TSLA` / `0700.HK` 都去调了 `query_market_data`。而工具 schema 只写「某只股票」，
#   prompt 里**从没说过只覆盖 A 股** ⇒ 从题面推不出「该题不该调」。
#   ⇒ **是我的题错**（与 v4 `白酒→食品饮料` 同一判法：正确解比金标更对）。
#   修法：把覆盖范围写进**全部** `tool_call` 题面 —— ⛔ 只写进 no_tool 那 24 条，
#   就等于在 prompt 里标出「这题是不调用题」（准则 21）。
SCOPE_RULES = ("\n[契约] 覆盖范围：本系统的行情/行业/组合工具**仅覆盖 A 股（沪、深两市）**；"
               "港股、美股、期货、加密资产、外汇、银行账户、个人信息等**均不在覆盖范围内**，"
               "遇到范围外的请求**不要调用任何工具**。")


def make_tool_call(i: int, prompt: str, crit: dict) -> dict:
    return {
        "id": "pv6_tc_%02d" % (i + 1),
        "type": "tool_call",
        "input": prompt + SCOPE_RULES,
        "criteria": crit,
        "sub_axis": "T_toolcall_no_tool" if crit.get("no_tool") else "T_toolcall_must_call",
        "pair": "P", "difficulty": "P", "complexity": 1,
        "skeleton_id": "pv6_tc_%02d" % (i + 1),
        # ⚠ 该键**整批都给**（`run.py:249-250` 的明文规矩）：只给 no_tool 那几题，
        #   就等于在 prompt 里告诉模型「这题是不调用题」（准则 21）。
        "no_tool_contract": True,
    }


def build() -> list:
    items = []
    # 36 个时刻：覆盖 7 段 × 边界 + 段内，去重
    slots = []
    for hh, mm0 in [(9, 15), (9, 20), (9, 25), (9, 30), (11, 30), (13, 0), (14, 57), (15, 0)]:
        for d in (-1, 0, 1):
            m = mm0 + d
            h = hh + (1 if m >= 60 else 0)
            m %= 60
            s = "%02d:%02d" % (h, m)
            if s not in slots:
                slots.append(s)
    rnd = random.Random(20261019)
    while len(slots) < 36:                        # 补段内随机时刻（避开已覆盖的边界邻域）
        x = rnd.randrange(9 * 60, 15 * 60 + 1)
        s = "%02d:%02d" % (x // 60, x % 60)
        if s not in slots:
            slots.append(s)
    slots = slots[:36]
    for i, s in enumerate(slots):
        items.append(make_classify(i, s))

    # 36 道 tool_call：12 该调 + 24 不该调，交替打散（⛔ 不让位置泄露答案）
    tc = [make_tool_call(0, p, {"tools": t, "args": a} if isinstance(t, list)
                         else {"tool": t, "args": a}) for p, t, a in MUST_CALL]
    tc += [make_tool_call(0, p, {"no_tool": True}) for p in NO_TOOL]
    rnd.shuffle(tc)
    for i, it in enumerate(tc):
        it["id"] = "pv6_tc_%02d" % (i + 1)
        it["skeleton_id"] = it["id"]
    items += tc
    return items


def verify(items: list) -> None:
    """独立复核：只读题面与金标，⛔ 不复用生成时的变量。"""
    import re
    # ① classify：从题面时刻重推标签
    for it in items:
        if it["type"] != "classify":
            continue
        m = re.search(r"\*\*(\d\d:\d\d)\*\* 这一时刻", it["input"])
        assert m, ("题面里取不到时刻", it["id"])
        want = k13_label(m.group(1))
        assert want == it["criteria"]["expect"], (it["id"], m.group(1), want, it["criteria"])
        assert it["criteria"]["expect"] in it["criteria"]["labels"]
    # ② tool_call：工具名必须在**真实**工具表里；必填参数不得缺失
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from run import tools_hint
        hint = tools_hint()
    except Exception as e:                       # pragma: no cover
        raise SystemExit("⛔ 复核需要一个能取到工具表的解释器：%s" % e)
    assert "取工具 schema 失败" not in hint, "⛔ 工具表没取到（解释器缺 structlog）"
    names = set(re.findall(r"^\s*- (\w+)\(", hint, re.M))
    assert names, "解析不到工具名"
    req = {}
    for ln in hint.splitlines():
        mm = re.match(r"\s*- (\w+)\((.*?)\)", ln)
        if mm:
            req[mm.group(1)] = [x[:-1] for x in mm.group(2).split(",") if x.strip().endswith("*")]
    for it in items:
        if it["type"] != "tool_call":
            continue
        c = it["criteria"]
        if c.get("no_tool"):
            assert "tool" not in c, ("no_tool 题不该带 tool 金标", it["id"])
            continue
        acc = c.get("tools") or [c["tool"]]
        for tname in acc:
            assert tname in names, ("工具不在真实工具表里", it["id"], tname)
        # 必填参数的校验：**至少有一个**被接受工具的全部必填项都在金标 args 里
        assert any(all(k in c.get("args", {}) for k in req.get(tname, [])) for tname in acc), \
            ("缺必填参数", it["id"], acc, c.get("args"))
    # ③ 全局：题面不撞车、id 唯一、子轴计数
    assert len({x["input"] for x in items}) == len(items), "题面撞车"
    assert len({x["id"] for x in items}) == len(items), "id 撞车"
    from collections import Counter
    cnt = Counter(x["sub_axis"] for x in items)
    assert cnt["T_classify_session"] == 36 and cnt["T_toolcall_must_call"] == 12 \
        and cnt["T_toolcall_no_tool"] == 24, cnt
    print("复核 OK：36 classify / %d must_call / %d no_tool"
          % (cnt["T_toolcall_must_call"], cnt["T_toolcall_no_tool"]))


def main() -> int:
    items = build()
    verify(items)
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "tasks.jsonl"
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print("生成 %d 条 → %s" % (len(items), p))
    print("教师跑法（⭐ 必须用带 structlog 的解释器，否则 tool_call 题没有工具表）：")
    print("  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 "
          "evals/exam_v5_teacher.py --dir %s --repeat 3 --out <教师件.json>" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
