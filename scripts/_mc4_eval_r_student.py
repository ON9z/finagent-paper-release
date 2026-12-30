# -*- coding: utf-8 -*-
"""R1–R4 测试集：base 或 adapter 的内容评测（值对金标）。

用法：
  python _mc4_eval_r_student.py --base --set test --out ...
  python _mc4_eval_r_student.py --adapter <dir> --set test --out ...
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import time

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"


def parse_val(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        return float(json.loads(m.group(0)).get("值"))
    except Exception:
        return None


def match(v, gold):
    return v is not None and abs(v - gold) <= max(0.01, 1e-3 * abs(gold))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="test")
    ap.add_argument("--arm", default="trace")
    ap.add_argument("--base", action="store_true")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--max-new", type=int, default=160)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--system", default=SYSTEM)
    ap.add_argument("--type", default="")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    tp = (pathlib.Path(a.tasks) if a.tasks else
          pathlib.Path(f"logs/tmp/_mc4/mc4_r_{a.arm}_20261212") / a.set / "eval_tasks.jsonl")
    qs = [json.loads(l) for l in tp.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.type:
        qs = [q for q in qs if q.get("type_r") == a.type]
    if a.limit:
        qs = qs[:a.limit]
    from transformers import AutoTokenizer, BitsAndBytesConfig, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    tag = "base"
    if not a.base:
        if not a.adapter:
            raise SystemExit("--adapter required unless --base")
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
        tag = pathlib.Path(a.adapter).name
    model.eval()
    out = pathlib.Path(a.out or f"logs/tmp/_mc4/_eval_r_{tag}_{a.set}.jsonl")
    ok = 0
    with torch.no_grad():
        for q in qs:
            msgs = [{"role": "system", "content": a.system},
                    {"role": "user", "content": q["prompt"]}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt").to(model.device)
            g = model.generate(**ids, max_new_tokens=a.max_new, do_sample=False,
                               pad_token_id=tok.pad_token_id)
            gen = tok.decode(g[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
            v = parse_val(gen)
            good = match(v, float(q["gold"]))
            ok += int(good)
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": q["id"], "type_r": q["type_r"],
                                    "gold": q["gold"], "value": v, "ok": good,
                                    "raw": gen[:800], "tag": tag,
                                    "at": time.strftime("%Y-%m-%dT%H:%M:%S")},
                                   ensure_ascii=False) + "\n")
            print(q["id"], "ok", good, "v", v, "gold", q["gold"], flush=True)
    print(f"ACC {tag} {a.set} {ok}/{len(qs)} = {ok/len(qs):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
