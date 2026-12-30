# -*- coding: utf-8 -*-
"""PIT 运行时硬闸（v1.5，顾问复核 P1）：训练/评测语料入口校验。
- 对 D1-schema / D1-CoT 语料的 assistant 目标检查：future dates（忽略公告覆盖说明语境）、evidence data_date>as_of、
  缺日期/空目标/JSON 坏；以及 legacy 前复权提示（旧 pit_pack 未去复权因子泄漏）计数。
- 默认 --mode report 只报告；--mode hard 时 p0 违规（未来日期/坏 JSON/缺日期）直接 rc=1；
  legacy_qfq 默认也视为 hard（需 --allow-legacy-qfq 才放行并记录为风险披露）。
用法：
  python -X utf8 scripts/_mc4_pit_gate.py --mode report
  python -X utf8 scripts/_mc4_pit_gate.py --mode hard
  python -X utf8 scripts/_mc4_pit_gate.py --selftest
"""
from __future__ import annotations
import argparse, json, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = pathlib.Path("logs/tmp/_mc4")
DATE_RE = re.compile(r"(20\d{2}-\d{2}-\d{2})")


def dates_after(txt, as_of):
    """返回 [(date,ctx)]：忽略公告覆盖说明/边界描述语境。"""
    bad = []
    for m in DATE_RE.finditer(txt or ""):
        d = m.group(1)
        if not as_of or d <= as_of:
            continue
        ctx = txt[max(0, m.start() - 28):min(len(txt), m.end() + 28)]
        if ("覆盖" in ctx and ("公告" in ctx or "表" in ctx or "起" in ctx)):
            continue
        bad.append({"date": d, "ctx": ctx.replace("\n", " ")[:160]})
    return bad


def check_schema_row(r):
    issues = []; warnings = []
    as_of = str(r.get("date") or "")
    target = str(r.get("target") or "")
    prompt = str(r.get("prompt") or "")
    if not as_of:
        issues.append("missing_date")
    if not target.strip():
        issues.append("empty_target")
    # legacy qfq prompt check
    if "前复权" in prompt and "不复权 raw" not in prompt:
        warnings.append("legacy_qfq_unverified")
    try:
        j = json.loads(target)
        if isinstance(j, dict) and "dims" in j:
            def walk(x):
                if isinstance(x, dict):
                    if "data_date" in x and isinstance(x["data_date"], str) and re.match(r"20\d{2}-\d{2}-\d{2}", x["data_date"]):
                        if as_of and x["data_date"] > as_of:
                            issues.append(f"evidence_data_date_late:{x['data_date']}")
                    for v in x.values(): walk(v)
                elif isinstance(x, list):
                    for v in x: walk(v)
            walk(j)
            for dd in dates_after(json.dumps(j, ensure_ascii=False), as_of):
                if not any(dd["date"] in x for x in issues):
                    issues.append(f"late_date:{dd['date']}")
    except Exception:
        # schema rows expected JSON target
        issues.append("invalid_json_target")
    return issues, warnings


def check_cot_row(r):
    issues = []; warnings = []
    as_of = str(r.get("date") or "")
    target = str(r.get("target") or "")
    prompt = str(r.get("prompt") or "")
    if not as_of:
        issues.append("missing_date")
    if not target.strip():
        issues.append("empty_target")
    if "前复权" in prompt and "不复权 raw" not in prompt:
        warnings.append("legacy_qfq_unverified")
    bad = dates_after(target, as_of)
    for d in bad[:5]:
        issues.append(f"target_late_date:{d['date']}")
    # also prompt PIT pack should not contain dates after cutoff except coverage/rule; check prompt late dates lightly
    return issues, warnings


def check_file(path, kind):
    p = pathlib.Path(path)
    if not p.exists():
        return {"path": str(p), "missing_file": True}
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    res = {"path": str(p), "kind": kind, "n": len(rows), "n_with_issues": 0, "n_legacy_qfq": 0,
           "issues": [], "examples": []}
    for r in rows:
        iss, war = check_schema_row(r) if kind == "schema" else check_cot_row(r)
        if iss:
            res["n_with_issues"] += 1
            if len(res["examples"]) < 8:
                res["examples"].append({"id": r.get("id"), "date": r.get("date"), "issues": iss[:4]})
            res["issues"].extend(iss)
        if "legacy_qfq_unverified" in war:
            res["n_legacy_qfq"] += 1
    res["issues"] = sorted(set(res["issues"]))[:20]
    res["p0_ok"] = (res["n_with_issues"] == 0)
    res["legacy_qfq_ok"] = (res["n_legacy_qfq"] == 0)
    return res


def selftest():
    good_s = {"id": "g", "date": "2024-04-26", "prompt": "不复权 raw 口径", "target": json.dumps({"dims": {"x": {"evidence": [{"data_date": "2024-04-26"}]}}}, ensure_ascii=False)}
    bad_s = {"id": "b", "date": "2024-04-26", "prompt": "不复权 raw 口径", "target": json.dumps({"dims": {"x": {"evidence": [{"data_date": "2024-05-01"}]}}}, ensure_ascii=False)}
    legacy = {"id": "l", "date": "2024-04-26", "prompt": "收盘 123（前复权）", "target": json.dumps({"dims": {}}, ensure_ascii=False)}
    ga, gw = check_schema_row(good_s); ba, bw = check_schema_row(bad_s); la, lw = check_schema_row(legacy)
    cov = dates_after("公告表覆盖从 2026-05-18 起，本日期之前无覆盖", "2024-04-26")
    checks = {"good_clean": not ga and not gw, "bad_late_red": any("evidence_data_date_late" in x for x in ba),
              "legacy_qfq_flag": "legacy_qfq_unverified" in lw, "coverage_note_ignored": cov == []}
    ok = all(checks.values())
    print("PIT_GATE_SELFTEST", "PASS" if ok else "FAIL", json.dumps(checks, ensure_ascii=False))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["report", "hard"], default="report")
    ap.add_argument("--schema", default=str(TMP / "v2_d1_raw/raw.jsonl"))
    ap.add_argument("--cot", default=str(TMP / "v2_d1_cot_raw/raw.jsonl"))
    ap.add_argument("--allow-legacy-qfq", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    res = {"schema": check_file(a.schema, "schema"), "cot": check_file(a.cot, "cot")}
    hard_fail = False
    for k, r in res.items():
        if r.get("missing_file"):
            hard_fail = True
            continue
        if not r.get("p0_ok"):
            hard_fail = True
        if not r.get("legacy_qfq_ok") and not a.allow_legacy_qfq:
            hard_fail = True
    out = {"mode": a.mode, "result": res, "hard_fail": hard_fail, "allow_legacy_qfq": a.allow_legacy_qfq}
    print("PIT_GATE", json.dumps(out, ensure_ascii=False))
    return 1 if (a.mode == "hard" and hard_fail) else 0


if __name__ == "__main__":
    raise SystemExit(main())
