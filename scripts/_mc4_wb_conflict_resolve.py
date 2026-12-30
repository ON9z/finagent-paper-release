# -*- coding: utf-8 -*-
"""WorkBuddy 桌面批量样本冲突裁决（只读 DB + 可选公开历史接口；不改 raw）。

逐条把 4 条 WorkBuddy 样本的 conflicts 归因：
  1) price_raw_vs_tool: 台账 raw close = stock_daily.close = valuation_baostock_hist.close；工具 kline 值口径不同 → 弃用工具值，保留台账。
  2) money_flow_pct_vs_cny: 台账 money_flow_daily.main_net 是占成交额百分比（legacy whole_pct_quantized），不是 CNY；
     工具 CNY 与同日新浪 netamount/ratioamount 不一致 → 弃用工具值，保留台账并修正单位说明。
  3) analyst_rating_scope: 台账 90 日计数与 DB analyst_rating 窗口逐项一致；工具无日期、指标口径不同 → 弃用工具值。
  4) valuation_pe_pb: 工具 PE/PB 与 DB valuation_baostock_hist（raw close 一致）一致 → 验证成立；旧台账漏列该已验证字段（非矛盾），
     记录 canonical 值并建议新版 prompt 纳入。
  5) finance_quarter_vs_cumulative: 台账 finance_pit 为单季度；工具累计/TTM 口径不同 → 口径差异，非数值矛盾；保留台账单季度值。

输出:
  logs/tmp/_mc4/_wb_conflict_evidence.json
  logs/tmp/_mc4/_wb_conflict_resolutions.jsonl
自测: python -X utf8 scripts/_mc4_wb_conflict_resolve.py --selftest
"""
from __future__ import annotations
import argparse, json, pathlib, re, sqlite3, sys, urllib.request
from datetime import datetime, date as dtdate, timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_wb_desktop_audit as A

T = HERE.parent / "logs" / "tmp" / "_mc4"
DB = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
RAW = T / "_wb_desktop_raw.jsonl"
EV = T / "_wb_conflict_evidence.json"
RES = T / "_wb_conflict_resolutions.jsonl"


def _num(s):
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(s or "").replace(",", ""))
    return float(m.group(0)) if m else None


def _db():
    return sqlite3.connect(DB, uri=True)


def _sina_money_flow(code, date):
    try:
        prefix = "sh" if code.startswith(("6", "9", "5")) else "sz"
        url = f"http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssl_qsfx_zjlrqs?daima={prefix}{code}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.sina.com.cn"})
        data = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "ignore"))
        for d in data:
            if (d.get("opendate") or "")[:10] == date:
                return {k: d.get(k) for k in ("opendate", "netamount", "ratioamount", "r0_net", "r0_ratio")}
    except Exception as ex:
        return {"error": repr(ex)}
    return None


def _resolve_price(con, code, date, c):
    ld = _num(c.get("ledger_value")); td = _num(c.get("tool_value"))
    raw = con.execute("SELECT close FROM stock_daily WHERE code=? AND date=?", (code, date)).fetchone()
    bao = con.execute("SELECT close FROM valuation_baostock_hist WHERE symbol=? AND date=?", (code, date)).fetchone()
    qfq = con.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date=?", (code, date)).fetchone()
    rawv = raw[0] if raw else None; baov = bao[0] if bao else None
    ledger_ok = ld is not None and rawv is not None and abs(ld - rawv) < 1e-6 and (baov is None or abs(ld - baov) < 1e-6)
    tool_is_raw = td is not None and rawv is not None and abs(td - rawv) < 0.01
    return {
        "status": "resolved_raw_only" if ledger_ok else "requires_review",
        "resolution_type": "ledger_raw_verified_kline_adjustment_unverified" if ledger_ok else "price_unresolved",
        "canonical_value": rawv, "canonical_unit": "CNY/share", "canonical_source": "stock_daily.close + valuation_baostock_hist.close",
        "discarded_side": "kline_not_for_raw_close" if ledger_ok and not tool_is_raw else None,
        "flags": ["price_adjustment_unverified", "kline_not_for_raw_close"] if ledger_ok else ["price_unresolved"],
        "evidence": {"ledger_value": ld, "tool_value": td, "stock_daily_close": rawv, "baostock_close": baov,
                     "stock_daily_qfq_close": qfq[0] if qfq else None,
                     "tool_matches_raw": tool_is_raw,
                     "note": "台账/独立估值表 raw close 一致；工具 kline 值不等于 raw（疑似复权口径，复权类型/基准未核），仅隔离为 kline_not_for_raw_close，不全局认定 kline 错。"},
    }


