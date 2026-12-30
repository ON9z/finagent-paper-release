# -*- coding: utf-8 -*-
"""2.16 风险事件：本地 Qwen2.5-7B（base / adapter）生成评测（内容判断，不考格式）。

用法:
  python -X utf8 scripts/_mc4_redflag_local_gen_eval.py --src logs/tmp/_mc4/redflag_llm/test_prompts.jsonl --adapter '' --limit 50 --tag base50
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _mc4_redflag_teacher_eval import parse_decision, parse_risk_level, metrics  # noqa: E402

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的A股风控分析师。只根据给定数据判断风险并说明依据。"
TMP = ROOT / "logs/tmp/_mc4"


def selftest() -> int:
    assert parse_risk_level("判断：是\n置信度：80")[0] == "是"
    print("REDFLAG_LOCAL_GEN_SELFTEST PASS")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", default=str(TMP / "redflag_llm/test_prompts.jsonl"))
    ap.add_argument("--adapter", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default="base")
    ap.add_argument("--max-new", type=int, default=320)
    ap.add_argument("--out-dir", default=str(TMP / "redflag_llm"))
    a = ap.parse_args()
    if a.selftest: return selftest()
    rows = [json.loads(l) for l in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.limit: rows = rows[:a.limit]
    outdir = pathlib.Path(a.out_dir); outdir.mkdir(parents=True, exist_ok=True)
    raw_path = outdir / f"{a.tag}_raw.jsonl"
    done = {}
    if raw_path.exists():
        for l in raw_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); done[r["id"]] = r
    need = [r for r in rows if r["id"] not in done]
    if need:
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
        if a.adapter:
            from peft import PeftModel
        tok = AutoTokenizer.from_pretrained(SNAP)
        model = AutoModelForCausalLM.from_pretrained(
            SNAP, device_map={"": 0},
            quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                    bnb_4bit_compute_dtype=torch.bfloat16,
                                                    bnb_4bit_use_double_quant=True))
        if a.adapter:
            model = PeftModel.from_pretrained(model, a.adapter)
        model.eval()
        t0 = time.time()
        with torch.no_grad():
            for i, r in enumerate(need):
                msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["prompt"]}]
                text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                enc = tok(text, return_tensors="pt").to(model.device)
                g = model.generate(**enc, max_new_tokens=a.max_new, do_sample=False,
                                   pad_token_id=tok.eos_token_id)
                out = tok.decode(g[0][enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                dec, conf, score = parse_decision(out)
                rec = {"id": r["id"], "label_major_180d": r.get("label", r.get("label_first_180d", r.get("label_major_180d"))),
                       "decision": dec, "confidence": conf, "score": score,
                       "risk_level": dec, "content": out,
                       "hit_max_new": bool(g.shape[1] - enc["input_ids"].shape[1] >= a.max_new),
                       "elapsed_s": round(time.time() - t0, 1)}
                with raw_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                done[r["id"]] = rec
                print("GEN", i + 1, "/", len(need), r["id"], rec["decision"], rec["confidence"], rec["hit_max_new"], f"{time.time()-t0:.0f}s", flush=True)
    records = [done[r["id"]] for r in rows if r["id"] in done]
    y = [int(r.get("label", r.get("label_first_180d", r.get("label_major_180d"))) or 0) for r in records]
    score = [float(r.get("score") if r.get("score") is not None else 0.0) for r in records]
    pred_pos = [1 if r.get("decision") == "是" else 0 for r in records]
    acc = sum(int(p == yy) for p, yy in zip(pred_pos, y)) / max(1, len(y))
    summary = {"tag": a.tag, "adapter": a.adapter, "n": len(records),
               "decision_dist": {k: sum(1 for r in records if r.get("decision") == k) for k in ("是", "否", "?")},
               "hit_max_new": sum(1 for r in records if r.get("hit_max_new")),
               "metrics_score": metrics(y, score), "metrics_binary_yes": metrics(y, pred_pos),
               "binary_yes_accuracy": round(acc, 4)}
    (outdir / f"{a.tag}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("LOCAL_GEN_SUMMARY", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
