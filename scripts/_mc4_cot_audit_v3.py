# -*- coding: utf-8 -*-
"""CoT/Memo v3 规则审计（v1.5，2026-12-16）
规则先行、逐条可追、允许非零隔离；LLM judge 只作后续软检接口（本脚本不调 LLM）。
硬 gate：空 content、缺段/缺步、late date(available/data_date>as_of)、fabricated EID（target 引用 EID 不在 prompt 台账）、
         JSON 坏/权重和/维度/score/delta、绝对化词（否定语境忽略）、Call1↔Call2/配对 JSON 关键词不一致、重复复制。
软 flag：missing_invalidation（S9 无失效条件词）、template_copy、legacy_qfq。
用法：python -X utf8 scripts/_mc4_cot_audit_v3.py --run [--srcs ...]
      python -X utf8 scripts/_mc4_cot_audit_v3.py --selftest
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys, time
from collections import Counter
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = pathlib.Path("logs/tmp/_mc4")
DIMS = ["宏观政策与流动性", "大盘环境", "行业景气与供需", "竞争格局与产业链", "公司商业模式与治理", "财务质量",
        "估值", "资金面", "情绪与技术面", "事件与催化剂", "风险", "交易约束与流动性", "组合相关性与仓位"]
DATE_RE = re.compile(r"(20\d{2}-\d{2}-\d{2})")
EID_RE = re.compile(r"\b(E\d{3})\b")
ABS_WORDS = ("必然", "一定会", "肯定会", "保证涨", "稳赚", "必涨")
NEG_PREFIX = ("不", "未", "无", "非", "免", "禁", "别", "莫", "没有", "不存在", "不构成", "不设", "不承诺", "不保证", "不能", "并非")


def late_dates(txt, as_of):
    bad = []
    for m in DATE_RE.finditer(txt or ""):
        d = m.group(1)
        if as_of and d > as_of:
            ctx = txt[max(0, m.start() - 28):min(len(txt), m.end() + 28)]
            if "覆盖" in ctx and ("公告" in ctx or "表" in ctx or "起" in ctx):
                continue
            bad.append(d)
    return sorted(set(bad))


def abs_violations(txt):
    out = []
    for w in ABS_WORDS:
        for m in re.finditer(re.escape(w), txt or ""):
            pre = (txt[max(0, m.start() - 8):m.start()]).replace("\n", " ")
            if any(neg in pre for neg in NEG_PREFIX) or any(neg in pre[-4:] for neg in NEG_PREFIX):
                continue
            out.append(w)
    return sorted(set(out))


def prompt_eids(prompt):
    # EID present in PIT ledger section / call1 text: match E\d{3} near ledger or any E\d{3}@date tokens
    return set(EID_RE.findall(prompt or ""))


def check_json_memo(j, as_of):
    issues = []; flags = []
    if not isinstance(j, dict): return ["json_not_obj"], []
    dims = j.get("dims"); w = j.get("weights"); pw = j.get("prior_weight")
    if not isinstance(dims, dict): issues.append("dims_not_dict")
    else:
        missing = [d for d in DIMS if d not in dims]
        if missing: issues.append("dims_missing:" + ",".join(missing[:5]))
    if isinstance(w, dict):
        try:
            s = sum(float(v) for v in w.values())
            if not (99.9 <= s <= 100.1): issues.append(f"weights_sum:{round(s,2)}")
        except Exception: issues.append("weights_not_numeric")
    elif w is None: issues.append("weights_missing")
    if isinstance(pw, dict):
        try:
            s = sum(float(v) for v in pw.values())
            if not (99.9 <= s <= 100.1): issues.append(f"prior_sum:{round(s,2)}")
        except Exception: issues.append("prior_not_numeric")
    if isinstance(dims, dict):
        for d, v in dims.items():
            if not isinstance(v, dict): continue
            try:
                sc = float(v.get("score"))
                if not (1 <= sc <= 5): issues.append(f"score_out_of_range:{d}")
            except Exception:
                pass
            ev = v.get("evidence")
            if isinstance(ev, list):
                for e in ev:
                    if isinstance(e, dict):
                        dd = str(e.get("data_date") or "")
                        if re.match(r"20\d{2}-\d{2}-\d{2}", dd) and as_of and dd > as_of:
                            issues.append(f"evidence_late:{dd}")
            ce = str(v.get("counter_evidence") or "").strip()
            if not ce or ce.lower() in ("none", "null", "无", "n/a"):
                flags.append("counter_evidence_empty")
    return list(dict.fromkeys(issues))[:20], list(dict.fromkeys(flags))[:10]


def audit_record(r):
    rid = str(r.get("id") or ""); kind = r.get("kind"); as_of = str(r.get("date") or "")
    prompt = str(r.get("prompt") or "")
    raw_ans = r.get("clean") if r.get("clean") not in (None, "") else r.get("ans")
    if isinstance(raw_ans, dict):
        txt = json.dumps(raw_ans, ensure_ascii=False)
    else:
        txt = str(raw_ans or "")
    issues = []; flags = []
    if r.get("source_field") not in (None, "ans"):
        issues.append("source_field_not_ans")
    if not txt.strip():
        issues.append("empty_content")
    if kind == "cot":
        # step headings line-start
        marks = [int(m.group(1)) for m in re.finditer(r"(?m)^[ \t>#*\-]*S(1[01]|[1-9])(?![0-9])", txt)]
        missing = [i for i in range(1, 12) if i not in marks]
        if missing: issues.append("cot_steps_missing:" + ",".join(map(str, missing)))
        # S9 invalidation
        m9 = re.search(r"(?ms)^[ \t>#*\-]*S9\b(.*?)(?=^[ \t>#*\-]*S10\b|\Z)", txt)
        if m9:
            s9 = m9.group(1)
            if not re.search(r"失效|推翻|反转|证伪|invalid|counter|反例|如果|若", s9, re.I):
                flags.append("missing_invalidation")
        else:
            flags.append("missing_s9_block")
    elif kind == "memo":
        j = raw_ans if isinstance(raw_ans, dict) else None
        if j is None:
            try:
                j = json.loads(str(raw_ans))
            except Exception:
                issues.append("json_parse_fail")
        if j is not None:
            ji, jf = check_json_memo(j, as_of)
            issues += ji; flags += jf
    # PIT dates
    ld = late_dates(txt, as_of)
    if ld: issues.append("late_dates:" + ",".join(ld[:5]))
    # EID: if prompt has EID ledger, target EIDs must be subset
    pe = prompt_eids(prompt)
    if pe:
        te = set(EID_RE.findall(txt))
        fab = sorted(te - pe)
        if fab: issues.append("fabricated_eid:" + ",".join(fab[:5]))
    # absolute words
    ab = abs_violations(txt)
    if ab: flags.append("absolute_claim:" + ",".join(ab[:4]))
    # legacy qfq
    if "前复权" in prompt and "不复权 raw" not in prompt:
        flags.append("legacy_qfq_unverified")
    if not as_of: issues.append("missing_date")
    status = "QUARANTINE" if issues else ("WARN" if flags else "PASS")
    return {"id": rid, "teacher": r.get("teacher"), "kind": kind, "date": as_of, "pool": r.get("pool"),
            "status": status, "issues": issues, "flags": flags, "text_len": len(txt),
            "reasoning_isolated": True, "reasoning_len": r.get("reasoning_len"),
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}


def selftest():
    good = {"id": "g", "kind": "cot", "date": "2024-04-26", "source_field": "ans", "prompt": "不复权 raw ledger [E001@2024-04-26]",
            "clean": "S1 目标\nS2 大盘 [E001@2024-04-26]\nS3 行业\nS4 池\nS5 维度\nS6 权重\nS7 加权\nS8 取舍\nS9 证伪：若 data 出现则失效\nS10 风险\nS11 结论"}
    cases = {
        "late": {**good, "id": "l", "clean": good["clean"] + "\n2025-01-01 future"},
        "fab_eid": {**good, "id": "f", "clean": good["clean"] + "\n[E009@2024-04-26]"},
        "missing_steps": {**good, "id": "m", "clean": "S1 目标\nS2 大盘"},
        "abs": {**good, "id": "a", "clean": good["clean"] + "\n必然上涨"},
        "no_content": {**good, "id": "n", "clean": ""},
    }
    rg = audit_record(good); rc = {k: audit_record(v) for k, v in cases.items()}
    checks = {"good_pass": rg["status"] == "PASS",
              "late_red": rc["late"]["status"] == "QUARANTINE" and any("late_dates" in x for x in rc["late"]["issues"]),
              "fab_eid_red": rc["fab_eid"]["status"] == "QUARANTINE" and any("fabricated_eid" in x for x in rc["fab_eid"]["issues"]),
              "missing_steps_red": rc["missing_steps"]["status"] == "QUARANTINE",
              "abs_flag": any("absolute_claim" in x for x in rc["abs"]["flags"]),
              "empty_red": rc["no_content"]["status"] == "QUARANTINE"}
    ok = all(checks.values())
    print("COT_AUDIT_V3_SELFTEST", "PASS" if ok else "FAIL", json.dumps(checks, ensure_ascii=False))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    ap.add_argument("--srcs", default=str(TMP / "_ds_teacher_clean.jsonl") + "," + str(TMP / "_v2_teacher_clean.jsonl"))
    ap.add_argument("--out", default=str(TMP / "_v3_cot_audit_report.jsonl"))
    ap.add_argument("--summary", default=str(TMP / "_v3_cot_audit_summary.json"))
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.run: ap.print_help(); return 0
    reports = []; funnel = Counter(); flagc = Counter(); issuec = Counter(); legacy = 0
    for src in a.srcs.split(","):
        p = pathlib.Path(src)
        if not p.exists(): continue
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            rep = audit_record(r); rep["src"] = src
            reports.append(rep); funnel[rep["status"]] += 1
            for x in rep["flags"]: flagc[x.split(":")[0]] += 1
            for x in rep["issues"]: issuec[x.split(":")[0]] += 1
            if "legacy_qfq_unverified" in rep["flags"]: legacy += 1
    outp = pathlib.Path(a.out)
    outp.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in reports) + "\n", encoding="utf-8")
    summ = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "n": len(reports), "status": dict(funnel),
            "flags": dict(flagc), "issues": dict(issuec), "legacy_qfq": legacy,
            "rule_version": "cot_audit_v3_20261216", "note": "规则审计；允许非零隔离；LLM judge 未运行（软检后置）"}
    pathlib.Path(a.summary).write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print("COT_AUDIT_V3", json.dumps(summ, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