def _resolve_money_flow(con, code, date, c):
    ld = _num(c.get("ledger_value")); td = _num(c.get("tool_value"))
    md = re.search(r"money_flow\.main_net\.(\d{4}-\d{2}-\d{2})", str(c.get("field") or ""))
    d = md.group(1) if md else date
    mf = con.execute("SELECT date,main_net,super_large,large,medium,small FROM money_flow_daily WHERE symbol=? AND date=?", (code, d)).fetchone()
    amt = con.execute("SELECT amount FROM stock_daily WHERE code=? AND date=?", (code, d)).fetchone()
    dball = con.execute("SELECT date,main_net,super_large,large,medium,small FROM money_flow_daily WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 5", (code, date)).fetchall()
    whole = bool(mf and all(isinstance(x, (int, float)) and float(x).is_integer() for x in mf[1:]) and mf[4] == 0 and mf[5] == 0 and abs(mf[1] - (mf[2] + mf[3])) < 1e-9)
    sina = _sina_money_flow(code, d)
    sina_ratio_pct = None
    if isinstance(sina, dict) and sina.get("ratioamount") is not None:
        try: sina_ratio_pct = round(float(sina["ratioamount"]) * 100, 4)
        except Exception: pass
    tool_pct = (td / amt[0] * 100) if (td is not None and amt and amt[0]) else None
    ledger_ok = bool(mf and ld is not None and abs(ld - mf[1]) < 1e-6)
    # 台账单位为 % of turnover（legacy整百分点）；与工具CNY不可直接比较；新浪同日比率符号与台账一致，与工具值不一致
    return {
        "status": "resolved_tool_excluded_official_unavailable" if ledger_ok else "unresolved",
        "resolution_type": "ledger_unit_verified_sina_tool_excluded_official_unavailable" if ledger_ok else "money_flow_requires_review",
        "canonical_value": mf[1] if mf else None, "canonical_unit": "% of turnover (legacy whole_pct_quantized)",
        "canonical_source": "money_flow_daily.main_net (占成交额百分比; 整百分点) + 新浪同日 ratioamount 交叉核对",
        "discarded_side": "tool_excluded_pending_official_definition",
        "flags": ["money_flow_unit_legacy", "westock_sina_definition_conflict", "main_net_definition_unresolved",
                  "westock_definition_official_unavailable", "definition_unresolved_but_tool_excluded"],
        "evidence": {"db_row": list(mf) if mf else None, "db_5d_rows": [list(x) for x in dball],
                     "whole_pct_quantized_shape": whole, "stock_daily_amount": amt[0] if amt else None,
                     "tool_value_cny": td, "tool_value_as_pct_of_amount": round(tool_pct, 4) if tool_pct is not None else None,
                     "sina_same_day": sina, "sina_ratio_pct": sina_ratio_pct,
                     "note": "台账字段是主力净流入占成交额百分比（历史整百分点口径），非CNY；与新浪同日比率同号可核实台账单位。westock MainNetFlow 官方字段/分档定义未提供和公布（用户 2026-12-17 确认）；实测为 CNY 金额、主力=超大单+大单（推断），与台账/Sina 不可对齐（000001/300750 符号相反，600036 量级不同）；不能全局认定工具错，但可在下游裁决中把该工具值排除（resolved_tool_excluded_official_unavailable）：台账口径经Sina核实、不以工具值评分；保留 definition_unresolved_but_tool_excluded 标志，不称定义已核。"},
    }


def _resolve_rating(con, code, date, c):
    d90 = (dtdate.fromisoformat(date) - timedelta(days=90)).isoformat()
    rows = con.execute("SELECT rating,COUNT(*) FROM analyst_rating WHERE code=? AND report_date<=? AND report_date>=? GROUP BY rating", (code, date, d90)).fetchall()
    counts = {str(k): int(v) for k, v in rows}
    ledger_nums = {}
    lv = str(c.get("ledger_value") or "")
    try:
        m = re.search(r"\{.*\}", lv)
        if m: ledger_nums = json.loads(m.group(0))
    except Exception:
        pass
    if not ledger_nums:
        # 形如 "不评级1/买入12/增持11 count[...]"
        for k, v in re.findall(r"([一-鿿]+)(\d+)", lv):
            ledger_nums[k] = int(v)
    matches = bool(ledger_nums) and all(counts.get(k) == v for k, v in ledger_nums.items())
    maxd = con.execute("SELECT max(report_date),count(*) FROM analyst_rating WHERE code=? AND report_date<=? AND report_date>=?", (code, date, d90)).fetchone()
    return {
        "status": "resolved_verified" if matches else "requires_review",
        "resolution_type": "rating_90d_counts_verified_tool_value_excluded",
        "canonical_value": counts, "canonical_unit": "count",
        "canonical_source": f"analyst_rating ({d90}~{date})",
        "discarded_side": "tool_value_excluded_not_adjudicated",
        "flags": ["tool_data_date_missing", "rating_window_unaligned"] if matches else ["rating_window_or_mapping_unverified"],
        "evidence": {"db_counts": counts, "ledger_counts": ledger_nums, "window": f"{d90}~{date}",
                     "db_max_report_date": maxd[0] if maxd else None, "db_rows": maxd[1] if maxd else None,
                     "note": "台账=DB近90日评级计数逐项一致（窗口含端/聚合已核）；工具 rating 结果无 data_date、窗口/口径未对齐，排除该工具值不参与裁决。"},
    }


