# -*- coding: utf-8 -*-
"""P0-B/D：base 模型的 in-context 轨迹扰动（不训练）。

同一道 R1–R4 计算题，给一个**别的题**的示例轨迹，条件：
  full / shuffle（步骤打乱）/ head_cut（前 50%）/ tail_cut（后 50%）
  / placeholder（数字换 N）/ none（无示例）/ wrong_type（别型示例）
测答案对金标；全条件配对。输出 logs/tmp/_mc4/_p0_probe.jsonl。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
import sys
from collections import defaultdict

import torch

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
TRACES = pathlib.Path("logs/tmp/_mc4/_trace_r_20261212.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_p0_probe.jsonl")
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"


def parse_val(text: str):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        o = json.loads(m.group(0))
        return float(o.get("值"))
    except Exception:
        return None


def match(v, gold) -> bool:
    if v is None:
        return False
    return abs(v - gold) <= max(0.01, 1e-3 * abs(gold))


def shuffle_steps(rz: str, seed: int) -> str:
    parts = [p for p in re.split(r"(?<=[。；;])|\n+", rz) if p.strip()]
    random.Random(seed).shuffle(parts)
    return "".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=5)
    ap.add_argument("--max-new", type=int, default=160)
    a = ap.parse_args()
    rows = [json.loads(l) for l in TRACES.read_text(encoding="utf-8").splitlines() if l.strip()]
    by = defaultdict(list)
    for r in rows:
        by[r["type_r"]].append(r)
    targets, examples = [], {}
    for t in sorted(by):
        grp = by[t]
        # 目标 = 前 per-type 条；示例取同型下一条（不同 id）
        for i in range(min(a.per_type, len(grp) - 1)):
            tgt = grp[i]
            ex = grp[(i + 1) % len(grp)]
            if ex["id"] == tgt["id"]:
                ex = grp[(i + 2) % len(grp)]
            targets.append(tgt)
            examples[tgt["id"]] = ex
    # 别型示例
    def other_type(t):
        for u in sorted(by):
            if u != t and by[u]:
                return by[u][0]
        return rows[0]

    done = set()
    if OUT.exists():
        for l in OUT.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
                done.add((r["id"], r["cond"]))
            except Exception:
                pass
    todo = [(t, c) for t in targets for c in
            ("full", "shuffle", "head_cut", "tail_cut", "placeholder", "none", "wrong_type")
            if (t["id"], c) not in done]
    print(f"targets={len(targets)} todo={len(todo)}", flush=True)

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

    def example_text(t: dict, cond: str) -> str:
        ex = examples[t["id"]]
        if cond == "none":
            return ""
        if cond == "wrong_type":
            ex = other_type(t["type_r"])
        rz, ct = ex["reasoning"], ex["content"]
        if cond == "shuffle":
            rz = shuffle_steps(rz, hash(t["id"]) % 10000)
        elif cond == "head_cut":
            rz = rz[: len(rz) // 2]
        elif cond == "tail_cut":
            rz = rz[len(rz) // 2:]
        elif cond == "placeholder":
            rz = re.sub(r"\d+(?:\.\d+)?", "N", rz)
        # ⛔ 不给示例的最终答案：否则 base 会抄它（v0 实测：full/shuffle/head/tail 全输出同一值）
        return f"示例（另一题，只给推理步骤、不给答案）：\n{ex['prompt']}\n推理：{rz}\n\n"

    with torch.no_grad():
        for t, cond in todo:
            user = example_text(t, cond) + f"现在解这一题：\n{t['prompt']}"
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": user}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt").to(model.device)
            out = model.generate(**ids, max_new_tokens=a.max_new,
                                 do_sample=False, temperature=None, top_p=None,
                                 pad_token_id=tok.pad_token_id)
            gen = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
            v = parse_val(gen)
            rec = {"id": t["id"], "type_r": t["type_r"], "cond": cond,
                   "gold": t["gold"], "value": v, "ok": match(v, t["gold"]),
                   "raw": gen[:1200]}
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(t["id"], cond, "ok", rec["ok"], "v", v, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
