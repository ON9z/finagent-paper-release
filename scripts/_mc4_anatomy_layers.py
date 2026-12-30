# -*- coding: utf-8 -*-
"""逐层首 token 准确率：答案位（强制前缀）在每一层把金标首 token 排 top-1 的比例。

12 题（每型 3 题）× base/trace；输出每层准确率曲线，定位「末层覆盖」。
"""
from __future__ import annotations

import argparse
import json
import pathlib

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="base")
    ap.add_argument("--adapter", default="")
    ap.add_argument("--per-type", type=int, default=3)
    ap.add_argument("--out", default="")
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
    hits = None
    out_rows = []
    with torch.no_grad():
        for q in tasks:
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": q["prompt"]}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            text += '{"值": '
            enc = tok(text, return_tensors="pt").to(model.device)
            gold_tid = tok.encode(str(q["gold"]), add_special_tokens=False)[0]
            r = model(**enc, output_hidden_states=True)
            row = {"id": q["id"], "type_r": q["type_r"], "layers": []}
            for li, h in enumerate(r.hidden_states):
                z = h[0, -1]
                if li < len(r.hidden_states) - 1:
                    z = norm(z)
                logits = lm(z)
                top = int(logits.argmax())
                row["layers"].append({"layer": li, "hit": top == gold_tid,
                                      "top1": tok.decode([top])})
            out_rows.append(row)
            print(q["id"], q["type_r"], "L27",
                  row["layers"][27]["hit"] if len(row["layers"]) > 27 else None,
                  "L28", row["layers"][-1]["hit"], flush=True)
    n = len(out_rows)
    nl = len(out_rows[0]["layers"])
    curve = [round(sum(1 for r in out_rows if r["layers"][li]["hit"]) / n, 3)
             for li in range(nl)]
    res = {"tag": a.tag, "n": n, "curve": curve,
           "peak_layer": int(max(range(nl), key=lambda i: curve[i])),
           "final_curve": curve[-1], "rows": out_rows}
    pathlib.Path(a.out or f"logs/tmp/_mc4/_anatomy_layers_{a.tag}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("CURVE", res["curve"])
    print("peak", res["peak_layer"], "peak_acc", curve[res["peak_layer"]],
          "final", res["final_curve"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
