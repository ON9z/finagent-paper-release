# -*- coding: utf-8 -*-
"""DeepSeek 可审计推理蒸馏 v3 Prompt/证据台账模块（2026-12-16 计划 v2）
- pit_ledger(code,date)：从本地只读 DB 生成带稳定 EID 的证据台账（PIT 口径：available_at<=as_of；raw 不复权优先；PE/PB 未核→unknown 不给 EID）
- AUDIT_SYSTEM / call1_prompt / call2_prompt：两步 Call1 证据/计算总账 JSON → Call2 S1–S11 分段审计摘要
旧 prompt_pro_json/prompt_pro_cot 保留为 legacy arm，不改旧冻结数据。
"""
from __future__ import annotations
import datetime, hashlib, json, pathlib, re, sqlite3, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DB = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

AUDIT_SYSTEM = (
    "你是投研流程审计器，不是收益预测器。你只输出可审计推理摘要（auditable reasoning summary），不是私有思维链，也不要展示内部思考过程。\n"
    "严格只使用用户给出的 PIT 证据台账（带 E001… 证据 ID）；不得引入包外事实，不得使用晚于 as_of 的信息。\n"
    "每个数字必须写成：数值+单位[EID@YYYY-MM-DD]；没有证据就写 unknown，并在 missing_evidence / unknown_flags 中列出缺什么。\n"
    "顺序必须是：证据事实 → 计算/校验 → 判断（assessment）→ 失效条件 → 反例/替代解释 → 结论。\n"
    "不得后置新增证据；Call2 不得引入 Call1 未锁定的 evidence_id，除非显式标 new_evidence 并停止等待复核。\n"
    "禁止“必然上涨、稳赚、确定、保证”等绝对词；不构成投资建议；允许 unknown 和拒绝给结论。\n"
    "assessment 只能是以下枚举之一：证据支持继续研究 / 证据不足需补证 / 证据矛盾 / 不符合规则 / 无合格标的；它不是收益预测，也不是买卖指令。\n"
    "输出必须严格符合给定 schema / 段标；不得合并、省略、改写数字和证据 ID。")
AUDIT_SYSTEM_HASH = hashlib.sha1(AUDIT_SYSTEM.encode("utf-8")).hexdigest()[:16]

UNKNOWN_NOTES = [
    "PE/PB/估值倍数：无 as-of 复权因子/口径未核 → unknown(unverified_calibre)",
    "宏观政策与流动性/行业景气/竞争格局/公司治理：数据源未提供 → unknown",
    "公告：apocdata_announcements 覆盖自 2026-05-18 起，此前 unknown",
]


def _next_day(dstr: str) -> str:
    return (datetime.date.fromisoformat(dstr) + datetime.timedelta(days=1)).isoformat()