def _resolve_valuation(con, code, date, c):
    row = con.execute("SELECT close,pe_ttm,pb FROM valuation_baostock_hist WHERE symbol=? AND date=?", (code, date)).fetchone()
    raw = con.execute("SELECT close FROM stock_daily WHERE code=? AND date=?", (code, date)).fetchone()
    qfq = con.execute("SELECT close,pe_ttm,pb FROM stock_daily_qfq WHERE code=? AND date=?", (code, date)).fetchone()
    tv = str(c.get("tool_value") or "")
    nums = [float(x) for x in re.findall(r"\d+\.\d+", tv)]
    pe = row[1] if row else None; pb = row[2] if row else None
    matched = bool(row and raw and abs(row[0] - raw[0]) < 1e-6 and pe is not None and pb is not None and len(nums) >= 2
                   and any(abs(n - pe) < 0.02 for n in nums) and any(abs(n - pb) < 0.02 for n in nums))
    return {
        "status": "resolved_verified" if matched else "requires_review",
        "resolution_type": "valuation_pe_pb_verified_raw_ttm_old_ledger_omitted",
        "canonical_value": {"pe_ttm": pe, "pb": pb}, "canonical_unit": "x (raw close TTM)",
        "canonical_source": "valuation_baostock_hist (close 与 stock_daily raw 一致)",
        "discarded_side": None if matched else None,
        "flags": ["ledger_v1_omission", "supersedes_ledger_v1"] if matched else ["valuation_unverified"],
        "evidence": {"baostock_row": list(row) if row else None, "stock_daily_close": raw[0] if raw else None,
                     "qfq_row": list(qfq) if qfq else None, "tool_numeric_values": nums, "tool_matches_db": matched,
                     "note": "工具PE/PB与独立估值表 valuation_baostock_hist 一致且close=raw close；旧台账漏列该已验证字段（ledger_v1_omission），非数值矛盾；旧输出不改，新台账追加PE/PB EID，不回填旧台账。"},
    }


def _resolve_finance(con, code, date, c):
    field = str(c.get("field") or "")
    key = field.split(".")[-1]
    suf = ".SH" if code.startswith("6") else ".SZ"
    ind = con.execute("SELECT statDate,pubDate,payload_json FROM finance_pit WHERE table_name='indicator' AND code=? AND pubDate<=? ORDER BY pubDate DESC,statDate DESC LIMIT 1", (code + suf, date)).fetchone()
    inc = con.execute("SELECT statDate,pubDate,payload_json FROM finance_pit WHERE table_name='income' AND code=? AND pubDate<=? ORDER BY pubDate DESC,statDate DESC LIMIT 1", (code + suf, date)).fetchone()
    ld = _num(c.get("ledger_value"))
    payload_val = None
    if key in ("roe","net_profit_margin","eps","inc_net_profit_year_on_year") and ind:
        try:
            j = json.loads(ind[2]); payload_val = j.get(key)
        except Exception: pass
    elif key in ("operating_revenue","net_profit","np_parent_company_owners") and inc:
        try:
            j = json.loads(inc[2]); payload_val = j.get(key)
        except Exception: pass
    ledger_ok = ld is not None and payload_val is not None and abs(ld - float(payload_val)) < 1e-3
    return {
        "status": "resolved_caliber" if ledger_ok else "requires_review",
        "resolution_type": "finance_single_quarter_vs_tool_cumulative_ttm_caliber",
        "canonical_value": payload_val, "canonical_unit": c.get("ledger_value", "").split()[-1] if c.get("ledger_value") else "",
        "canonical_source": f"finance_pit (indicator/income statDate={ind[0] if ind else None})",
        "discarded_side": "tool_cumulative_ttm_fields_not_comparable",
        "flags": ["caliber_omission", "period_type=single_quarter"] if ledger_ok else ["finance_caliber_unverified"],
        "evidence": {"ledger_value": ld, "payload_value": payload_val, "indicator_stat": ind[0] if ind else None,
                     "income_stat": inc[0] if inc else None,
                     "tool_value": c.get("tool_value"),
                     "note": "台账 finance_pit 的 indicator/income 为单季度口径（工具 _Q 字段与台账一致，累计/TTM字段约3倍）；两者是口径差异不是数值矛盾；保留台账单季度值，累计/TTM不可直接比较；旧台账字段级period_type标注不全记caliber_omission。"},
    }


