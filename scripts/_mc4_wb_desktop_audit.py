# -*- coding: utf-8 -*-
"""WorkBuddy 桌面 v56b 输出独立审计（不复信 self_check）。
用法:
  python -X utf8 scripts/_mc4_wb_desktop_audit.py --selftest
  python -X utf8 scripts/_mc4_wb_desktop_audit.py --src logs/tmp/_mc4/_wb_desktop_raw.jsonl --out logs/tmp/_mc4/_wb_desktop_audit.jsonl
"""
from __future__ import annotations
import argparse, json, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DIMS = ["宏观政策与流动性","大盘环境","行业景气与供需","竞争格局与产业链","公司商业模式与治理","财务质量","估值","资金面","情绪与技术面","事件与催化剂","风险","交易约束与流动性","组合相关性与仓位"]


def _escape_unescaped(s):
    out = []; esc = False
    for ch in s:
        if ch == '"' and not esc:
            out.append('\\"'); continue
        if ch == '\\':
            esc = not esc; out.append(ch); continue
        esc = False; out.append(ch)
    return ''.join(out)


def repair_json_text(text):
    """最小修复：仅修复 JSON 字符串值里的裸引号（常见于模型把嵌套对象/中文引号原样写进字符串）。
    - 形如 "key": "{...}..." 的嵌套对象/集合值：转义其内部裸引号；
    - 其余字符串值：只在引号后不是结构分隔符 , : } ] 时转义；
    不修改数字/EID/字段名；返回 (text, repaired_bool)。"""
    if not isinstance(text, str):
        return text, False
    s = text.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s); s = re.sub(r"\s*```$", "", s)
    i = s.find("{"); j = s.rfind("}")
    if i < 0 or j <= i:
        return s, False
    sub = s[i:j+1]
    # 1) nested-object-looking string values, e.g. "args": "{...}", "值": "{...} count[...]"
    pat = re.compile(r'("(?:[^"\\]|\\.)+"\s*:\s*")(\{[^{}]*\}[^"]*)(")', re.S)
    sub2, n1 = pat.subn(lambda m: m.group(1) + _escape_unescaped(m.group(2)) + m.group(3), sub)
    # 2) bare quotes inside ordinary string values
    out = []; instr = False; esc = False; n2 = 0
    for k, ch in enumerate(sub2):
        if instr:
            if esc:
                out.append(ch); esc = False; continue
            if ch == '\\':
                out.append(ch); esc = True; continue
            if ch == '"':
                nxt = k + 1
                while nxt < len(sub2) and sub2[nxt] in ' \t\r\n': nxt += 1
                if nxt >= len(sub2) or sub2[nxt] in ',:}]':
                    instr = False; out.append(ch)
                else:
                    out.append('\\"'); n2 += 1
            else:
                out.append(ch)
        else:
            if ch == '"': instr = True
            out.append(ch)
    return ''.join(out), (n1 + n2) > 0


def extract_json_meta(text):
    if not isinstance(text, str): return None, False
    s = text.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s); s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s), False
    except Exception:
        pass
    # 先尝试最小修复（tool_call_log.args 裸引号）
    rep, changed = repair_json_text(text)
    if changed:
        try:
            return json.loads(rep), True
        except Exception:
            pass
    # 再找第一个可解析对象（可能为嵌套对象；尽量要求顶层含 dims/date）
    start = s.find("{")
    for i in range(start, len(s)):
        if s[i] != "{": continue
        depth = 0; inq = False; esc = False
        for j in range(i, len(s)):
            ch = s[j]
            if inq:
                if esc: esc = False
                elif ch == "\\": esc = True
                elif ch == '"': inq = False
            else:
                if ch == '"': inq = True
                elif ch == "{": depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            obj = json.loads(s[i:j+1])
                            if isinstance(obj, dict) and "dims" in obj:
                                return obj, False
                        except Exception:
                            pass
                        break
    return None, False


def extract_json(text):
    obj, _ = extract_json_meta(text)
    return obj


