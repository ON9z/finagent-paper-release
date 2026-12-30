# -*- coding: utf-8 -*-
"""新采集原始数据的脏数据审计/隔离（只读 raw，输出 clean/audit；不改原文件）。
覆盖: i问财 deep 多 horizon 40 条 + WorkBuddy 桌面 smoke（含冲突隔离）。
用法: python -X utf8 scripts/_mc4_dirty_data_clean.py --selftest
      python -X utf8 scripts/_mc4_dirty_data_clean.py --run
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
TMP = HERE.parent / "logs/tmp/_mc4"
IW_RAW = TMP / "_v3_horizon_iw_deep.jsonl"
POOLS = [TMP / "_v3_horizon_pool_pit.jsonl", TMP / "_v3_horizon_pool_pit_v2.jsonl"]
WB_RAW = TMP / "_wb_desktop_raw.jsonl"
WB_RES = TMP / "_wb_conflict_resolutions.jsonl"


def load_jsonl(p):
    if not pathlib.Path(p).exists(): return []
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def prompt_map():
    m = {}
    for p in POOLS:
        for r in load_jsonl(p):
            m[r["id"]] = r
    return m


def audit_text(ans, asof, prompt=""):
    issues = []
    ans = ans or ""
    if not ans.strip(): return ["empty_answer"]
    eids_ans = set(re.findall(r"\bE\d{3}\b", ans))
    eids_p = set(re.findall(r"\bE\d{3}\b", prompt))
    fab = sorted(eids_ans - eids_p)
    if fab: issues.append("fabricated_eids:" + ",".join(fab[:10]))
    secs = [i for i in range(1, 12) if re.search(r"(?<![A-Za-z0-9])S%d(?![0-9])" % i, ans)]
    missing = [i for i in range(1, 12) if i not in secs]
    if missing: issues.append("missing_sections:" + ",".join(map(str, missing)))
    suspicious = []
    for m in re.finditer(r"\d{4}-\d{2}-\d{2}", ans):
        d = m.group(0)
        if d <= asof: continue
        ctx = ans[max(0, m.start()-30):m.end()+30]
        # 说明未来日期不可用/被排除/窗口标签，不是泄漏证据
        if any(k in ctx for k in ("覆盖", "公告表", "available_at", "pubDate", "晚于", "排除", "不可用", "窗口", "起", "至", "约", "交易日", "可验证窗口", "可用时点", "披露", "才进入", "as_of", "可得")):
            continue
        suspicious.append(d)
    if suspicious: issues.append("suspicious_future_dates:" + ",".join(sorted(set(suspicious))[:5]))
    for w in ("必然上涨", "稳赚", "保证收益", "确定"):
        for m in re.finditer(w, ans):
            pre = ans[max(0, m.start()-5):m.start()]
            post = ans[m.end():m.end()+3]
            if any(x in pre for x in ("不", "禁", "无", "非", "未")): continue
            if w == "确定" and any(k in post for k in ("日程", "日期", "时间", "性")): continue
            # 2026-12-17 误报修正：'唯一确定的正面证据' 是证据限定语，不是收益确定性断言；仅排除此语义，'确定上涨/确定收益' 仍红
            if w == "确定" and ("唯一" in pre or (post.startswith("的") and "证据" in ans[m.end():m.end()+10])):
                continue
            issues.append("abs_word:" + w)
    if "NO_ANSWER" in ans: issues.append("no_answer_token")
    return issues


def selftest():
    good = "S1 " + " ".join(f"S{i} x" for i in range(2,12)) + " 2024-06-14 [E001@2024-06-14] 台账中唯一确定的正面证据是盈利增长"
    bad = "S1 x S2 x 2099-01-01 E999 必然上涨 确定上涨 确定收益"
    g = audit_text(good, "2024-06-14", "E001")
    b = audit_text(bad, "2024-06-14", "E001")
    ok = g == [] and bad and any(x.startswith("fabricated_eids") for x in b) and any(x=="abs_word:确定" for x in b)
    print("DIRTY_CLEAN_SELFTEST", "PASS" if ok else "FAIL", {"good": g, "bad": b})
    return 0 if ok else 1


def run():
    pm = prompt_map()
    rows = load_jsonl(IW_RAW)
    out = []; status_counts = {}
    seen_hash = {}
    for r in rows:
        rid = r.get("id"); pr = pm.get(rid, {})
        prompt = pr.get("prompt", "")
        ans = r.get("ans") or ""
        issues = []
        if r.get("err"): issues.append("err")
        if r.get("cached"): issues.append("cached")
        issues += audit_text(ans, r.get("date"), prompt)
        h = hashlib.sha256(ans.encode("utf-8")).hexdigest() if ans else ""
        if h and h in seen_hash: issues.append("duplicate_answer_of:" + seen_hash[h])
        elif h: seen_hash[h] = rid
        # README: unknown/empty -> QUARANTINE; window labels not in issues
        status = "PASS" if not issues else "QUARANTINE"
        status_counts[status] = status_counts.get(status, 0) + 1
        out.append({
            "id": rid, "source": "iw_deep", "horizon": r.get("horizon"), "stock": r.get("stock"), "date": r.get("date"),
            "prompt_sha1": r.get("prompt_sha1"), "ledger_hash": r.get("ledger_hash"),
            "audit_status": status, "issues": issues, "chars": len(ans),
            "answer_sha256": h, "clean_text": ans if status == "PASS" else "", "raw_ref": str(IW_RAW),
        })
    # WorkBuddy: separate final JSON / visible trace; use conflict resolutions (sidecar, audit trail)
    wb_rows = load_jsonl(WB_RAW)
    res_map = {}
    for rr in load_jsonl(WB_RES):
        res_map[(rr.get("id"), rr.get("field"))] = rr
    wb_out = []
    for r in wb_rows:
        sys.path.insert(0, str(HERE))
        import _mc4_wb_desktop_audit as A
        j, repaired = A.extract_json_meta(r.get("output") or "")
        conflicts = (j or {}).get("conflicts") or []
        unresolved = []
        resolved = []
        flags = []
        for c in conflicts:
            field = str(c.get("field"))
            if str(c.get("status", "")).lower() != "unresolved":
                resolved.append({"field": field, "status": c.get("status"), "resolution_type": "already_non_unresolved"})
                continue
            rj = res_map.get((r.get("id"), field))
            if rj and str(rj.get("status", "")).startswith("resolved"):
                resolved.append({"field": field, "status": rj.get("status"), "resolution_type": rj.get("resolution_type"),
                                 "flags": rj.get("flags", []), "advisor_review": rj.get("advisor_review")})
                flags.extend(rj.get("flags", []))
            else:
                unresolved.append(c)
                if rj:
                    flags.extend(rj.get("flags", []))
        issues = []
        if not isinstance(j, dict): issues.append("json_parse_fail")
        if unresolved:
            kinds = []
            for c in unresolved:
                f = str(c.get("field"))
                rj = res_map.get((r.get("id"), f))
                kinds.append(f if not rj else f + "[" + str(rj.get("resolution_type")) + "]")
            issues.append("unresolved_conflict:" + ",".join(kinds))
        if r.get("context_dirty"): issues.append("context_dirty")
        # v2c: official westock MainNetFlow definition unavailable; money flow cross-check intentionally ledger-only
        if "官方未提供和公布" in (r.get("prompt") or "") or "wb_v2c_" in (r.get("prompt") or ""):
            flags.append("money_flow_ledger_only_official_definition_unavailable")
        if issues:
            status = "QUARANTINE_D1_UNRESOLVED_CONFLICT" if any(x.startswith("unresolved_conflict") for x in issues) else "QUARANTINE_D1"
        elif resolved or flags:
            status = "CANDIDATE_FLAGGED"
        else:
            status = "PASS"
        status_counts["wb_" + status] = status_counts.get("wb_" + status, 0) + 1
        wb_out.append({
            "id": r.get("id"), "source": "workbuddy_desktop", "context_dirty": bool(r.get("context_dirty")),
            "audit_status": status, "issues": issues, "conflicts_n": len(conflicts),
            "unresolved_conflicts": unresolved, "resolved_conflicts": resolved, "flags": sorted(set(flags)),
            "json_repaired": bool(repaired),
            "visible_trace_file": r.get("visible_trace_file"),
            "clean_json": j if status in ("PASS", "CANDIDATE_FLAGGED") else None,
            "raw_ref": str(WB_RAW), "note": "conflict resolutions are explicit sidecar adjudications (see _wb_conflict_resolutions.jsonl); unresolved conflicts stay out of D1; candidate flagged still pending human/QC",
        })
    # write
    (TMP / "_v3_horizon_iw_deep_clean.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    (TMP / "_v3_horizon_iw_deep_audit.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    (TMP / "_wb_desktop_clean_audit.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in wb_out) + "\n", encoding="utf-8")
    summary = {"ts": __import__('time').strftime('%Y-%m-%dT%H:%M:%S'), "iw_n": len(out), "iw_status": status_counts,
               "wb_n": len(wb_out), "wb_status": {x["id"]: x["audit_status"] for x in wb_out},
               "wb_issues": {x["id"]: x["issues"] for x in wb_out},
               "wb_flags": {x["id"]: x["flags"] for x in wb_out},
               "iw_quarantine_ids": [x["id"] for x in out if x["audit_status"] != "PASS"]}
    (TMP / "_dirty_data_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.run: return run()
    ap.error("--selftest or --run required")


if __name__ == "__main__":
    raise SystemExit(main())
