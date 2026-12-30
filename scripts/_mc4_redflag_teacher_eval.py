# -*- coding: utf-8 -*-
"""2.16 风险事件 LLM 老师基线（DeepSeek）：对 prompts 做分析/判断→解析风险等级→与未来事件标签评估。

用法:
  python -X utf8 scripts/_mc4_redflag_teacher_eval.py --selftest
  python -X utf8 scripts/_mc4_redflag_teacher_eval.py --src logs/tmp/_mc4/redflag_llm/test_prompts.jsonl --limit 50 --tag ds_test50
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    from evals._quiet_hours import gate as _quiet_gate
except Exception:
    _quiet_gate = None


def _key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def parse_risk_level(text: str) -> str:
    """兼容旧接口；新任务用 parse_decision。"""
    return parse_decision(text)[0]


def parse_decision(text: str) -> tuple[str, float, float]:
    """解析二值判断：返回 (是/否/?, confidence 0-100, score)。
    score: 是 -> +conf/100, 否 -> -conf/100, 缺 -> 0；AUC 用 score，二值预测用是/否。
    支持 CoT 末尾「步骤4 最终判断\\n**否**」与 direct「结论：是」。
    """
    t = text or ""
    dec = "?"
    pats = [
        r"(?:最终判断|判断|结论|答案)\s*[：:=是为\*]*\s*\n*\s*\*{0,2}\s*(是|否)",
        r"(?:是否(?:会)?出现[^\n]{0,30})[：:是为\s]*\*{0,2}\s*(是|否)",
        r"\*\*(是|否)\*\*",
        r"^\s*\*{0,2}\s*(是|否)\*{0,2}\s*[。．.，,\s]",
    ]
    for pat in pats:
        m = re.search(pat, t)
        if m:
            dec = m.group(1)
            break
    if dec == "?":
        head = t[:160]
        m2 = re.search(r"(是|否)", head)
        dec = m2.group(1) if m2 else "?"
    mc = re.search(r"置信度\s*[：:=是为\*]*\s*(\d{1,3})", t)
    conf = float(min(100, int(mc.group(1)))) if mc else 50.0
    if dec == "是":
        score = conf / 100.0
    elif dec == "否":
        score = -conf / 100.0
    else:
        score = 0.0
    return dec, conf, score


def call(prompt: str, key: str, model: str, max_tokens: int) -> tuple[str, dict]:
    sysmsg = "你是严谨的A股风控分析师。只根据给定数据判断风险并说明依据。"
    body = json.dumps({"model": model, "messages": [{"role": "system", "content": sysmsg},
                                                    {"role": "user", "content": prompt}],
                       "temperature": 0.0, "max_tokens": max_tokens}).encode("utf-8")
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    msg = (j.get("choices") or [{}])[0].get("message") or {}
    return (msg.get("content") or "").strip(), j.get("usage") or {}


def metrics(y, score) -> dict:
    import numpy as np
    from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

    y = np.asarray(y, int); s = np.asarray(score, float)
    out = {"n": int(len(y)), "pos": int(y.sum())}
    if len(set(y.tolist())) < 2:
        return out
    out["roc_auc"] = round(float(roc_auc_score(y, s)), 4)
    out["pr_auc"] = round(float(average_precision_score(y, s)), 4)
    fpr, tpr, _ = roc_curve(y, s)
    for q in (0.01, 0.05):
        idx = np.where(fpr <= q)[0]
        out[f"recall_at_fpr_{q:.0%}"] = round(float(tpr[idx].max()), 4) if len(idx) else None
    return out


def selftest() -> int:
    assert parse_decision("判断：是\n置信度：80\n依据：...")[0] == "是"
    assert parse_decision("结论：否，置信度：70")[0] == "否"
    assert parse_decision("无法确定")[0] == "?"
    m = metrics([0, 0, 1, 1], [-0.8, -0.7, 0.7, 0.9])
    assert m["roc_auc"] == 1.0
    print("REDFLAG_TEACHER_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", default=str(ROOT / "logs/tmp/_mc4/redflag_llm/test_prompts.jsonl"))
    ap.add_argument("--out-dir", default=str(ROOT / "logs/tmp/_mc4/redflag_llm"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default="ds_pilot")
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--allow-peak", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if _quiet_gate is not None and not a.allow_peak:
        rc = _quiet_gate(False, 1, who="_mc4_redflag_teacher_eval")
        if rc is not None:
            return rc
    key = _key()
    if not key:
        print("⛔ DEEPSEEK_API_KEY missing"); return 1
    rows = [json.loads(l) for l in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.limit:
        rows = rows[:a.limit]
    outdir = pathlib.Path(a.out_dir); outdir.mkdir(parents=True, exist_ok=True)
    raw_path = outdir / f"{a.tag}_raw.jsonl"
    done = {}
    if raw_path.exists():
        for l in raw_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); done[r["id"]] = r
    records = []
    for i, r in enumerate(rows):
        if r["id"] in done:
            records.append(done[r["id"]]); continue
        try:
            content, usage = call(r["prompt"], key, a.model, a.max_tokens)
            dec, conf, score = parse_decision(content)
            rec = {"id": r["id"], "label_major_180d": r.get("label", r.get("label_first_180d", r.get("label_major_180d"))),
                   "decision": dec, "confidence": conf, "score": score,
                   "risk_level": dec, "content": content, "usage": usage}
        except Exception as e:  # noqa: BLE001
            rec = {"id": r["id"], "label_major_180d": r.get("label", r.get("label_first_180d", r.get("label_major_180d"))),
                   "decision": "?", "confidence": 0, "score": 0.0,
                   "risk_level": "?", "error": f"{type(e).__name__}: {str(e)[:200]}"}
        with raw_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        records.append(rec)
        print("GEN", i + 1, "/", len(rows), rec["id"], rec.get("decision"), rec.get("confidence"), flush=True)
        time.sleep(0.4)
    y = [int(r.get("label", r.get("label_first_180d", r.get("label_major_180d"))) or 0) for r in records]
    score = [float(r.get("score") if r.get("score") is not None else 0.0) for r in records]
    pred_pos = [1 if r.get("decision") == "是" else 0 for r in records]
    acc = sum(int(p == yy) for p, yy in zip(pred_pos, y)) / max(1, len(y))
    summary = {"tag": a.tag, "model": a.model, "n": len(records),
               "decision_dist": {k: sum(1 for r in records if r.get("decision") == k) for k in ("是", "否", "?")},
               "metrics_score": metrics(y, score), "metrics_binary_yes": metrics(y, pred_pos),
               "binary_yes_accuracy": round(acc, 4),
               "errors": sum(1 for r in records if r.get("error"))}
    (outdir / f"{a.tag}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TEACHER_SUMMARY", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
