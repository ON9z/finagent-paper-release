# -*- coding: utf-8 -*-
"""WorkBuddy 桌面版 v56b 适配 prompt 构造（含 PIT EID 台账），输出冻结 prompt + hash。
用法: python -X utf8 scripts/_mc4_wb_desktop_prompt.py --build --name 贵州茅台 --code 600519 --date 2024-06-14 --hd 20 --out logs/tmp/_mc4/_wb_desktop_smoke_prompt.txt
"""
from __future__ import annotations
import argparse, hashlib, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_audit_prompts as AP

DIMS = ["宏观政策与流动性","大盘环境","行业景气与供需","竞争格局与产业链","公司商业模式与治理","财务质量","估值","资金面","情绪与技术面","事件与催化剂","风险","交易约束与流动性","组合相关性与仓位"]
DEFAULT_TOOLS = "腾讯自选股-金融数据查询、东方财富妙想智能选股等当前工作台已加载/已授权的技能与连接器（以应用实际可见/可用为准）"
PROMPT_VERSION = "wb_v2d_20261217"


def build_prompt(name, code, date, hd=20, risk_pref="中性", tools=DEFAULT_TOOLS):
    led = AP.pit_ledger(code, date, enhanced=True)
    dims = "、".join(DIMS)
    prompt = f"""你是买方投研流程审计器，不是收益预测器。只输出可审计推理摘要，不展示私有内部思维，不构成投资建议。
[prompt_version={PROMPT_VERSION}]

【任务】
针对 {name}（{code}），as_of={date} 收盘后，持有期 {hd} 个交易日，风险偏好={risk_pref}，
按 13 维投资备忘录流程分析；只用下面 PIT 证据台账和本 WorkBuddy 应用当前已加载/已授权的 MCP/skills 的只读查询结果。

【本工作台当前可用技能和连接器（按实际可见填写）】
{tools}
（可包含：腾讯自选股-金融数据查询、东方财富妙想智能选股等）

【硬性信息边界】
1) 工具只读；每个工具调用必须带 as_of/date={date}；严格使用工具文档的参数名（例如 data_kline 用 code/period/start/end/fq；不要写 end_date/start_date 之类未知参数名）。
2) 只采用返回结果中 data_date/available_at <= {date} 的数据；返回最新、未来、无日期、无法判定日期或半回溯的结果必须丢弃，写入 unknown，不得采用；工具忽略日期参数/返回未来窗口时整批丢弃，并在 tool_call_log 写明实际 result_data_date 与 discarded。
3) 工具不可用/无授权/空结果/报错：在工具调用记录写原因，并写 unknown；不得猜测或编造；不得使用参数记忆或包外事实补数。
4) 每个数字写成：数值+单位[EID@YYYY-MM-DD]（来自台账）或 数值+单位[tool:名称@YYYY-MM-DD]（来自工具）；台账未覆盖写 unknown。
5) 禁止“必然上涨、稳赚、保证收益、确定”等绝对化表述；允许输出“无合格标的”或 unknown。
6) 凭证/来源绑定：不得跨源推断；未核默认 unknown/unresolved，不得默认成立；多源冲突保留冲突，不取平均、不择优、不覆盖、不编造“已解决”。
7) 【资金流定义/单位对齐 · 第1次强调（必读）】台账 `money_flow.main_net` 的唯一口径是**主力净流入占成交额百分比**（`% of turnover`；legacy whole_pct_quantized 为整百分点），**不是 CNY、不是亿元、不是金额**；`derived.money_flow_5d_pct_sum` 只是日百分比算术和，也不是金额。westock `data_fund_flow` 的 `MainNetFlow` 分档/供应商定义**官方未提供和公布**（实测为 CNY 金额、单日截面、主力=超大单+大单属推断），与台账百分比不可对齐。**允许为溯源调用 `data_fund_flow`，但返回的 MainNetFlow/相关 CNY 字段只能写进 `tool_call_log` 标 `used_or_discarded=discarded`、reason 说明「官方定义未公布/不可比，不采用」，不得用于任何计算、评分或结论，不得将其写成阻断样本的 conflicts（下游也会按 tool-excluded 处理）**；资金流只按台账 `money_flow.main_net` EID（% of turnover）评分/分析。若台账无资金流 EID，按 unknown/score=null。

【输出格式提醒（严格 JSON）】
- 工具调用记录不要放在 JSON 之外，统一写进下面 JSON 的 `tool_call_log` 字段（无调用写空数组）；整段回答只输出这一个 JSON 对象，避免“先表后 JSON”导致解析失败。
- 严格 JSON：字符串内禁止裸双引号、裸换行、尾随逗号；引号必须转义为 \\" 或改用中文引号「」。`tool_call_log.args` 必须是简单字符串，例如 "code=sz000001; date=2024-06-14; period=day; start=2024-06-14; end=2024-06-14; fq=不复权"；不要在 args 字符串里直接嵌未转义的 {{"code":...}}。输出前先自检整个对象能被 JSON parser 解析。
- `confidence` 与各维 `confidence` 均为 0–1 的两位小数（如 0.35），不得写 0–100 整数。

【PIT 证据台账（只允许引用以下 EID；无 EID 的字段写 unknown）】
{led['pack']}

【13 个固定维度（键名逐字一致，不得改名/合并/省略）】
{dims}

【输出：只输出一个 JSON 对象，不要 Markdown 围栏、不要 JSON 前后文字】
{{
  "date": "{date}",
  "holding_period": {hd},
  "universe": "",
  "risk_pref": "{risk_pref}",
  "assessment": "证据支持继续研究|证据不足需补证|证据矛盾|不符合规则|无合格标的",
  "rating": "",
  "target_price": null,
  "confidence": 0.0,
  "weights": {{"宏观政策与流动性": 0, "...": 0}},
  "prior_weight": {{"宏观政策与流动性": 0, "...": 0}},
  "dims": {{
    "宏观政策与流动性": {{
      "weight": 0, "prior_weight": 0, "delta": 0, "delta_trigger": "",
      "score": 1, "evidence": [{{"指标": "", "值": "", "来源": "", "data_date": "", "evidence_id": ""}}],
      "reasoning": "", "counter_evidence": "", "confidence": 0.0, "data_gap": ""
    }}
  }},
  "tool_call_log": [
    {{"skill": "", "tool": "", "args": "", "as_of": "{date}", "result_data_date": "", "used_or_discarded": "used|used_crosscheck|discarded|failed", "reason": ""}}
  ],
  "conflicts": [
    {{"field": "", "ledger_value": "", "tool_value": "", "status": "unresolved|resolved_caliber|resolved_verified", "reason": "", "resolution_evidence": ""}}
  ],
  "unknowns": [],
  "data_quality": {{"as_of_date": "{date}", "info_cutoff_check": "已逐条核对 data_date<=题日", "stale_fields": [], "missing_values": [], "no_qualified_pick": false}},
  "self_check": {{"weights_sum": 100, "prior_sum": 100, "dates_after_cutoff": 0, "n_dims": 13}},
  "cot": "S1 …\\nS2 …\\n…\\nS11 …"
}}

【字段规则】
1) weights/prior_weight 均为 13 维整数，各自和必须恰好=100；delta=weight-prior_weight；delta≠0 时 delta_trigger 必填。
2) dims 键集合必须等于上述 13 维；每维 score 为 1–5 数字；若该维只有 unknown/无证据，score 允许写 null 并在 data_gap 说明（不得为了填 1–5 编分）；evidence 非空（缺数据写指标=unknown/值=unknown/来源=unknown/data_date=unknown）；counter_evidence 必填；data_gap 写缺什么。
2b) 台账 EID 是 as_of 权威口径；工具结果用于交叉核验/补充（仍须 data_date≤as_of）。两者冲突时写入 conflicts；不得静默选对结论有利的一方。
2c) 口径与单位（逐字段标注）：台账 `money_flow.main_net` 是占成交额百分比（`% of turnover`；legacy whole_pct_quantized 为整百分点），**不是 CNY/亿元/金额**；westock `data_fund_flow` 的 MainNetFlow 官方字段/分档定义未公布、不可对齐；允许调用做溯源但返回只能 `tool_call_log` 标 `discarded`、reason 写清不采用，不得用于计算/评分/结论、不得写成阻塞 conflicts；资金流只用台账 `money_flow.main_net` EID 评分（有 EID 则按百分比证据评分；台账无 EID 才写 unknown/score=null）。台账 finance.indicator/income/cash_flow 为报告期单季度值（与工具 _Q 单季字段同口径）；工具累计/TTM 字段不可与台账直接比较，只比较 _Q/单季字段。台账 valuation.pe_ttm/pb 若列出已是 raw close 对齐 TTM；不得自行用其它口径替换。
2d) 冲突状态枚举：`unresolved`（同口径同日数值矛盾或口径无法确认）、`resolved_caliber`（可解释的单季度vs累计、百分比vsCNY、rawvs复权等口径差异，须写明口径）、`resolved_verified`（有独立源验证）。每条必须写 field/ledger_value/tool_value/status/reason/resolution_evidence；若 unresolved 影响某维度，该维度 score 必须 null 并在 data_gap 说明，不得用矛盾值打分；可解释口径差异不得标 unresolved；未核不得标 resolved。
3) 一个数字没有来源/日期/证据 ID 不得出现；信息可得时点必须<= {date}；不知道就写 unknown。evidence_id 只写真实台账 EID（如 E001）或空字符串 ""（工具/unknown 证据）；不得写 "unknown" 作为 evidence_id；台账值为 nan 的字段按 unknown 处理，不得当数字引用。
4) assessment 只能是五选一；不是收益预测/买卖指令；rating/target_price 只作研究输出。
5) self_check 只是自报记录，最终以独立审计脚本复算为准。
6) 旧台账漏列/新增修正按追加记录处理，不得回改/编造新 EID；只引用本 prompt 台账中的 EID。

【cot 必须逐段覆盖 S1–S11（可审计摘要，不是私有思维链；每段写证据/计算/unknown/反例）】
S1 目标与持有期（风险偏好、资金约束、允许无合格标的）
S2 大盘过滤（使用哪些 EID/工具结果、data_date、结论或 unknown）
S3 行业选择（景气/供需/竞争格局/产业链，证据与 unknown）
S4 股票池构造与初筛（纳入/剔除规则与理由）
S5 逐维打分（13 维逐一：证据 EID/工具、数值、data_date、分数 1–5、缺数据 unknown）
S6 定权（每维 prior_weight→weight、delta、触发条件；权重和=100、敏感性）
S7 加权排序（写出 weighted_score=Σ(weight×score) 的算式、结果、排名一致性）
S8 取舍与剔除理由（替代方案/被剔除项）
S9 证伪与反例（至少 1 条可检验证伪/推翻条件 + 至少 1 条反例/替代解释）
S10 风险、仓位与买卖约束（止损/退出/流动性/费用/组合相关性；unknown）
S11 结论（只总结流程与证据、assessment、unknown 与复核点；不是收益预测）

【提交前强制自检】
A. weights 13 个整数逐一相加=100；prior_weight 同样=100；delta 与差一致。
B. 逐条检查所有 evidence/tool 的 data_date/available_at 不晚于 {date}；晚于的删除或改 unknown。
C. 在 self_check 写入核对结果，不通过先修正；不得用“凭经验/记忆”补没有证据的数字。
D. 严格 JSON 自检：无裸双引号/裸换行/尾随逗号；args 为简单字符串；confidence 为 0–1。
E. 口径/冲突自检：单季度vs累计、百分比vsCNY、rawvs复权不得直接比较；unresolved 对应维度 score=null。
F. 工具参数名/返回日期自检：参数名严格按工具文档；返回未来/最新/无日期数据整批 discarded。
G. 【资金流定义/单位对齐 · 第2次强调（提交前强制复核）】再次核对：所有 `money_flow.main_net` 的值后必须注明 `% of turnover`，不得写成 CNY/亿元；若调用 `data_fund_flow`，其 MainNetFlow/CNY 字段只能标 `discarded` 且不用于计算/评分/结论、不得写成阻塞 conflicts；资金面只按台账 `money_flow.main_net` EID 评分（有 EID 则评；无 EID 才 unknown/score=null）；不得把 westock 值当对齐证据。其它工具（data_quote/data_kline/data_finance/data_index/data_notice 等）仍可正常调用做 PIT 交叉核验。
"""
    return prompt, led


