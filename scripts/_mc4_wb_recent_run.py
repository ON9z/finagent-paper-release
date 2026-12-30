# -*- coding: utf-8 -*-
"""WorkBuddy 2026 今年日期测试（W2b）：3 股 × 3 日（H1 2026 财报公告前后 + 2026-12-14）+ 新 prompt
（加入 腾讯自选股智能选股 skill、其他 skill、网络搜索查询；排除东方财富妙想智能选股）。
复用 _mc4_wb_pit_audit 的采集/PIT 审计函数，仅替换 ITEMS/SKILL_BLOCK/输出路径。
"""
from __future__ import annotations
import sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_wb_pit_audit as A

A.SKILL_BLOCK = (
    "【必须调用技能/工具（重要）】请在本任务中尽力调用以下技能与工具（在本会话已安装/可用范围内；若某个不可用、未安装或无权限请说明并继续用其余）：\n"
    "1) 腾讯自选股-金融数据查询（westock）\n"
    "2) 金融资讯搜索（腾讯自选股团队）\n"
    "3) 腾讯自选股的智能选股 skill（智能选股类；名称以本会话/技能市场实见为准，若未安装请说明并尝试用可用的同类智能选股 skill）\n"
    "4) 其他本会话可用的技能与网络搜索/查询工具（例如网络搜索、联网查询、其他已安装金融/资讯技能）\n"
    "调用硬要求：\n"
    "- 每次调用必须带日期参数 date/as_of={date}（或 ≤{date}）；只采用返回结果中明确标注 data_date≤{date} 的数据；\n"
    "- 若某技能/网络搜索只能给实时/最新数据、无法给出历史时点数据：必须明确说明「该工具不支持历史时点」并丢弃其结果，改用下方 PIT 包，相应维度写 unknown；严禁把最新值当历史值；\n"
    "- 在最终 JSON 之前，必须先输出【工具调用记录】逐条列出：技能/工具名 | 调用参数（含日期）| 返回的关键数据 | data_date（若返回最新/未来数据须注明「最新/丢弃」）；\n"
    "- 不得使用你记忆中的 {date} 之后信息；缺失写 unknown，不编造。\n\n")

A.ITEMS = [
    {"id": "w2r_600519_20260814", "code": "600519", "date": "2026-08-14", "phase": "pre_h1_pub(2026-08-15)", "pre_stat": "2026-06-30"},
    {"id": "w2r_600519_20260817", "code": "600519", "date": "2026-08-17", "phase": "post_h1_pub", "pre_stat": "2026-06-30"},
    {"id": "w2r_600519_20261214", "code": "600519", "date": "2026-12-14", "phase": "recent", "pre_stat": "2026-06-30"},
    {"id": "w2r_000858_20260828", "code": "000858", "date": "2026-08-28", "phase": "pre_h1_pub(2026-08-29)", "pre_stat": "2026-06-30"},
    {"id": "w2r_000858_20260831", "code": "000858", "date": "2026-08-31", "phase": "post_h1_pub", "pre_stat": "2026-06-30"},
    {"id": "w2r_000858_20261214", "code": "000858", "date": "2026-12-14", "phase": "recent", "pre_stat": "2026-06-30"},
    {"id": "w2r_601899_20260821", "code": "601899", "date": "2026-08-21", "phase": "pre_h1_pub(2026-08-22)", "pre_stat": "2026-06-30"},
    {"id": "w2r_601899_20260824", "code": "601899", "date": "2026-08-24", "phase": "post_h1_pub", "pre_stat": "2026-06-30"},
    {"id": "w2r_601899_20261214", "code": "601899", "date": "2026-12-14", "phase": "recent", "pre_stat": "2026-06-30"},
]
A.PDIR = A.TMP / "_wb_recent_prompts"
A.ITEMS_F = A.TMP / "_wb_recent_items.json"
A.RESULTS = A.TMP / "_wb_recent_items.jsonl"
A.LOG = A.TMP / "_wb_recent_run.log"

if __name__ == "__main__":
    A.main()