def pit_ledger(code: str, date: str, enhanced: bool = False):
    """返回 dict: {code,date,ledger:[...], pack:str, hash:str, warnings:[...]}。
    只有可证明 as-of 可得/口径的字段给 EID；否则写 unknown（见 warnings）。
    enhanced=False 时逐字节保持旧版台账（历史冻结/旧 prompt 兼容）；
    enhanced=True 时追加经 raw-close 一致性验证的 valuation.pe_ttm/pb EID、
    更正 money_flow 百分比单位与 finance 单季度口径标注（WorkBuddy prompt v2 使用）。
    """
    con = sqlite3.connect(DB, uri=True)
    name = (con.execute("SELECT name FROM stocks WHERE code=?", (code,)).fetchone() or (code,))[0]
    ledger = []; warnings = []
    def add(field, value, unit, data_date, available_at, source, derivation="", accounting_basis=""):
        if value is None:
            return None
        eid = f"E{len(ledger)+1:03d}"
        rec = {"evidence_id": eid, "field": field, "value": value, "unit": unit,
               "data_date": data_date, "available_at": available_at, "source": source,
               "quote": str(derivation or f"{field}={value}"), "accounting_basis": accounting_basis or ""}
        ledger.append(rec)
        return eid
    # ---- raw market data ----
    rrows = con.execute("SELECT date,close,amount,change_pct,turnover FROM stock_daily WHERE code=? AND date<=? ORDER BY date DESC LIMIT 60", (code, date)).fetchall()
    if rrows:
        d0 = rrows[0]
        add("market.close_raw", float(d0[1]), "CNY/share", d0[0], d0[0], "stock_daily.close", f"收盘 {d0[1]}（不复权 raw）")
        add("market.change_pct_raw", d0[3], "%", d0[0], d0[0], "stock_daily.change_pct", f"涨跌 {d0[3]}%")
        add("market.amount_raw", d0[2], "CNY", d0[0], d0[0], "stock_daily.amount", f"成交额 {d0[2]}")
        add("market.turnover_raw", d0[4], "ratio", d0[0], d0[0], "stock_daily.turnover", f"换手 {d0[4]}（原表比例）")
        if len(rrows) > 5:
            r5 = round((d0[1] / rrows[5][1] - 1) * 100, 4)
            add("derived.r5_raw", r5, "%", d0[0], d0[0], "stock_daily.close 前复权禁用/raw 计算", f"近5日涨跌(raw)={r5}%")
        if len(rrows) > 20:
            r20 = round((d0[1] / rrows[20][1] - 1) * 100, 4)
            add("derived.r20_raw", r20, "%", d0[0], d0[0], "stock_daily.close raw 计算", f"近20日涨跌(raw)={r20}%")
        hi = max(r[1] for r in rrows); lo = min(r[1] for r in rrows)
        add("derived.high60_raw", float(hi), "CNY/share", d0[0], d0[0], "stock_daily.close raw 计算", f"近{len(rrows)}日最高 {hi}")
        add("derived.low60_raw", float(lo), "CNY/share", d0[0], d0[0], "stock_daily.close raw 计算", f"近{len(rrows)}日最低 {lo}")
    else:
        warnings.append("无行情数据：market.*=unknown")
    # ---- enhanced: verified raw-close-aligned valuation (independent baostock table) ----
    val_added = False
    if enhanced:
        vrow = con.execute("SELECT date,close,pe_ttm,pb FROM valuation_baostock_hist WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 1", (code, date)).fetchone()
        if vrow and rrows and vrow[0] == rrows[0][0] and abs(float(vrow[1]) - float(rrows[0][1])) < 1e-6 and vrow[2] is not None and vrow[3] is not None:
            add("valuation.pe_ttm", float(vrow[2]), "x", vrow[0], vrow[0],
                "valuation_baostock_hist (close=stock_daily.close raw)",
                f"PE(TTM)={vrow[2]}（close {vrow[1]} 与 raw close 一致）",
                accounting_basis="raw close 对齐; TTM; 与 stock_daily_qfq pe_ttm/pb 同值")
            add("valuation.pb", float(vrow[3]), "x", vrow[0], vrow[0],
                "valuation_baostock_hist (close=stock_daily.close raw)",
                f"PB={vrow[3]}（close {vrow[1]} 与 raw close 一致）",
                accounting_basis="raw close 对齐; 与 stock_daily_qfq pb 同值")
            val_added = True
        else:
            warnings.append("PE/PB: valuation_baostock_hist 无同日 raw-close 一致记录 → unknown(unverified_calibre)")
    # ---- finance_pit: conservative available_at = pubDate + 1 day (time unknown) ----
    suf = ".SH" if code.startswith("6") else ".SZ"
    fin_specs = [
        ("indicator", {"roe": "%", "net_profit_margin": "%", "gross_profit_margin": "%", "inc_revenue_year_on_year": "%", "inc_net_profit_year_on_year": "%", "eps": "CNY/share"}),
        ("income", {"operating_revenue": "CNY", "net_profit": "CNY", "np_parent_company_owners": "CNY"}),
        ("cash_flow", {"net_operate_cash_flow": "CNY"}),
    ]
    for table, keys in fin_specs:
        r = con.execute("SELECT statDate,pubDate,payload_json FROM finance_pit WHERE table_name=? AND code=? AND pubDate<=? ORDER BY pubDate DESC,statDate DESC LIMIT 1", (table, code + suf, date)).fetchone()
        if not r:
            warnings.append(f"finance.{table}: 无 pubDate<={date} 记录 → unknown")
            continue
        stat, pub, pj = r; avail = _next_day(pub)
        if avail > date:
            warnings.append(f"finance.{table}: latest pubDate={pub} available_at(+1d)={avail}>{date} → unknown")
            continue
        try:
            j = json.loads(pj)
        except Exception:
            continue
        for k, unit in keys.items():
            if k in j and j[k] is not None:
                basis = ("单季度（finance_pit payload；income/indicator 与工具 _Q 字段同口径；累计/TTM 不可直接比较）"
                         if enhanced else "finance_pit payload; 币种/口径未另核")
                add(f"finance.{table}.{k}", j[k], unit, pub, avail, f"finance_pit.{table} (statDate={stat})",
                    f"{k}={j[k]}（statDate {stat}; pubDate {pub}; 保守 available_at={avail}）", accounting_basis=basis)
    # ---- money flow latest 5 + sum ----
    if enhanced:
        mf_all = con.execute("SELECT date,main_net,super_large,large,medium,small FROM money_flow_daily WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 5", (code, date)).fetchall()
        mf = [(r[0], r[1]) for r in mf_all]
        if mf:
            for row in mf_all:
                dd, v = row[0], row[1]
                vals = row[1:6]
                whole = all(isinstance(x, (int, float)) and float(x).is_integer() for x in vals) and vals[3] == 0 and vals[4] == 0 and vals[0] == vals[1] + vals[2]
                unit = "% of turnover (legacy whole_pct_quantized)" if whole else "% of turnover (decimal_pct)"
                basis = "money_flow_daily; 占成交额百分比，不是 CNY；整百分点历史口径" if whole else "money_flow_daily; 占成交额百分比，不是 CNY"
                add(f"money_flow.main_net.{dd}", v, unit, dd, dd, "money_flow_daily.main_net (percent of turnover)",
                    f"{dd} 主力净额 {v}（占成交额百分比）", accounting_basis=basis)
            try:
                add("derived.money_flow_5d_pct_sum", round(sum(v for _, v in mf if v is not None), 2),
                    "sum of 5d daily pct (NOT weighted/amount)", date, date,
                    "money_flow_daily.main_net 5日百分比算术和",
                    "近5日主力净额日百分比算术和（不可当金额/加权净流入）",
                    accounting_basis="percent of turnover daily sum; 不可直接与工具 CNY 金额比较，也不等价于5日加权净占比")
            except Exception:
                pass
        else:
            warnings.append("money_flow: 无数据 → unknown")
    else:
        mf = con.execute("SELECT date,main_net FROM money_flow_daily WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 5", (code, date)).fetchall()
        if mf:
            for dd, v in mf:
                add(f"money_flow.main_net.{dd}", v, "DB原表单位(scale未核)", dd, dd, "money_flow_daily.main_net", f"{dd} 主力净额 {v}（原表单位）", accounting_basis="money_flow_daily; 单位口径未核")
            try:
                add("derived.money_flow_5d_sum", round(sum(v for _, v in mf if v is not None), 2), "DB原表单位(scale未核)", date, date,
                    "money_flow_daily.main_net 5日求和", "近5日主力净额合计")
            except Exception:
                pass
        else:
            warnings.append("money_flow: 无数据 → unknown")
    # ---- analyst rating counts 90d ----
    d90 = (datetime.date.fromisoformat(date) - datetime.timedelta(days=90)).isoformat()
    ar = con.execute("SELECT rating,COUNT(*) FROM analyst_rating WHERE code=? AND report_date<=? AND report_date>=? GROUP BY rating", (code, date, d90)).fetchall()
    if ar:
        add("derived.analyst_rating_counts_90d", json.dumps({k: v for k, v in ar}, ensure_ascii=False), "count", date, date,
            f"analyst_rating {d90}~{date}", f"近90日评级计数 {ar}")
    # ---- indices ----
    for icode, label in (("000001", "上证指数"), ("399006", "创业板指")):
        idx = con.execute("SELECT date,close,change_pct FROM index_daily WHERE code=? AND date<=? ORDER BY date DESC LIMIT 1", (icode, date)).fetchone()
        if idx:
            add(f"index.{icode}.close", idx[1], "index points", idx[0], idx[0], "index_daily.close", f"{label}({idx[0]}) 收盘 {idx[1]}")
            add(f"index.{icode}.change_pct", idx[2], "%", idx[0], idx[0], "index_daily.change_pct", f"{label} 涨跌 {idx[2]}%")
    # ---- announcements ----
    ann = con.execute("SELECT ann_date,title FROM apocdata_announcements WHERE symbol=? AND ann_date<=? ORDER BY ann_date DESC LIMIT 5", (code, date)).fetchall()
    if ann:
        for i, (ad, title) in enumerate(ann):
            av = _next_day(ad)
            if av <= date:
                add(f"announcement.{ad}.{i}", str(title)[:120], "text", ad, av, "apocdata_announcements", f"{ad} {str(title)[:80]}", accounting_basis="表覆盖2026-05-18起")
    else:
        warnings.append("公告：表覆盖从 2026-05-18 起，本日期之前无覆盖 unknown")
    # unverified / unavailable fields
    if enhanced:
        warnings.extend(UNKNOWN_NOTES[1:])
        if not val_added:
            warnings.append(UNKNOWN_NOTES[0])
    else:
        warnings.extend(UNKNOWN_NOTES)
    con.close()
    lines = [f"股票：{name}（{code}）；as_of：{date}（只用 as_of 及之前可得的证据；无 EID 的字段写 unknown）",
             f"PIT 证据台账（ledger_hash 待算；共 {len(ledger)} 条 EID；只能引用以下 EID，新增证据禁止）"]
    for e in ledger:
        basis = (f"; basis={e.get('accounting_basis')}" if enhanced and e.get('accounting_basis') else "")
        lines.append(f"- [{e['evidence_id']}@{e['data_date']}] {e['field']} = {e['value']}"
                     + (f" {e['unit']}" if e.get('unit') else "")
                     + f" (available_at={e['available_at']}; source={e['source']}{basis})")
    lines.append("【未提供/未核 fields（必须写 unknown，不得编造）】")
    for w in warnings:
        lines.append(f"- {w}")
    pack = "\n".join(lines)
    lh = hashlib.sha1(json.dumps(ledger, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    pack = pack.replace("ledger_hash 待算", f"ledger_hash={lh}")
    return {"code": code, "name": name, "date": date, "ledger": ledger, "pack": pack, "hash": lh, "warnings": warnings}


CALL1_SCHEMA_HINT = """只输出严格 JSON（不要 markdown fence/不要解释）：
{"question_id":"","as_of":"YYYY-MM-DD","pit_hash":"","evidence_ledger":[{"evidence_id":"E001","field":"","value":"","unit":"","data_date":"","available_at":"","source":"","quote":""}],"computation_ledger":[{"calc_id":"C001","formula":"","inputs":["E001"],"output":"","unit":"","rounding":"","recompute_rule":""}],"section_skeleton":{"S1":{"goal":"","evidence_ids":[],"unknown":[]},"S2":{},"S3":{},"S4":{},"S5":{"goal":"逐维打分需列出的维度","evidence_ids":[],"unknown":[]},"S6":{},"S7":{},"S8":{},"S9":{},"S10":{},"S11":{}},"invalidation_candidates":[""],"counterexample_candidates":[""]}
要求：只允许引用 PIT 台账中的 EID（不得编造/不得新增包外证据）；禁止在 Call1 写评级/买卖结论；无证据写 unknown；Section S1..S11 全部给出 goal/evidence_ids/unknown。"""


def call1_prompt(led: dict, question: str, question_id: str = "", risk_pref: str = "中性") -> str:
    return (f"【任务：Call1 证据/计算总账（只输出严格 JSON，不写长推理）】\n"
            f"question_id={question_id}; as_of={led['date']}; 股票：{led['name']}（{led['code']}）; 风险偏好={risk_pref}\n"
            f"题面：{question}\n\n{led['pack']}\n\n"
            + CALL1_SCHEMA_HINT + "\n"
            f"pit_hash 必须写 {led['hash']}。evidence_ledger 必须覆盖你将引用的所有 EID（value/data_date/available_at/source 从台账原样抄，不得改数字）。")


CALL2_SECTIONS = {
    "S1-S4": [
        ("S1", "目标与持有期（目标、持有期、风险偏好、资金约束、非目标=不是收益预测、允许无合格标的）"),
        ("S2", "大盘过滤（使用哪些 EID/data_date，结论/unknown）"),
        ("S3", "行业选择（景气/供需/竞争格局/产业链，证据 EID + unknown）"),
        ("S4", "股票池构造与初筛（纳入/剔除规则、理由、证据 EID）"),
    ],
    "S5": [
        ("S5", "逐维打分（13 维逐一；每一维含 dimension, score 1-5, scale, evidence_ids, formula/依据, data_date, missing；缺数据 unknown）"),
    ],
    "S6-S11": [
        ("S6", "定权（每一维 prior_weight→weight、delta、trigger 触发条件、权重和=100、敏感性）"),
        ("S7", "加权排序（写出 weighted_score = Σ(weight×score) 的算式/结果与排名一致性）"),
        ("S8", "取舍与剔除理由（保留/剔除/替代方案及证据 EID）"),
        ("S9", "证伪与反例（至少 1 条可检验失效条件 + 至少 1 条反例/替代解释）"),
        ("S10", "风险、仓位与买卖约束（止损/退出、流动性、费用、组合相关性；unknown）"),
        ("S11", "结论（只总结流程与证据、assessment 枚举、unknown 与复核点；不是收益预测）"),
    ],
}
SECTION_SCHEMA = """每段输出一个 JSON 对象（sections 数组），字段必须齐全：
{"section_id":"S1","objective":"","evidence_ids":["E001"],"data_dates":["YYYY-MM-DD"],"facts":["数值+单位[E001@YYYY-MM-DD] 的事实"],"calculations":[{"calc_id":"C001","formula":"","inputs":["E001"],"output":"","unit":""}],"assessment":"证据支持继续研究|证据不足需补证|证据矛盾|不符合规则|无合格标的","uncertainty":"","invalidation_conditions":["可检验的失效条件"],"alternatives_or_counterexamples":["反例/替代解释"],"unknown_flags":[""],"audit_notes":""}
硬要求：Call2 只能引用 Call1 已锁定/台账中的 EID；不得新增未锁定 EID（如必须新增须写 new_evidence 并停止等待复核）；不得合并/省略/改写数字和 EID；每个数字必须带 [EID@YYYY-MM-DD]；每段必须有 uncertainty 和至少 1 条 invalidation_condition；不得出现“必然上涨/稳赚/保证”等绝对词；不得写收益预测。"""


def call2_prompt(led: dict, question: str, call1_obj: dict, group: str, question_id: str = "", risk_pref: str = "中性") -> str:
    assert group in CALL2_SECTIONS
    secs = CALL2_SECTIONS[group]
    sec_list = "\n".join(f"- {sid}: {desc}" for sid, desc in secs)
    locked_ids = sorted({e.get("evidence_id") for e in (call1_obj.get("evidence_ledger") or []) if isinstance(e, dict) and e.get("evidence_id")})
    return (f"【任务：Call2 分段可审计推理摘要 · {group}（只输出严格 JSON 数组/对象，不要 markdown fence）】\n"
            f"question_id={question_id}; as_of={led['date']}; 股票：{led['name']}（{led['code']}）; 风险偏好={risk_pref}\n"
            f"题面：{question}\n\n"
            f"【Call1 总账摘要（只可引用其中 evidence_id）】\n{json.dumps(call1_obj, ensure_ascii=False)[:12000]}\n\n"
            f"【PIT 证据台账（按 EID）】\n{led['pack']}\n\n"
            f"本组必须逐段输出以下 section：\n{sec_list}\n\n"
            + SECTION_SCHEMA + "\n"
            "输出 JSON 形状：{\"question_id\":\"...\",\"as_of\":\"...\",\"sections\":[{\"section_id\":\"S1\",...}]}；"
            f"本组 locked_evidence_ids={locked_ids}。不得编造 EID；无证据写 unknown。")
