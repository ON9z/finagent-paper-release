# -*- coding: utf-8 -*-
"""Step records 分桶/质量/关键步权重 v3（2026-12-16）
输入：`_v2_step_records.jsonl`（step_records）+ `_v3_cot_audit_report.jsonl`（record-level audit）
输出：`_v3_step_records.jsonl`（带 quality_score/key_step_weight/audit_status/桶）、`_v3_step_buckets_summary.json`
报表同时给题级 n（unique question_id/record）与步级 n（step records）；280/289 step 不是独立样本。
"""
from __future__ import annotations
import argparse, json, pathlib, sys, time
from collections import Counter, defaultdict
HERE = pathlib.Path(__file__).resolve().parent
TMP = pathlib.Path("logs/tmp/_mc4")


def bucket_row(x):
    tt = int(x.get("target_tokens") or 0)
    tb = "<128" if tt < 128 else ("128-256" if tt < 256 else ("256-384" if tt < 384 else "384-512"))
    return {"section": f"S{x.get('step_num')}", "horizon": x.get("horizon"), "target_tok_bucket": tb,
            "s5_structure": x.get("s5_structure") or "NA", "atom_type": x.get("atom_type") or "NA",
            "prompt_version": x.get("prompt_version") or "unknown", "pit_version": x.get("pit_version") or "unknown",
            "split": x.get("question_split")}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--steps", default=str(TMP / "_v2_step_records.jsonl"))
    ap.add_argument("--audit", default=str(TMP / "_v3_cot_audit_report.jsonl"))
    ap.add_argument("--out", default=str(TMP / "_v3_step_records.jsonl"))
    ap.add_argument("--summary", default=str(TMP / "_v3_step_buckets_summary.json"))
    a = ap.parse_args()
    steps = [json.loads(l) for l in pathlib.Path(a.steps).read_text(encoding="utf-8").splitlines() if l.strip()]
    audit_map = {}
    p = pathlib.Path(a.audit)
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); audit_map[r["id"]] = r
    out = []
    q_scores = defaultdict(list)
    for x in steps:
        ar = audit_map.get(x.get("record")) or {}
        st = ar.get("status", "UNKNOWN")
        qscore = 1.0 if st == "PASS" else (0.5 if st == "WARN" else (0.0 if st == "QUARANTINE" else None))
        rec = dict(x)
        rec["audit_status"] = st.lower() if st else "unknown"
        rec["quality_score"] = qscore
        rec["key_step_weight"] = float(x.get("key_step_weight") or 1.0)
        rec["buckets"] = bucket_row(x)
        out.append(rec)
        if qscore is not None:
            q_scores[x.get("record")].append(qscore)
    pathlib.Path(a.out).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n", encoding="utf-8")
    by_q = {q: sum(v) / len(v) for q, v in q_scores.items() if v}
    # bucket summaries
    def agg(fn):
        d = defaultdict(lambda: {"n_steps": 0, "tokens": 0, "quality_sum": 0.0, "n_quality": 0})
        for x in out:
            k = str(fn(x)); d[k]["n_steps"] += 1; d[k]["tokens"] += int(x.get("target_tokens") or 0)
            if x.get("quality_score") is not None:
                d[k]["quality_sum"] += x["quality_score"]; d[k]["n_quality"] += 1
        return {k: {"n_steps": v["n_steps"], "tokens": v["tokens"],
                    "avg_quality": round(v["quality_sum"] / v["n_quality"], 3) if v["n_quality"] else None} for k, v in sorted(d.items())}
    summ = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "n_steps": len(out),
            "n_questions": len({x.get("question_id") or x.get("record") for x in out}),
            "n_records": len({x.get("record") for x in out}),
            "note": "题级 n 与步级 n 分开；步级不是独立样本",
            "audit_status_counts": dict(Counter(x["audit_status"] for x in out)),
            "by_section": agg(lambda x: f"S{x.get('step_num')}"),
            "by_horizon": agg(lambda x: x.get("horizon")),
            "by_target_tokens": agg(lambda x: x["buckets"]["target_tok_bucket"]),
            "by_s5_structure": agg(lambda x: x["buckets"]["s5_structure"]),
            "by_pit_version": agg(lambda x: x["buckets"]["pit_version"]),
            "by_split": agg(lambda x: x["buckets"]["split"]),
            "question_avg_quality_dist": dict(Counter(round(v, 2) for v in by_q.values())),
            "rule_version": "step_buckets_v3_20261216"}
    pathlib.Path(a.summary).write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print("STEP_BUCKETS", json.dumps({k: summ[k] for k in ("n_steps", "n_questions", "n_records", "audit_status_counts", "by_s5_structure")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
