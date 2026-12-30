# -*- coding: utf-8 -*-
"""Job B：答案位 activation patching（因果层）。

- clean 提示 = 原题；坏提示 = fact-pack 数字逐位 +5（长度保持）；
- 对每层 L：坏提示 forward，答案位 hidden 换成 clean 的 hidden；看 clean 金标首 token 的 rank；
- 对照：不同题的 clean hidden（应不恢复）、随机位置。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"


def corrupt(prompt: str) -> str:
    def f(m):
        return "".join(str((int(c) + 5) % 10) if c.isdigit() else c for c in m.group(0))
    return re.sub(r"-?\d+(?:\.\d+)?", f, prompt)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=1)
    ap.add_argument("--out", default="logs/tmp/_mc4/_anatomy_patch.json")
    a = ap.parse_args()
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
    model.eval()
    lm = model.get_output_embeddings() or model.lm_head
    norm = model.model.norm
    layers = model.model.layers
    nL = len(layers)
    out = []
    with torch.no_grad():
        for q in tasks:
            def enc(prompt):
                msgs = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": prompt}]
                t = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                t += '{"值": '
                return tok(t, return_tensors="pt").to(model.device)
            gold_tid = tok.encode(str(q["gold"]), add_special_tokens=False)[0]
            clean = enc(q["prompt"])
            rc = model(**clean, output_hidden_states=True)
            clean_hs = rc.hidden_states
            bad = enc(corrupt(q["prompt"]))
            rb = model(**bad)
            base_rank = int((rb.logits[0, -1] > rb.logits[0, -1][gold_tid]).sum().item())
            rec = {"id": q["id"], "type_r": q["type_r"], "gold": q["gold"],
                   "bad_rank": base_rank, "layers": []}
            for L in range(nL):
                def hook(mod, inp, outp, L=L):
                    h = outp[0] if isinstance(outp, tuple) else outp
                    h = h.clone()
                    h[:, -1, :] = clean_hs[L + 1][:, -1, :]
                    return (h,) + tuple(outp[1:]) if isinstance(outp, tuple) else h
                hd = layers[L].register_forward_hook(hook)
                try:
                    rr = model(**bad)
                    rank = int((rr.logits[0, -1] > rr.logits[0, -1][gold_tid]).sum().item())
                finally:
                    hd.remove()
                rec["layers"].append({"layer": L, "gold_rank": rank})
            out.append(rec)
            best = min(rec["layers"], key=lambda x: x["gold_rank"])
            print(q["id"], q["type_r"], "bad_rank", base_rank,
                  "best_patch_rank", best["gold_rank"], "@L", best["layer"], flush=True)
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
