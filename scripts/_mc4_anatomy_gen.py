# -*- coding: utf-8 -*-
"""Job A2：生成路径的 logit lens —— 解释「内部 top-1、生成却错」。

对每个 R 题：先让模型自己生成答案；找到生成文本里的「值」数字；
把 prompt+生成前缀（到数字前）整段 forward，逐层解码金标首 token 的 rank。
对照：强制前缀 `{"值": ` 的 lens（Job A 的结果）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="base")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--per-type", type=int, default=1)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    qs = []
    p = pathlib.Path("logs/tmp/_mc4/mc4_r_trace_20261212/test/eval_tasks.jsonl")
    qs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    by = {}
    for q in qs:
        by.setdefault(q["type_r"], []).append(q)
    tasks = []
    for t in sorted(by):
        tasks.extend(by[t][:a.per_type])

    from transformers import AutoTokenizer, BitsAndBytesConfig, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
    model.eval()
    base = model
    if a.adapter:
        base = getattr(model, "base_model", model)
        base = getattr(base, "model", base)
    lm = base.get_output_embeddings() or getattr(base, "lm_head")
    norm = base.model.norm
    out = pathlib.Path(a.out or f"logs/tmp/_mc4/_anatomy_gen_{a.tag}.jsonl")

    with torch.no_grad():
        for q in tasks:
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": q["prompt"]}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            enc = tok(text, return_tensors="pt").to(model.device)
            g = model.generate(**enc, max_new_tokens=200, do_sample=False,
                               pad_token_id=tok.pad_token_id)
            gen = tok.decode(g[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)
            m = re.search(r'"值"\s*:\s*(-?\d+(?:\.\d+)?)', gen)
            rec = {"id": q["id"], "type_r": q["type_r"], "gold": q["gold"],
                   "gen_value": None if not m else float(m.group(1)),
                   "gen_ok": bool(m) and abs(float(m.group(1)) - float(q["gold"]))
                   <= max(0.01, 1e-3 * abs(float(q["gold"]))),
                   "generated": gen[:600]}
            if m:
                # 数字在生成文本中的起点
                num_start = m.start(1)
                pre = gen[:num_start]
                full = text + pre
                ids = tok(full, return_tensors="pt").to(model.device)
                gold_tid = tok.encode(str(q["gold"]), add_special_tokens=False)[0]
                r = model(**ids, output_hidden_states=True)
                lens = []
                for li, h in enumerate(r.hidden_states):
                    z = h[0, -1]
                    if li < len(r.hidden_states) - 1:
                        z = norm(z)
                    logits = lm(z)
                    lens.append({"layer": li,
                                 "gold_rank": int((logits > logits[gold_tid]).sum().item()),
                                 "top1": tok.decode([int(logits.argmax())])})
                best = min(lens, key=lambda x: x["gold_rank"])
                rec["lens_gen"] = lens
                rec["best_rank"] = best["gold_rank"]
                rec["best_layer"] = best["layer"]
                rec["n_gen_tokens"] = int(ids["input_ids"].shape[1])
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(q["id"], q["type_r"], "gen_ok", rec["gen_ok"],
                  "best_rank", rec.get("best_rank"), "@L", rec.get("best_layer"),
                  flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