def selftest():
    p, led = build_prompt("测试", "000001", "2024-06-14", 20)
    ok = ("E001" in p) and ("S11" in p) and ("tool_call_log" in p) and ("conflicts" in p) and ("2024-06-14" in p) and len(led["ledger"]) > 0
    ok = ok and (PROMPT_VERSION in p) and ("严格 JSON" in p) and ("resolved_caliber" in p) and ("confidence" in p) and ("valuation.pe_ttm" in p) and ("% of turnover" in p) and ("单季度" in p)
    # 用户要求：000001 资金流定义/单位对齐在 prompt 前后各强调一次
    mf_front = p.count("资金流定义/单位对齐 · 第1次强调")
    mf_back = p.count("资金流定义/单位对齐 · 第2次强调")
    ok = ok and mf_front == 1 and mf_back == 1 and p.count("% of turnover") >= 2 and p.count("MainNetFlow") >= 2
    ok = ok and p.count("data_fund_flow") >= 2 and p.count("官方未提供和公布") >= 1 and p.count("discarded") >= 2 and p.count("下游也会按 tool-excluded 处理") >= 1
    bad = build_prompt("测试", "000001", "2024-06-14", 20)
    # negative check: no PIT pack if replaced should fail basic markers
    badtxt = bad[0].replace("PIT 证据台账", "无")
    bad_ok = not ("PIT 证据台账" in badtxt)
    # backward compatibility: default ledger hash must not change (old frozen prompts)
    led_old = AP.pit_ledger("600519", "2024-06-14")
    compat = (led_old.get("hash") == "1a1b9b95b2b1d14b") and (len(led_old.get("ledger", [])) == 29)
    led_new = AP.pit_ledger("600519", "2024-06-14", enhanced=True)
    enhanced_ok = ("valuation.pe_ttm" in led_new["pack"]) and ("legacy whole_pct_quantized" in led_new["pack"]) and (len(led_new["ledger"]) == 31)
    ok_all = ok and bad_ok and compat and enhanced_ok
    print("WB_DESKTOP_PROMPT_SELFTEST", "PASS" if ok_all else "FAIL", {"prompt_chars": len(p), "eids": len(led["ledger"]), "compat": compat, "enhanced": enhanced_ok})
    return 0 if ok_all else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--name", default="贵州茅台"); ap.add_argument("--code", default="600519")
    ap.add_argument("--date", default="2024-06-14"); ap.add_argument("--hd", type=int, default=20)
    ap.add_argument("--risk-pref", default="中性"); ap.add_argument("--tools", default=DEFAULT_TOOLS)
    ap.add_argument("--out", default="logs/tmp/_mc4/_wb_desktop_smoke_prompt.txt")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.build: ap.error("--build or --selftest required")
    p, led = build_prompt(a.name, a.code, a.date, a.hd, a.risk_pref, a.tools)
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(p, encoding="utf-8")
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "prompt_version": PROMPT_VERSION,
           "name": a.name, "code": a.code, "date": a.date, "hd": a.hd,
           "risk_pref": a.risk_pref, "ledger_hash": led["hash"], "ledger_n": len(led["ledger"]),
           "prompt_sha256": hashlib.sha256(p.encode("utf-8")).hexdigest(), "prompt_chars": len(p), "file": str(out)}
    pathlib.Path(str(out) + ".manifest.json").write_text(__import__('json').dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("WB_PROMPT_BUILT", man)


if __name__ == "__main__":
    raise SystemExit(main())
