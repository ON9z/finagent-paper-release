# -*- coding: utf-8 -*-
"""S5 生命周期闸（候选检查器；先 selftest，再用于产物）。
检查：训练 manifest 关键字段/与语料 system 一致性；split manifest；step_records 题级泄漏；
评测 JSON 结构；不修改产物，不替代最终判决。
用法：
  python -X utf8 scripts/_mc4_lifecycle_gate.py --selftest
  python -X utf8 scripts/_mc4_lifecycle_gate.py --train-manifest ... --corpus-dir ...
  python -X utf8 scripts/_mc4_lifecycle_gate.py --split-manifest ... --step-records ... --eval-json ...
"""
from __future__ import annotations
import argparse, json, pathlib, re, tempfile, sys

REQ_TRAIN = ["corpus", "corpus_sha256", "config", "base_snapshot", "quant",
             "runtime_flags", "loss_mode", "attention_impl", "packing",
             "versions", "n_train", "total_opt_steps", "by", "finished_at"]
REQ_RUNTIME = ["loss_hidden_chunk", "sdpa_no_gqa", "bf16_frozen", "raw_corpus", "target_raw"]

def check_train_manifest(path: str, corpus_dir: str | None = None) -> list[dict]:
    issues = []
    try:
        man = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        return [{"type": "manifest_unreadable", "detail": str(e)}]
    for k in REQ_TRAIN:
        if k not in man:
            issues.append({"type": "missing_field", "field": k})
    rf = man.get("runtime_flags") or {}
    for k in REQ_RUNTIME:
        if k not in rf:
            issues.append({"type": "missing_runtime_flag", "field": k})
    if corpus_dir:
        cdir = pathlib.Path(corpus_dir)
        raw = cdir / "raw.jsonl"
        if raw.exists():
            systems = set()
            n = 0
            for line in raw.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                n += 1
                try:
                    r = json.loads(line)
                    systems.add(r.get("system"))
                except Exception:
                    issues.append({"type": "corpus_json_bad", "line": n})
            if n != man.get("n_train"):
                issues.append({"type": "n_train_mismatch", "manifest": man.get("n_train"), "corpus_rows": n})
            if len(systems) > 1:
                issues.append({"type": "corpus_system_inconsistent", "systems": sorted(map(str, systems))[:5]})
            elif systems:
                corpus_sys = next(iter(systems))
                man_sys = man.get("system_prompt")
                if corpus_sys != man_sys:
                    issues.append({"type": "manifest_system_mismatch",
                                   "manifest_system_prompt": man_sys, "corpus_system_prompt": corpus_sys})
    return issues

def check_split_manifest(path: str) -> list[dict]:
    issues = []
    try:
        d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        return [{"type": "split_unreadable", "detail": str(e)}]
    if "train_sha" in d and "dev_sha" in d and d.get("train_sha") == d.get("dev_sha"):
        issues.append({"type": "train_dev_same_sha"})
    for k in ("n_train_samples", "n_dev_samples", "n_train_steps", "n_dev_steps"):
        if k in d and (not isinstance(d[k], int) or d[k] <= 0):
            issues.append({"type": "bad_split_count", "field": k, "value": d[k]})
    return issues

def check_step_records(path: str) -> list[dict]:
    issues = []
    qsplit = {}
    seen = set()
    n = 0
    try:
        lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    except Exception as e:
        return [{"type": "step_records_unreadable", "detail": str(e)}]
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        n += 1
        try:
            r = json.loads(line)
        except Exception:
            issues.append({"type": "step_json_bad", "line": i}); continue
        for k in ("id", "question_id", "prompt", "target"):
            if k not in r:
                issues.append({"type": "step_missing_field", "line": i, "field": k})
        sid = r.get("id")
        if sid in seen:
            issues.append({"type": "duplicate_step_id", "id": sid})
        seen.add(sid)
        qid = r.get("question_id")
        sp = r.get("question_split") or r.get("split")
        if qid and sp:
            if qid in qsplit and qsplit[qid] != sp:
                issues.append({"type": "question_cross_split", "question_id": qid,
                               "splits": [qsplit[qid], sp]})
            qsplit[qid] = sp
        # 弱泄漏检查：target 原样出现在 prompt 内（可作已知坏样本；不是完整后缀检查）
        t = r.get("target")
        p = r.get("prompt")
        if isinstance(t, str) and isinstance(p, str) and len(t) > 20 and t in p:
            issues.append({"type": "target_inside_prompt", "id": sid})
    return issues

