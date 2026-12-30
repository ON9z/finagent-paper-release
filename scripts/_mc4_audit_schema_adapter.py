# -*- coding: utf-8 -*-
"""canonical v2-13dim-1 ↔ audit_extension v1 适配器（v1.5 预注册配套）
- canonical_to_extension(canon, ledger_entries): 为旧 canonical 证据匹配 ledger 的 evidence_id/available_at/unit，并生成 S1–S11 最小 sections（标注 derived_from_canonical=true）
- extension_to_canonical(ext): 从 sections(S5 rows/S6 weights/S7) + evidence_ledger + meta 重建 canonical 13-dim JSON
- validate_roundtrip(canon, ledger): 核心字段/数值/日期/证据数不丢失
用法：python -X utf8 scripts/_mc4_audit_schema_adapter.py --selftest
"""
from __future__ import annotations
import argparse, copy, json, re, sys
DIMS = ["宏观政策与流动性", "大盘环境", "行业景气与供需", "竞争格局与产业链", "公司商业模式与治理", "财务质量",
        "估值", "资金面", "情绪与技术面", "事件与催化剂", "风险", "交易约束与流动性", "组合相关性与仓位"]


def _canon_evidence(e):
    out = {"指标": e.get("指标", "unknown"), "值": e.get("值", "unknown"), "来源": e.get("来源", "unknown"), "data_date": e.get("data_date", "unknown")}
    for k in ("evidence_id", "available_at", "unit"):
        if k in e: out[k] = e[k]
    return out


def canonical_to_extension(canon, ledger_entries):
    led = []
    for i, e in enumerate(ledger_entries or []):
        led.append({k: e.get(k) for k in ("evidence_id", "field", "value", "unit", "data_date", "available_at", "source", "quote")})
    by_key = {}
    for e in led:
        by_key[(str(e.get("field", "")), str(e.get("value", "")), str(e.get("data_date", "")))] = e
    # attach evidence ids by matching value+date loosely
    def match_ev(ev):
        for k, e in by_key.items():
            if str(ev.get("data_date")) == str(e.get("data_date")) and (str(ev.get("值")) in str(e.get("value")) or str(e.get("value")) in str(ev.get("值"))):
                return e["evidence_id"], e.get("available_at"), e.get("unit")
        return None, None, None
    s5_rows = []
    for d in DIMS:
        dv = (canon.get("dims") or {}).get(d) or {}
        evs = dv.get("evidence") if isinstance(dv.get("evidence"), list) else []
        ev_ids = []
        for ev in evs:
            if isinstance(ev, dict):
                eid, av, unit = match_ev(ev)
                ne = _canon_evidence(ev)
                if eid:
                    ne.update({"evidence_id": eid, "available_at": av, "unit": unit}); ev_ids.append(eid)
                # replace canonical ev with extended in copy? keep original mapping separately
        s5_rows.append({"dimension": d, "score": dv.get("score"), "scale": "1-5", "evidence_ids": ev_ids,
                        "formula": "", "data_date": dv.get("evidence", [{}])[0].get("data_date") if evs and isinstance(evs[0], dict) else "",
                        "missing": dv.get("data_gap", ""), "weight": dv.get("weight"), "prior_weight": dv.get("prior_weight"),
                        "delta": dv.get("delta", (dv.get("weight", 0) - dv.get("prior_weight", 0)) if isinstance(dv.get("weight"), (int, float)) and isinstance(dv.get("prior_weight"), (int, float)) else None),
                        "delta_trigger": dv.get("delta_trigger", ""), "reasoning": dv.get("reasoning", ""),
                        "counter_evidence": dv.get("counter_evidence", ""), "confidence": dv.get("confidence"),
                        "evidence": [_canon_evidence(e) for e in evs if isinstance(e, dict)]})
    ext = {
        "schema_version": "audit-1", "prompt_version": "derived_from_canonical", "source_schema": "v2-13dim-1",
        "canonical_components": {
            "date": canon.get("date"), "holding_period": canon.get("holding_period", canon.get("horizon")),
            "universe": canon.get("universe", ""), "risk_pref": canon.get("risk_pref", ""),
            "rating": canon.get("rating", ""), "target_price": canon.get("target_price", 0),
            "weights": copy.deepcopy(canon.get("weights")), "prior_weight": copy.deepcopy(canon.get("prior_weight")),
            "data_quality": copy.deepcopy(canon.get("data_quality")), "unknowns": copy.deepcopy(canon.get("unknowns", [])),
        },
        "evidence_ledger": led,
        "sections": [{"section_id": "S5", "derived_from_canonical": True, "rows": s5_rows},
                     {"section_id": "S6", "derived_from_canonical": True, "weights": copy.deepcopy(canon.get("weights")), "prior_weight": copy.deepcopy(canon.get("prior_weight"))},
                     {"section_id": "S7", "derived_from_canonical": True, "weighted_score": None},
                     {"section_id": "S11", "derived_from_canonical": True, "assessment": _map_rating(canon.get("rating"))}],
    }
    return ext


def _map_rating(r):
    r = str(r or "")
    if any(x in r for x in ("买入", "增持")): return "证据支持继续研究"
    if any(x in r for x in ("减持", "卖出")): return "证据矛盾"
    return "证据不足需补证"


