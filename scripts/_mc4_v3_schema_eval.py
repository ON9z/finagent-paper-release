# -*- coding: utf-8 -*-
"""v3 schema dev teacher-forced NLL 评测（小规模、不需要生成；比较 base vs adapter）
用法：python -X utf8 scripts/_mc4_v3_schema_eval.py --adapter '' --out logs/tmp/_mc4/_v3_schema_dev_eval_base.json
      python -X utf8 scripts/_mc4_v3_schema_eval.py --adapter logs/tmp/_mc4/_adapter_v3_schema_rawv1_pilot --out ...
      python -X utf8 scripts/_mc4_v3_schema_eval.py --selftest
"""
from __future__ import annotations
import argparse, json, pathlib, statistics, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = pathlib.Path("logs/tmp/_mc4")
SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是金融分析助手。按用户要求输出。"


def selftest():
    rows = [{"nll": 1.0, "n_tok": 100}, {"nll": 2.0, "n_tok": 100}, {"nll": 0.5, "n_tok": 100}]
    summ = summarize(rows)
    ok = abs(summ["mean_nll"] - 1.1666667) < 1e-4 and summ["n"] == 3 and summ["tokens"] == 300
    print("V3_SCHEMA_EVAL_SELFTEST", "PASS" if ok else "FAIL", summ)
    return 0 if ok else 1


def summarize(rows):
    nlls = [r["nll"] for r in rows if r.get("nll") is not None]
    toks = sum(r.get("n_tok", 0) for r in rows)
    return {"n": len(rows), "n_scored": len(nlls), "tokens": toks,
            "mean_nll": round(sum(nlls) / len(nlls), 6) if nlls else None,
            "median_nll": round(statistics.median(nlls), 6) if nlls else None}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--corpus", default=str(TMP / "v3_d1_schema_raw_dev/raw.jsonl"))
    ap.add_argument("--adapter", default=""); ap.add_argument("--seq", type=int, default=3072)
    ap.add_argument("--max-samples", type=int, default=0); ap.add_argument("--out", default=str(TMP / "_v3_schema_dev_eval.json"))
    a = ap.parse_args()
    if a.selftest: return selftest()
    rows_in = [json.loads(l) for l in pathlib.Path(a.corpus).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.max_samples: rows_in = rows_in[:a.max_samples]
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    tok = AutoTokenizer.from_pretrained(SNAP)
    model = AutoModelForCausalLM.from_pretrained(SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
    model.eval()
    out = []
    t0 = time.time()
    for i, r in enumerate(rows_in):
        sysm = r.get("system") or SYSTEM
        full = tok.apply_chat_template([{"role": "system", "content": sysm}, {"role": "user", "content": r["prompt"]}, {"role": "assistant", "content": r["target"]}], tokenize=False, add_generation_prompt=False)
        pre = tok.apply_chat_template([{"role": "system", "content": sysm}, {"role": "user", "content": r["prompt"]}], tokenize=False, add_generation_prompt=True)
        ids = tok(full, add_special_tokens=False).input_ids
        pid = tok(pre, add_special_tokens=False).input_ids
        if len(ids) > a.seq or len(ids) <= len(pid):
            out.append({"id": r.get("id"), "nll": None, "n_tok": 0, "skip": "over_seq_or_empty_target"}); continue
        n_t = len(ids) - len(pid)
        enc = torch.tensor([ids], device="cuda")
        with torch.no_grad():
            try:
                o = model(input_ids=enc, logits_to_keep=n_t + 1)
                logits = o.logits[0, :n_t].float()
            except TypeError:
                o = model(input_ids=enc, use_cache=False)
                logits = o.logits[0, -n_t - 1:-1].float()
            lp = torch.log_softmax(logits, dim=-1)
            tgt = torch.tensor(ids[len(pid):], device="cuda")
            ce = -lp.gather(1, tgt[:, None]).squeeze(1)
            out.append({"id": r.get("id"), "record": r.get("record"), "nll": round(float(ce.mean()), 6),
                        "n_tok": n_t, "sum_nll": round(float(ce.sum()), 6)})
        if (i + 1) % 10 == 0:
            print("EVAL", i + 1, "/", len(rows_in), flush=True)
    res = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "adapter": a.adapter, "corpus": a.corpus, "summary": summarize(out),
           "rows": out, "secs": round(time.time() - t0, 1)}
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("V3_SCHEMA_EVAL", json.dumps(res["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