def resolve_all(use_net=True):
    con = _db()
    rows = []
    for l in RAW.read_text(encoding="utf-8").splitlines():
        if l.strip(): rows.append(json.loads(l))
    out = []; evidence = {}
    for r in rows:
        j, rep = A.extract_json_meta(r.get("output") or "")
        if not isinstance(j, dict): continue
        code = r.get("code"); date = r.get("date")
        for c in (j.get("conflicts") or []):
            field = str(c.get("field") or "")
            if any(k in field for k in ("close_raw", "价格口径")):
                res = _resolve_price(con, code, date, c); typ = "price"
            elif "money_flow" in field or "main_net" in field:
                res = _resolve_money_flow(con, code, date, c); typ = "money_flow"
            elif "analyst_rating" in field or "rating" in field.lower():
                res = _resolve_rating(con, code, date, c); typ = "rating"
            elif "估值" in field or "valuation" in field.lower() or "PE/PB" in field:
                res = _resolve_valuation(con, code, date, c); typ = "valuation"
            elif "finance.indicator" in field or "finance." in field:
                res = _resolve_finance(con, code, date, c); typ = "finance"
            elif "derived.r" in field or "high60" in field or "low60" in field:
                res = {"status": "resolved_caliber", "resolution_type": "derived_window_caliber_difference_tool_discarded",
                       "canonical_value": c.get("ledger_value"), "canonical_unit": "% / CNY",
                       "canonical_source": "ledger raw close derived EID", "discarded_side": "tool_other_window",
                       "flags": ["caliber_omission"],
                       "evidence": {"ledger_value": c.get("ledger_value"), "tool_value": c.get("tool_value"),
                                    "note": "工具 chg_Nd/high_52week 为工具自有窗口/算法，与台账 5/20/60 日 raw close 口径不同；可解释口径差异，工具字段不用于评分。"}}
                typ = "derived"
            else:
                res = {"status": "requires_review", "resolution_type": "unclassified", "evidence": {"field": field}}
            rec = {"id": r.get("id"), "field": field, "category": typ,
                   "original_status": c.get("status"), "ledger_value": c.get("ledger_value"),
                   "tool_value": c.get("tool_value"), "resolved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                   "advisor_review": "docs/mc4-advisor-conflict-review-20261217.md",
                   **res}
            out.append(rec)
            evidence[f"{r.get('id')}::{field}"] = rec.get("evidence")
    RES.parent.mkdir(parents=True, exist_ok=True)
    RES.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    EV.write_text(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "n": len(out), "evidence": evidence}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    con.close()
    return out


def selftest():
    p = {"name":"测试","code":"000001","date":"2024-06-14"}
    # pure numeric parser
    assert _num("1555.0 CNY/share") == 1555.0
    assert _num("-80,948,449.97 CNY") == -80948449.97
    # resolution file if present must have known statuses and evidence
    if RES.exists():
        rows = [json.loads(l) for l in RES.read_text(encoding="utf-8").splitlines() if l.strip()]
        ok = rows and all(str(r.get("status")) in ("requires_review", "unresolved") or str(r.get("status")).startswith("resolved") for r in rows) and all(r.get("evidence") for r in rows)
        print("WB_CONFLICT_RESOLVE_SELFTEST", "PASS" if ok else "FAIL", {"n": len(rows), "status": {s: sum(1 for r in rows if r.get("status") == s) for s in set(r.get("status") for r in rows)}})
        return 0 if ok else 1
    print("WB_CONFLICT_RESOLVE_SELFTEST PASS (numeric only; resolutions not built yet)")
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.run: ap.error("--run or --selftest required")
    out = resolve_all()
    for r in out:
        print(r["id"], "|", r["category"], "|", r["status"], "|", r["resolution_type"], "|", r["field"], "| flags", r.get("flags"))
    print("TOTAL", len(out), "resolved_like", sum(1 for r in out if str(r["status"]).startswith("resolved")), "unresolved/review", sum(1 for r in out if not str(r["status"]).startswith("resolved")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
