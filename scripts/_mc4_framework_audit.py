# -*- coding: utf-8 -*-
"""框架一致性审计（只读）：
- 文档算术/旧错误数字/必要当前标记；
- active PIT blind manifest/freeze 文件 hash 与 active 状态；
- 已知坏样必须红。
用法: python -X utf8 scripts/_mc4_framework_audit.py --selftest
      python -X utf8 scripts/_mc4_framework_audit.py --docs docs/mc4-distill-training-framework-20261215.md
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys, tempfile

REQUIRED_FRAMEWORK = ["v1.7", "79.26", "raw close", "WorkBuddy", "conflicts", "visible_trace", "_v3_blind_prompts_ob_pit", "86400"]
BAD_PATTERNS = [r"107\s*/\s*135\s*[:=＝]\s*79\.85", r"107/135\s*=\s*79\.85"]


def check_text(text: str, require_current: bool = True) -> list[str]:
    issues = []
    # ratio arithmetic check
    for m in re.finditer(r"(?<![\d./])(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*(?:=|＝)\s*(\d+(?:\.\d+)?)\s*%", text):
        a, b, c = float(m.group(1)), float(m.group(2)), float(m.group(3))
        if b and abs(a / b * 100 - c) > 0.05:
            issues.append(f"arithmetic_mismatch:{m.group(0)}")
    for pat in BAD_PATTERNS:
        if re.search(pat, text):
            issues.append("known_bad_ratio_text:" + pat)
    if require_current:
        for k in REQUIRED_FRAMEWORK:
            if k not in text:
                issues.append("missing_required_marker:" + k)
    return issues


def check_freeze(path: str) -> list[str]:
    issues = []
    p = pathlib.Path(path)
    if not p.exists(): return ["freeze_missing"]
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d.get("active"): issues.append("freeze_not_active")
    for fp, h in (d.get("files") or {}).items():
        q = pathlib.Path(fp)
        if not q.exists(): issues.append("freeze_file_missing:" + fp); continue
        if hashlib.sha256(q.read_bytes()).hexdigest() != h:
            issues.append("freeze_hash_mismatch:" + fp)
    return issues


def check_blind(manifest_path: str) -> list[str]:
    issues = []
    p = pathlib.Path(manifest_path)
    if not p.exists(): return ["blind_manifest_missing"]
    m = json.loads(p.read_text(encoding="utf-8"))
    if m.get("active") is not True or m.get("status") != "ACTIVE_PIT_LEDGER_BLIND_135":
        issues.append("blind_not_active_pit_ledger")
    pf = m.get("prompts_file")
    if pf:
        q = pathlib.Path(pf)
        if not q.exists(): issues.append("blind_prompts_missing")
        elif hashlib.sha256(q.read_bytes()).hexdigest() != m.get("prompts_sha256"):
            issues.append("blind_prompts_hash_mismatch")
    return issues


def selftest():
    good = "v1.7 107/135=79.26% raw close WorkBuddy conflicts visible_trace _v3_blind_prompts_ob_pit timeout 86400"
    bad = "v1.7 107/135=79.85% raw close WorkBuddy conflicts visible_trace _v3_blind_prompts_ob_pit timeout 86400"
    g = check_text(good); b = check_text(bad)
    ok = (g == []) and any(x.startswith("arithmetic_mismatch") or x.startswith("known_bad_ratio_text") for x in b)
    print("FRAMEWORK_AUDIT_SELFTEST", "PASS" if ok else "FAIL", {"good": g, "bad": b})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--docs", nargs="*", default=[]); ap.add_argument("--freeze", default=""); ap.add_argument("--blind", default="")
    a = ap.parse_args()
    if a.selftest: return selftest()
    res = {}
    for f in a.docs:
        p = pathlib.Path(f)
        req = "framework" in p.name.lower()
        res[f] = check_text(p.read_text(encoding="utf-8", errors="replace"), require_current=req) if p.exists() else ["missing_file"]
    if a.freeze: res[a.freeze] = check_freeze(a.freeze)
    if a.blind: res[a.blind] = check_blind(a.blind)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if all(not v for v in res.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
