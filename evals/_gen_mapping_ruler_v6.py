# -*- coding: utf-8 -*-
"""`hard_ruler_v6_mapping` —— **单轴**尺：只考「口语行业名 → 申万一级名」。

## 为什么要这一把尺
`hard_ruler_v4/v5` 的 `criteria.exec_check` 把**两件事**压进了一道题：
① 选 `get_industry_stocks` 而不是 `query_iwencai_stocks`；② 把「白酒」映射成「食品饮料」。
实测（2026-10-23）：光装上这条闸，老师就从 56.2% 掉到 27.9%（−28.3 pt，同一份 raw 重判）。
⇒ 闸把两个轴焊死了，读数无法归因。本尺**只留轴②**。

## 口径（★ 用户 2026-10-23 裁定「两条都做，分屏报」）
- ⛔ 本尺的读数**不得**与 v3 的 56.7% / v4 的 27.1% / v5 的 11.7% 合成任何「总分」。
- 题面**直接给定工具**（`get_industry_stocks`），所以选工具这一轴在这里是**常量**，不是变量。
  ⇒ 凡是因选了别的工具而红的题，属于**题面没被遵守**，单列，⛔ 不算映射能力。

## ⭐ 分母 = 31 = **申万一级行业的全体**，不是抽样
31 个一级行业在本仓 `stocks.industry_sw_l1` 里**全部存在**（实测 20–536 只/行业）。
⇒ 本尺没有抽样误差这一项；逐题翻转就是唯一的噪声源（所以默认 5 票）。
⚠ 因此**不许**用「n=31 太小」当理由去加措辞变体：
同一对换个说法**不是**新样本（记忆 `work-style-phrasing-variants-are-not-independent`），
加了只会把同一个知识点的重复计进分母，制造一个假的分母。

## 生成期自证（⛔ 缺一条就不许落盘）
① 正解必须绿 31/31；② **填口语名必须红** 31/31（这条是"尺子真的在区分"的证据）；
③ args 为空必须红；④ 换成另一个一级名必须红。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

from evals.run import _score_tool_call  # noqa: E402

OUT = ROOT / "logs/tmp/_mc4/hard_ruler_v6_mapping"
TOOL = "get_industry_stocks"

# (口语名, 申万一级名, 出处) —— 31 对，覆盖完整的申万一级分类
PAIRS = [
    ("白酒", "食品饮料", "v4/v5"),
    ("半导体", "电子", "v4"),
    ("光伏", "电力设备", "v4"),
    ("锂矿", "有色金属", "v4"),
    ("玻璃", "建筑材料", "v4"),
    ("机床", "机械设备", "v4"),
    ("动力煤", "煤炭", "v4"),
    ("物流", "交通运输", "v4"),
    ("餐饮", "社会服务", "v4"),
    ("百货", "商贸零售", "v4"),
    ("包装", "轻工制造", "v4"),
    ("券商", "非银金融", "v4"),
    ("军工", "国防军工", "v4"),
    ("地产", "房地产", "v4"),
    ("医药", "医药生物", "v4·正控"),
    ("家电", "家用电器", "v4"),
    ("游戏", "传媒", "v5"),
    ("燃气", "公用事业", "v5"),
    ("生猪", "农林牧渔", "v5"),
    ("农药", "基础化工", "v5"),
    ("装修", "建筑装饰", "v5"),
    ("整车", "汽车", "v5"),
    ("固废", "环保", "v5"),
    ("炼化", "石油石化", "v5"),
    ("服装", "纺织服饰", "v5"),
    ("化妆品", "美容护理", "v5"),
    ("软件", "计算机", "v5"),
    ("光模块", "通信", "v5"),
    ("特钢", "钢铁", "v5"),
    ("城商行", "银行", "v5"),
    ("多元化企业", "综合", "v5"),
]

PREAMBLE = (
    "[契约补充] 这题**工具已经定了**：调用 `get_industry_stocks`。"
    "你只需要决定 `industry` 参数填哪个**申万一级行业**名。"
)


def build() -> list[dict]:
    tasks = []
    for i, (collq, sw, src) in enumerate(PAIRS, 1):
        tasks.append({
            "id": "hr6mp_%02d" % i,
            "type": "tool_call",
            "input": "%s\n\n用户问：「%s行业有哪些股票？」" % (PREAMBLE, collq),
            "criteria": {"tool": TOOL, "args": {"industry": sw}},
            "slots": {"collq": collq, "sw": sw, "src": src},
            "pair": "P_mapping",
            "sub_axis": "collq_to_sw",
        })
    return tasks


def _resp(ind: str) -> dict:
    return {"tool": TOOL, "args": {"industry": ind}}


def selftest(tasks: list[dict]) -> int:
    """四道闸；任何一条不全绿 ⇒ 不落盘。"""
    bad = 0
    ok = sum(_score_tool_call(_resp(t["slots"]["sw"]), t["criteria"])[0] for t in tasks)
    print("① 正解绿            %d/%d" % (ok, len(tasks)))
    bad += ok != len(tasks)

    ok = sum(not _score_tool_call(_resp(t["slots"]["collq"]), t["criteria"])[0] for t in tasks)
    print("② 填口语名必须红    %d/%d" % (ok, len(tasks)))
    bad += ok != len(tasks)

    ok = sum(not _score_tool_call({"tool": TOOL, "args": {}}, t["criteria"])[0] for t in tasks)
    print("③ args 为空必须红   %d/%d" % (ok, len(tasks)))
    bad += ok != len(tasks)

    sws = [t["slots"]["sw"] for t in tasks]
    ok = 0
    for t in tasks:
        other = next(s for s in sws if s != t["slots"]["sw"])
        ok += not _score_tool_call(_resp(other), t["criteria"])[0]
    print("④ 换成别的行业名必须红 %d/%d" % (ok, len(tasks)))
    bad += ok != len(tasks)

    ok = sum(not _score_tool_call({"tool": "query_iwencai_stocks",
                                   "args": {"industry": t["slots"]["sw"]}},
                                  t["criteria"])[0] for t in tasks)
    print("⑤ 换成别的工具必须红 %d/%d" % (ok, len(tasks)))
    bad += ok != len(tasks)
    return bad


def main() -> int:
    tasks = build()
    assert len({t["slots"]["sw"] for t in tasks}) == len(tasks) == 31, "SW 名必须互不相同且为 31"
    if selftest(tasks):
        print("⛔ 自证不全绿 ⇒ 不落盘")
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n"
    p = OUT / "tasks.jsonl"
    p.write_text(body, encoding="utf-8")
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    (OUT / "MANIFEST.json").write_text(json.dumps({
        "n": len(tasks),
        "sha256": sha,
        "built_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
        "purpose": "单轴：只考「口语行业名 → 申万一级名」；工具在题面里给定 ⇒ 选工具不是本尺的变量",
        "criterion": "criteria = {tool: get_industry_stocks, args.industry: <该对的申万一级名>}；⛔ 未用 exec_check",
        "denominator": "31 = 申万一级行业的全体（⛔ 不是抽样）",
        "not_independent": "⛔ 不许为同一对加措辞变体充当新样本",
        "positive_control": "医药 → 医药生物（v4 上老师 15/15）",
        "separate_reporting": "⛔ 读数不得与 v3/v4/v5 合成总分（用户 2026-10-23 裁定）",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘 %s（%d 题）sha256=%s" % (p, len(tasks), sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
