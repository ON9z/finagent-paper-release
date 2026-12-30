# -*- coding: utf-8 -*-
"""S5 主张/数字/阈值一致性检查（只报告候选，不做最终裁决）。
用法：
  python -X utf8 scripts/_mc4_claim_check.py --selftest
  python -X utf8 scripts/_mc4_claim_check.py --files docs/a.md docs/b.md
纪律：已知坏样本必须红；只检查可机械发现的算术/文本冲突，不把所有不同阶段的阈值当矛盾。
"""
from __future__ import annotations
import argparse, json, pathlib, re, sys

ISSUE_TYPES = {"arithmetic_mismatch", "threshold_scope_missing", "missingness_scope_missing"}

def check_ratios(text: str) -> list[dict]:
    out = []
    # 匹配 107/135=79.85% 或 107/135 = 79.26%
    for m in re.finditer(r"(?<![\d./])(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*(?:=|＝)\s*(\d+(?:\.\d+)?)\s*%", text):
        a, b, c = float(m.group(1)), float(m.group(2)), float(m.group(3))
        if b == 0:
            continue
        actual = a / b * 100.0
        if abs(actual - c) > 0.05:
            out.append({"type": "arithmetic_mismatch", "match": m.group(0),
                        "expected_pct": round(actual, 4), "claimed_pct": c})
    return out

def check_thresholds(text: str) -> list[dict]:
    out = []
    has_06 = bool(re.search(r"κ\s*[≥>]=?\s*0\.6|kappa\s*[≥>]=?\s*0\.6", text))
    has_07 = bool(re.search(r"κ\s*/\s*α\s*[≥>]=?\s*0\.7|κ\s*[≥>]=?\s*0\.7|kappa\s*[≥>]=?\s*0\.7", text))
    if has_06 and has_07:
        # 只有出现阶段/适用标记时才可能不冲突；机械检查只报“需核对阶段”
        scoped = any(k in text for k in ("适用阶段", "数据准入", "学生评测", "停训闸", "适用："))
        if not scoped:
            out.append({"type": "threshold_scope_missing",
                        "detail": "文本同时出现 κ>=0.6 与 κ(或 κ/α)>=0.7，未见阶段/适用标记"})
    # schema 98/99/95 同文并存也不直接判矛盾，只提示检查范围（避免误杀分阶段表）
    return out

def check_missingness(text: str) -> list[dict]:
    out = []
    has_15 = bool(re.search(r"(不可评|缺失|missing).{0,20}(≤\s*15%|<=?\s*15\s*%)|(≤\s*15%|<=?\s*15\s*%).{0,20}(不可评|缺失|missing)", text))
    has_28 = bool(re.search(r"28\s*/\s*135|至多\s*28|允许.{0,6}28.{0,8}不可评|20\.7\s*%", text))
    if has_15 and has_28:
        scoped = any(k in text for k in ("阶段不同", "不同阶段", "预算", "观测上限", "敏感性", "适用阶段"))
        if not scoped:
            out.append({"type": "missingness_scope_missing",
                        "detail": "同文同时出现 <=15% 上限与 28/135(20.7%) 不可评，未见阶段/口径区分"})
    return out

def check_text(text: str) -> list[dict]:
    return check_ratios(text) + check_thresholds(text) + check_missingness(text)

def selftest() -> int:
    bad_cases = [
        ("107/135=79.85%", "arithmetic_mismatch"),
        ("judge κ≥0.6；LLM judge κ/α≥0.7", "threshold_scope_missing"),
        ("不可评率上限≤15%；允许至多28题不可评=20.7%", "missingness_scope_missing"),
    ]
    good_cases = [
        "107/135=79.26%",
        "数据准入 κ≥0.7（适用阶段：judge 校准）；人工双标 κ≥0.6 仅作最低线",
        "不可评率预算按 20% 规划：允许至多28/135；另一个口径才是观测上限≤15%（阶段不同）",
    ]
    fails = []
    for txt, want in bad_cases:
        got = [x["type"] for x in check_text(txt)]
        ok = want in got
        print("BAD", "PASS" if ok else "FAIL", want, got)
        if not ok: fails.append(txt)
    for txt in good_cases:
        got = check_text(txt)
        ok = len(got) == 0
        print("GOOD", "PASS" if ok else "FAIL", txt, got)
        if not ok: fails.append(txt)
    print("CLAIM_CHECK_SELFTEST", "PASS" if not fails else "FAIL", "bad", len(bad_cases), "good", len(good_cases))
    return 0 if not fails else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--files", nargs="*", default=[])
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    issues = []
    for f in a.files:
        p = pathlib.Path(f)
        if not p.exists():
            print("MISSING", f); continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for it in check_text(txt):
            it["file"] = f
            issues.append(it)
    print(json.dumps({"n_issues": len(issues), "issues": issues}, ensure_ascii=False, indent=2))
    return 0 if not issues else 1

if __name__ == "__main__":
    raise SystemExit(main())