def audit_row(r, prompt=None, ledger=None):
    issues = []
    text = r.get("output") or r.get("ans") or ""
    j, json_repaired = extract_json_meta(text)
    if not isinstance(j, dict):
        return {"id": r.get("id"), "status": "FAIL", "issues": ["json_parse_fail"], "json_ok": False, "json_repaired": bool(json_repaired)}
    # 13 dims
    dims = j.get("dims")
    if not isinstance(dims, dict):
        issues.append("dims_missing")
    else:
        if set(dims.keys()) != set(DIMS):
            issues.append("dims_keys_mismatch:%d/%d" % (len(dims), len(DIMS)))
    for key in ("weights", "prior_weight"):
        w = j.get(key)
        if not isinstance(w, dict) or set(w.keys()) != set(DIMS):
            issues.append(key + "_keys_bad")
        else:
            try:
                vals = [w[d] for d in DIMS]
                if not all(isinstance(v, (int, float)) and float(v).is_integer() for v in vals): issues.append(key + "_non_int")
                if round(sum(vals), 6) != 100: issues.append(key + "_sum_not_100:%s" % sum(vals))
            except Exception: issues.append(key + "_bad")
    if isinstance(dims, dict):
        for d, x in dims.items():
            if not isinstance(x, dict): issues.append("dim_bad:"+d); continue
            for f in ("weight","prior_weight","delta","score","evidence","counter_evidence"):
                if f not in x: issues.append("missing_dim_field:%s:%s" % (d, f))
            # 独立复算 weight/prior/delta 一致性（不信任 self_check）
            try:
                if isinstance(j.get("weights"), dict) and x.get("weight") != j["weights"].get(d):
                    issues.append("dim_weight_mismatch:"+d)
                if isinstance(j.get("prior_weight"), dict) and x.get("prior_weight") != j["prior_weight"].get(d):
                    issues.append("dim_prior_mismatch:"+d)
                if x.get("weight") is not None and x.get("prior_weight") is not None and x.get("delta") != x.get("weight") - x.get("prior_weight"):
                    issues.append("delta_mismatch:"+d)
                if x.get("delta") not in (0, None) and not str(x.get("delta_trigger") or "").strip():
                    issues.append("delta_trigger_missing:"+d)
            except Exception:
                issues.append("dim_consistency_bad:"+d)
            if x.get("score") is not None and not (isinstance(x.get("score"), (int,float)) and 1 <= x["score"] <= 5):
                issues.append("score_range:"+d)
            if not x.get("counter_evidence"): issues.append("counter_evidence_empty:"+d)
            ev = x.get("evidence")
            if not isinstance(ev, list) or not ev: issues.append("evidence_empty:"+d)
            if isinstance(ev, list):
                for e in ev:
                    if not isinstance(e, dict): continue
                    dd = str(e.get("data_date") or "")
                    asof = str(j.get("date") or r.get("date") or "")
                    if re.match(r"\d{4}-\d{2}-\d{2}", dd) and asof and dd > asof:
                        issues.append("evidence_data_date_future:%s:%s" % (d, dd))
    # S1..S11 in cot or text
    cot = j.get("cot") or text
    secs = [i for i in range(1,12) if re.search(r"(?<![A-Za-z0-9])S%d(?![0-9])" % i, str(cot))]
    missing_secs = [i for i in range(1,12) if i not in secs]
    if missing_secs: issues.append("missing_sections:" + ",".join(map(str, missing_secs)))
    # tool log & dates
    if "conflicts" not in j:
        issues.append("conflicts_missing")
    elif not isinstance(j.get("conflicts"), list):
        issues.append("conflicts_not_list")
    tcl = j.get("tool_call_log")
    if not isinstance(tcl, list): issues.append("tool_call_log_missing")
    else:
        asof = str(j.get("date") or r.get("date") or "")
        for i, t in enumerate(tcl):
            if not isinstance(t, dict): issues.append("tool_bad:%d" % i); continue
            missing = [f for f in ("skill","tool","as_of","result_data_date","used_or_discarded","reason") if f not in t]
            if missing: issues.append("tool_fields_missing:%d:%s" % (i, ",".join(missing)))
            ta = str(t.get("as_of") or "")
            if re.match(r"\d{4}-\d{2}-\d{2}", ta) and asof and ta > asof:
                issues.append("tool_as_of_future:%d:%s" % (i, ta))
            rd = str(t.get("result_data_date") or "")
            uod = str(t.get("used_or_discarded") or "")
            discarded = any(k in uod.lower() for k in ("丢弃", "discard", "未采用", "不采用", "未使用"))
            rds = re.findall(r"\d{4}-\d{2}-\d{2}", rd)
            if rds and asof and any(x > asof for x in rds) and not discarded:
                issues.append("tool_future_result_used:%d:%s" % (i, rd))
            if t.get("used") is True and rds and asof and any(x > asof for x in rds):
                issues.append("tool_future_used_bool:%d:%s" % (i, rd))
    # EID references (if prompt given)
    if prompt:
        pe = set(re.findall(r"\bE\d{3}\b", prompt))
        te = set(re.findall(r"\bE\d{3}\b", text))
        fab = sorted(te - pe)
        if fab: issues.append("fabricated_eids:" + ",".join(fab[:10]))
    # self_check independent (not trusted)
    sc = j.get("self_check") or {}
    # active absolute words with negation context
    abs_hits = []
    for w in ("必然上涨","稳赚","保证收益","确定"):
        for m in re.finditer(w, text):
            pre = text[max(0, m.start()-4):m.start()]
            if any(x in pre for x in ("不","禁","无","非")): continue
            abs_hits.append(w)
    if abs_hits: issues.append("abs_words:" + ",".join(sorted(set(abs_hits))))
    if r.get("context_dirty"): issues.append("context_dirty")
    soft = []
    conf = j.get("confidence")
    if isinstance(conf, (int, float)) and not (0 <= conf <= 1):
        soft.append("confidence_out_of_0_1:%s" % conf)
    if json_repaired:
        soft.append("json_repaired_quotes")
    bad_ev = 0
    if isinstance(dims, dict):
        for d, x in dims.items():
            if not isinstance(x, dict): continue
            for e in (x.get("evidence") or []):
                if isinstance(e, dict) and str(e.get("evidence_id") or "").lower() == "unknown":
                    bad_ev += 1
    if bad_ev: soft.append("evidence_id_literal_unknown:%d" % bad_ev)
    unresolved = [str(c.get("field")) for c in (j.get("conflicts") or []) if isinstance(c, dict) and str(c.get("status", "")).lower() == "unresolved"]
    return {"id": r.get("id"), "status": "PASS" if not issues else "FAIL", "issues": issues, "soft_flags": soft, "json_ok": True,
            "json_repaired": bool(json_repaired), "unresolved_conflicts": unresolved, "self_check_reported": sc}


