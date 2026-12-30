# -*- coding: utf-8 -*-
"""早退解码：同一前缀 `{"值": `，用 L26/L27/末层的 logits 各自贪心生成数字。

- 逐 token 前向；取指定层的 hidden state → final norm → lm_head → 贪心；
- 直到 `}` 或 12 token；解析值对金标；
- 对照：末层 = 正常生成；L26/L27 = 早退。
输出 logs/tmp/_mc4/_early_exit_<tag>.json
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
    ap.add_argument("--per-type", type=int, default=3)
    ap.add_argument("--layers", default="26,27,28")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    layers = [int(x) for x in a.layers.split(",")]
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
    eos = tok.eos_token_id

    def match(v, gold):
        return v is not None and abs(v - gold) <= max(0.01, 1e-3 * abs(gold))

    out_path = pathlib.Path(a.out or f"logs/tmp/_mc4/_early_exit_{a.tag}.json")
    res = {"tag": a.tag, "layers": {}, "tasks": []}
    with torch.no_grad():
        for q in tasks:
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": q["prompt"]}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            text += '{"值": '
            ids = tok(text, return_tensors="pt")["input_ids"].to(model.device)
            row = {"id": q["id"], "type_r": q["type_r"], "gold": q["gold"], "gen": {}}
            for L in layers:
                cur = ids.clone()
                num = ""
                for _ in range(12):
                    r = model(input_ids=cur, output_hidden_states=True)
                    li = L if L < len(r.hidden_states) - 1 else len(r.hidden_states) - 1
                    z = r.hidden_states[li][0, -1]
                    if li < len(r.hidden_states) - 1:
                        z = norm(z)
                    nxt = int(lm(z).argmax())
                    cur = torch.cat([cur, torch.tensor([[nxt]], device=cur.device)], dim=1)
                    s = tok.decode([nxt])
                    num += s
                    if re.search(r"[,}]", s) and re.search(r"\d", num):
                        break
                mnum = re.match(r"\s*[^0-9\-]*(-?\d+(?:\.\d+)?)", num)
                v = float(mnum.group(1)) if mnum else None
                row["gen"][str(L)] = {"num": num[:30], "value": v,
                                      "ok": match(v, float(q["gold"]))}
            res["tasks"].append(row)
            print(q["id"], q["type_r"],
                  {L: row["gen"][str(L)]["ok"] for L in layers}, flush=True)
    for L in layers:
        ok = sum(1 for r in res["tasks"] if r["gen"][str(L)]["ok"])
        res["layers"][str(L)] = {"ok": ok, "n": len(res["tasks"])}
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ACC", {L: res["layers"][str(L)] for L in layers})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
