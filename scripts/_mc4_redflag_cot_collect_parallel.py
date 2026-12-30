# -*- coding: utf-8 -*-
"""并发生成 DeepSeek CoT 教师轨迹（用于思维链蒸馏）。

用法: python -X utf8 scripts/_mc4_redflag_cot_collect_parallel.py --limit 400 --workers 6 --tag cot_train400
输出: logs/tmp/_mc4/redflag_llm_grouped_cot/<tag>_raw.jsonl + summary.json
"""
from __future__ import annotations
import argparse, json, pathlib, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _mc4_redflag_teacher_eval import call, parse_decision, _key, metrics, _quiet_gate  # noqa: E402

TMP = ROOT / "logs/tmp/_mc4"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(TMP / "redflag_llm_grouped_cot/train_prompts.jsonl"))
    ap.add_argument("--out-dir", default=str(TMP / "redflag_llm_grouped_cot"))
    ap.add_argument("--limit", type=int, default=400)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--tag", default="cot_train400")
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--allow-peak", action="store_true")
    a = ap.parse_args()
    if _quiet_gate is not None and not a.allow_peak:
        rc = _quiet_gate(False, a.limit, who="_mc4_redflag_cot_collect_parallel")
        if rc is not None:
            return rc
    key = _key()
    if not key:
        print("no key"); return 1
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
    todo = [r for r in rows if r["id"] not in done]
    lock = threading.Lock()
    def one(r):
        last = None
        for attempt in range(3):
            try:
                content, usage = call(r["prompt"], key, a.model, a.max_tokens)
                dec, conf, score = parse_decision(content)
                return {"id": r["id"], "label_major_180d": r.get("label", r.get("label_first_180d", r.get("label_major_180d"))),
                        "decision": dec, "confidence": conf, "score": score, "content": content, "usage": usage}
            except Exception as e:  # noqa: BLE001
                last = e; time.sleep(2 * (attempt + 1))
        return {"id": r["id"], "error": f"{type(last).__name__}: {str(last)[:160]}"}
    t0 = time.time(); n_ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, r): r for r in todo}
        for fut in as_completed(futs):
            rec = fut.result()
            with lock:
                done[rec["id"]] = rec
                with raw_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if "error" not in rec: n_ok += 1
                n = len(done)
                if n % 10 == 0 or "error" in rec:
                    print(f"DONE {n}/{len(rows)} ok={n_ok} err={n-n_ok} t={time.time()-t0:.0f}s", flush=True)
    records = [done[r["id"]] for r in rows if r["id"] in done and "error" not in done[r["id"]]]
    y = [int(r.get("label_major_180d") or 0) for r in records]
    score = [float(r.get("score") or 0) for r in records]
    pred = [1 if r.get("decision") == "是" else 0 for r in records]
    summary = {"tag": a.tag, "n": len(records), "requested": len(rows),
               "decision_dist": {k: sum(1 for r in records if r.get("decision") == k) for k in ("是", "否", "?")},
               "metrics_score": metrics(y, score), "metrics_binary": metrics(y, pred),
               "errors": sum(1 for x in done.values() if "error" in x), "elapsed_s": round(time.time() - t0, 1)}
    (outdir / f"{a.tag}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("COT_PARALLEL_DONE", json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