def check_eval_json(path: str) -> list[dict]:
    issues = []
    try:
        d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        return [{"type": "eval_unreadable", "detail": str(e)}]
    if "summary" not in d:
        issues.append({"type": "eval_missing_summary"})
    rows = d.get("rows")
    if not isinstance(rows, list) or not rows:
        issues.append({"type": "eval_missing_rows"})
    else:
        if "summary" in d and d["summary"].get("n") not in (None, len(rows)):
            issues.append({"type": "eval_n_mismatch", "summary_n": d["summary"].get("n"), "rows": len(rows)})
        for i, r in enumerate(rows):
            if r.get("nll") is None and not r.get("skip"):
                issues.append({"type": "eval_row_no_nll_or_skip", "row": i, "id": r.get("id")})
    return issues

def selftest() -> int:
    fails = []
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        # good manifest/corpus
        cdir = td / "corpus"; cdir.mkdir()
        (cdir / "raw.jsonl").write_text(json.dumps({"id": "1", "prompt": "q", "target": "a", "system": "SYS"}, ensure_ascii=False) + "\n", encoding="utf-8")
        good_man = {"corpus": "x", "corpus_sha256": {"raw.jsonl": "h"}, "config": {}, "base_snapshot": "b",
                    "quant": "nf4", "runtime_flags": {k: 0 for k in REQ_RUNTIME}, "loss_mode": "hidden_chunk",
                    "attention_impl": "x", "packing": False, "versions": {}, "n_train": 1,
                    "total_opt_steps": 1, "by": "x", "finished_at": "t", "system_prompt": "SYS"}
        mp = td / "good.json"; mp.write_text(json.dumps(good_man), encoding="utf-8")
        got = check_train_manifest(str(mp), str(cdir))
        ok = got == []; print("GOOD_MANIFEST", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("good_manifest")
        # bad: system mismatch
        bad = dict(good_man); bad["system_prompt"] = "WRONG"
        bp = td / "bad.json"; bp.write_text(json.dumps(bad), encoding="utf-8")
        got = check_train_manifest(str(bp), str(cdir))
        ok = any(x["type"] == "manifest_system_mismatch" for x in got)
        print("BAD_SYSTEM_MISMATCH", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("bad_sys")
        # bad: missing runtime flag
        bad2 = dict(good_man); bad2["runtime_flags"] = {}
        bp2 = td / "bad2.json"; bp2.write_text(json.dumps(bad2), encoding="utf-8")
        got = check_train_manifest(str(bp2), str(cdir))
        ok = any(x["type"] == "missing_runtime_flag" for x in got)
        print("BAD_MISSING_FLAG", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("bad_flag")
        # bad split same sha
        sp = td / "split.json"; sp.write_text(json.dumps({"train_sha": "x", "dev_sha": "x"}), encoding="utf-8")
        got = check_split_manifest(str(sp))
        ok = any(x["type"] == "train_dev_same_sha" for x in got)
        print("BAD_SPLIT_SAME_SHA", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("bad_split")
        # step records: cross split + target in prompt
        steps = td / "steps.jsonl"
        with steps.open("w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "1", "question_id": "q1", "question_split": "train", "prompt": "x", "target": "TARGETTARGETTARGETTARGET"}, ensure_ascii=False) + "\n")
            f.write(json.dumps({"id": "2", "question_id": "q1", "question_split": "dev", "prompt": "contains TARGETTARGETTARGETTARGET here", "target": "TARGETTARGETTARGETTARGET"}, ensure_ascii=False) + "\n")
        got = check_step_records(str(steps))
        ok = any(x["type"] == "question_cross_split" for x in got) and any(x["type"] == "target_inside_prompt" for x in got)
        print("BAD_STEP_LEAK", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("bad_steps")
        # good eval
        ej = td / "eval.json"; ej.write_text(json.dumps({"summary": {"n": 1}, "rows": [{"id": "a", "nll": 1.0}]}), encoding="utf-8")
        got = check_eval_json(str(ej)); ok = got == []
        print("GOOD_EVAL", "PASS" if ok else "FAIL", got)
        if not ok: fails.append("good_eval")
    print("LIFECYCLE_GATE_SELFTEST", "PASS" if not fails else "FAIL", "fails", fails)
    return 0 if not fails else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--train-manifest"); ap.add_argument("--corpus-dir")
    ap.add_argument("--split-manifest"); ap.add_argument("--step-records"); ap.add_argument("--eval-json")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    res = {}
    if a.train_manifest:
        res["train_manifest"] = check_train_manifest(a.train_manifest, a.corpus_dir)
    if a.split_manifest:
        res["split_manifest"] = check_split_manifest(a.split_manifest)
    if a.step_records:
        res["step_records"] = check_step_records(a.step_records)
    if a.eval_json:
        res["eval_json"] = check_eval_json(a.eval_json)
    total = sum(len(v) for v in res.values())
    print(json.dumps({"n_issues": total, "detail": res}, ensure_ascii=False, indent=2))
    return 0 if total == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