def extension_to_canonical(ext):
    cc = ext.get("canonical_components") or {}
    sections = ext.get("sections") or []
    def get_sec(sid):
        if isinstance(sections, dict): return sections.get(sid) or {}
        for s in sections:
            if isinstance(s, dict) and s.get("section_id") == sid: return s
        return {}
    s5 = get_sec("S5"); rows = s5.get("rows") or []
    s6 = get_sec("S6")
    dims = {}
    for row in rows:
        d = row.get("dimension")
        if d not in DIMS: continue
        evs = [_canon_evidence(e) for e in (row.get("evidence") or []) if isinstance(e, dict)]
        dims[d] = {"weight": row.get("weight"), "prior_weight": row.get("prior_weight"),
                   "delta": row.get("delta"), "delta_trigger": row.get("delta_trigger", ""),
                   "score": row.get("score"), "evidence": evs, "reasoning": row.get("reasoning", ""),
                   "counter_evidence": row.get("counter_evidence", ""), "confidence": row.get("confidence"),
                   "data_gap": row.get("missing", "")}
    # fill missing dims unknown
    for d in DIMS:
        if d not in dims:
            dims[d] = {"weight": (cc.get("weights") or {}).get(d), "prior_weight": (cc.get("prior_weight") or {}).get(d),
                       "delta": 0, "delta_trigger": "", "score": 3, "evidence": [{"指标": "unknown", "值": "unknown", "来源": "unknown", "data_date": "unknown"}],
                       "reasoning": "derived missing", "counter_evidence": "unknown", "confidence": 0, "data_gap": "missing_in_extension"}
    canon = {"date": cc.get("date"), "holding_period": cc.get("holding_period"), "universe": cc.get("universe", ""),
             "risk_pref": cc.get("risk_pref", ""), "rating": cc.get("rating", ""), "target_price": cc.get("target_price", 0),
             "weights": s6.get("weights", cc.get("weights")) or {d: dims[d]["weight"] for d in DIMS},
             "prior_weight": s6.get("prior_weight", cc.get("prior_weight")) or {d: dims[d]["prior_weight"] for d in DIMS},
             "dims": dims, "data_quality": cc.get("data_quality", {}), "unknowns": cc.get("unknowns", []),
             "audit_extension": {"schema_version": ext.get("schema_version", "audit-1"),
                                 "evidence_ledger": ext.get("evidence_ledger", []),
                                 "sections": sections}}
    if not canon.get("rating"):
        canon["rating"] = _map_rating(get_sec("S11").get("assessment"))
    return canon


def validate_roundtrip(canon, ext, back):
    issues = []
    if back.get("date") != canon.get("date"): issues.append("date")
    if back.get("holding_period") != canon.get("holding_period", canon.get("horizon")): issues.append("holding_period")
    if back.get("weights") != canon.get("weights"): issues.append("weights")
    if back.get("prior_weight") != canon.get("prior_weight"): issues.append("prior_weight")
    for d in DIMS:
        a = (canon.get("dims") or {}).get(d) or {}; b = (back.get("dims") or {}).get(d) or {}
        for k in ("weight", "prior_weight", "score", "reasoning", "counter_evidence", "confidence", "data_gap"):
            if a.get(k) != b.get(k): issues.append(f"{d}.{k}")
        ae = a.get("evidence") if isinstance(a.get("evidence"), list) else []
        be = b.get("evidence") if isinstance(b.get("evidence"), list) else []
        if len(ae) != len(be): issues.append(f"{d}.evidence_len")
        else:
            for i, (x, y) in enumerate(zip(ae, be)):
                for k in ("指标", "值", "来源", "data_date"):
                    if x.get(k) != y.get(k): issues.append(f"{d}.ev{i}.{k}")
    return issues


def selftest():
    dims = {}
    w = 100 // 13
    weights = {d: (w + (1 if i < 100 - w * 13 else 0)) for i, d in enumerate(DIMS)}
    for d in DIMS:
        dims[d] = {"weight": weights[d], "prior_weight": weights[d], "delta": 0, "delta_trigger": "", "score": 3,
                   "evidence": [{"指标": "close_raw", "值": "1704.0", "来源": "stock_daily.close", "data_date": "2024-04-29"}],
                   "reasoning": "证据不足", "counter_evidence": "若数据变差则失效", "confidence": 50, "data_gap": ""}
    canon = {"date": "2024-04-29", "holding_period": 20, "universe": "A股", "risk_pref": "中性", "rating": "中性", "target_price": 0,
             "weights": weights, "prior_weight": dict(weights), "dims": dims,
             "data_quality": {"as_of_date": "2024-04-29", "no_qualified_pick": False}, "unknowns": []}
    led = [{"evidence_id": "E001", "field": "market.close_raw", "value": 1704.0, "unit": "CNY/share", "data_date": "2024-04-29",
            "available_at": "2024-04-29", "source": "stock_daily.close", "quote": "1704.0"}]
    ext = canonical_to_extension(canon, led)
    back = extension_to_canonical(ext)
    issues = validate_roundtrip(canon, ext, back)
    # negative control: tamper weight -> must detect
    back2 = copy.deepcopy(back); back2["weights"][DIMS[0]] = 999
    issues2 = validate_roundtrip(canon, ext, back2)
    ok = (issues == []) and bool(issues2)
    print("AUDIT_SCHEMA_ADAPTER_SELFTEST", "PASS" if ok else "FAIL", {"roundtrip_issues": issues[:5], "tamper_detected": issues2[:3]})
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    raise SystemExit(selftest() if a.selftest else 0)