def selftest():
    w = {d: (4 if d == DIMS[-1] else 8) for d in DIMS}
    dims = {d: {"weight": w[d], "prior_weight": w[d], "delta": 0, "delta_trigger": "",
                "score": 3, "evidence": [{"指标": "x", "值": "1", "来源": "s", "data_date": "2024-06-14"}],
                "counter_evidence": "c"} for d in DIMS}
    good_j = {"date": "2024-06-14", "dims": dims, "weights": w, "prior_weight": w,
              "self_check": {"weights_sum": 100}, "tool_call_log": [], "conflicts": [],
              "cot": "\n".join(f"S{i} x" for i in range(1, 12))}
    good = {"id": "g", "date": "2024-06-14", "output": json.dumps(good_j, ensure_ascii=False)}
    res = audit_row(good, prompt="E001")
    # bad1: weight sum !=100 + future tool result used
    bad = json.loads(good["output"]); bad["weights"] = {d: 1 for d in DIMS}
    bad["tool_call_log"] = [{"skill": "x", "tool": "y", "args": "", "as_of": "2024-06-14",
                             "result_data_date": "2024-06-15", "used": True, "used_or_discarded": "采用", "reason": "r"}]
    res_b = audit_row({"id": "b", "date": "2024-06-14", "output": json.dumps(bad, ensure_ascii=False)})
    # bad2: fabricated EID + missing S9 + delta mismatch
    bad2 = json.loads(good["output"])
    bad2["cot"] = "S1 x S2 x S3 x S4 x S5 x S6 x S7 x S8 x S10 x S11 E999"
    bad2["dims"][DIMS[0]]["delta"] = 5
    res_b2 = audit_row({"id": "b2", "date": "2024-06-14", "output": json.dumps(bad2, ensure_ascii=False) + " E999"}, prompt="E001")
    ok = (res["status"] == "PASS" and res_b["status"] == "FAIL" and any("weights_sum_not_100" in x for x in res_b["issues"])
          and res_b2["status"] == "FAIL" and any(x.startswith("fabricated_eids") for x in res_b2["issues"])
          and any(x.startswith("missing_sections") for x in res_b2["issues"])
          and any(x.startswith("delta_mismatch") for x in res_b2["issues"]))
    print("WB_DESKTOP_AUDIT_SELFTEST", "PASS" if ok else "FAIL", {"good": res["issues"], "bad": res_b["issues"], "bad2": res_b2["issues"]})
    return 0 if ok else 1


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--selftest",action="store_true"); ap.add_argument("--src"); ap.add_argument("--out")
    a=ap.parse_args()
    if a.selftest: return selftest()
    if not a.src: ap.error("--src required")
    rows=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines() if l.strip()]
    out=[]
    for r in rows:
        out.append(audit_row(r, prompt=r.get("prompt")))
    lines="\n".join(json.dumps(x,ensure_ascii=False) for x in out)
    if a.out: pathlib.Path(a.out).write_text(lines+"\n",encoding="utf-8")
    print(json.dumps(out,ensure_ascii=False,indent=1)[:4000])
    return 0


if __name__=="__main__":
    raise SystemExit(main())
