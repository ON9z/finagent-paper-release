# -*- coding: utf-8 -*-
"""模型剖析 Job A：R1–R4 的答案位 logit lens + 注意力（base vs trace adapter）。

- 答案位 = 提示末尾 + `{"值": ` 前缀的最后一个 token（预测数字的第一个 token）；
- logit lens：每层 hidden state 过 final norm + lm_head，记金标首 token 的 rank/prob 与 top-1；
- 注意力：最后一层/每层对 fact-pack 数字 token 的质量占比；
- 对照：base vs trace adapter；错误题同法。
输出 logs/tmp/_mc4/_anatomy_<tag>.jsonl
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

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
    for arm in ("trace",):
        p = pathlib.Path(f"logs/tmp/_mc4/mc4_r_{arm}_20261212/test/eval_tasks.jsonl")
        qs.extend([json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()])
    by = {}
    for q in qs:
        by.setdefault(q["type_r"], []).append(q)
    tasks = []
    for t in sorted(by):
        tasks.extend(by[t][:a.per_type])
    print("tasks", len(tasks), flush=True)

    from transformers import AutoTokenizer, BitsAndBytesConfig, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        SNAP, device_map={"": 0}, attn_implementation="eager",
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
    out = pathlib.Path(a.out or f"logs/tmp/_mc4/_anatomy_{a.tag}.jsonl")

    with torch.no_grad():
        for q in tasks:
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": q["prompt"]}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            text += '{"值": '
            enc = tok(text, return_tensors="pt").to(model.device)
            ids = enc["input_ids"]
            gold_str = str(q["gold"])
            gold_tid = tok.encode(gold_str, add_special_tokens=False)[0]
            # 数字 token 位置（fact-pack 里的数字）
            strs = [tok.decode([int(i)]) for i in ids[0]]
            digit_pos = [i for i, s in enumerate(strs) if re.search(r"\d", s)]
            r = model(**enc, output_hidden_states=True, output_attentions=True)
            lens = []
            for li, h in enumerate(r.hidden_states):
                z = h[0, -1]
                if li < len(r.hidden_states) - 1:
                    z = norm(z)
                logits = lm(z)
                rank = int((logits > logits[gold_tid]).sum().item())
                top = int(logits.argmax().item())
                lens.append({"layer": li, "gold_rank": rank,
                             "gold_logit": round(float(logits[gold_tid]), 3),
                             "top1": tok.decode([top]),
                             "top1_logit": round(float(logits.max()), 3)})
            # 注意力：最后一层、最后 query 对 digit_pos 的质量
            att = r.attentions[-1][0]  # [heads, seq, seq]
            last = att[:, -1, :]       # [heads, seq]
            mass = last[:, digit_pos].sum(dim=1) / last.sum(dim=1).clamp_min(1e-9)
            rec = {"id": q["id"], "type_r": q["type_r"], "gold": q["gold"],
                   "gold_tid": gold_tid, "gold_tok": tok.decode([gold_tid]),
                   "lens": lens, "attn_digit_mass": round(float(mass.mean()), 4),
                   "attn_digit_mass_min": round(float(mass.min()), 4),
                   "attn_digit_mass_max": round(float(mass.max()), 4),
                   "n_digit_tokens": len(digit_pos), "seq": int(ids.shape[1])}
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            best = min((x for x in lens), key=lambda x: x["gold_rank"])
            print(q["id"], q["type_r"], "best_rank", best["gold_rank"],
                  "@L", best["layer"], "attn_digit", rec["attn_digit_mass"], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
