# -*- coding: utf-8 -*-
"""quote-first 评测：span / op / 最终值（代码算子算）+ 错上下文弃答。

- 题面与训练**同一份**（_quote_eval_tasks.jsonl 的 _prompt，由 build_prompt 生成）；
- SYSTEM 与训练同源（evals/run.py）；
- 最终值 = 代码算子从所选 span 计算 ⇒ 不把 LLM 的算术错误算进来（这是架构主张）；
- corrupt 臂：抽掉金标行、同形状换内容 ⇒ 正确答案 = abstain。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
import sys

import torch

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "evals"))
from run import SYSTEM, build_prompt  # noqa: E402
from _mc4_quote_common import (match_value, parse_json_out, compute, render_user,
                                compute_subject)  # noqa: E402

SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"


def make_corrupt(it, rng):
    """金标行抽掉，只留负例（同形状换内容）。

    ⚠ 序列算子（vol/ret）：只抽 1 根 close 不够 —— 同股其余行仍在，答案仍可算。
       必须抽掉**该股票的全部行**。
    """
    gold = set(it["gold_spans"])
    if it["kind"] in ("vol20", "ret20") and it["gold_spans"]:
        subj = it["cands"][it["gold_spans"][0]]["code"]
        cands = [c for c in it["cands"] if c["code"] != subj]
    else:
        cands = [c for c in it["cands"] if c["cid"] not in gold]
    cands = cands[:5]
    rng.shuffle(cands)
    for i, c in enumerate(cands):
        c = dict(c)
        c["cid"] = i
        cands[i] = c
    return {"id": it["id"] + "_corrupt", "kind": it["kind"],
            "question": it["question"], "cands": cands,
            "gold_spans": [], "gold_op": "abstain", "gold_answer": None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="")
    ap.add_argument("--max-new", type=int, default=80)
    ap.add_argument("--out", default="logs/tmp/_mc4/_quote_eval_out.jsonl")
    ap.add_argument("--tasks", default="logs/tmp/_mc4/_quote_eval_tasks.jsonl")
    ap.add_argument("--arms", default="open,corrupt")
    ap.add_argument("--schema", choices=["span", "code"], default="span")
    a = ap.parse_args()
    tasks = [json.loads(l) for l in pathlib.Path(a.tasks).read_text(
        encoding="utf-8").splitlines() if l.strip()]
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
    rng = random.Random(7)
    out = pathlib.Path(a.out)
    rows = []
    with torch.no_grad():
        for t in tasks:
            it = t["_item"]
            variants = []
            if "open" in a.arms:
                variants.append(("open", it, t["_prompt"]))
            if "corrupt" in a.arms:
                c = make_corrupt(it, rng)
                ct = {"id": c["id"], "type": "format", "input": render_user(c),
                      "criteria": {}, "skeleton_id": "sk_quote", "slots": {}}
                variants.append(("corrupt", c, build_prompt(ct)))
            rec = {"id": t["id"], "kind": it["kind"], "gold": it["gold_answer"], "arms": {}}
            for arm, item, prompt in variants:
                msgs = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": prompt}]
                text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                ids = tok(text, return_tensors="pt").to(model.device)
                g = model.generate(**ids, max_new_tokens=a.max_new, do_sample=False,
                                   pad_token_id=tok.pad_token_id)
                gen = tok.decode(g[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
                j = parse_json_out(gen) or {}
                if a.schema == "code":
                    subj = str(j.get("subject") or "").strip()
                    op = re.sub(r"\s+", "", j.get("op") or "")
                    s_ok = (subj == item.get("gold_subject", item.get("code"))) and (
                        op == item["gold_op"])
                    if item["gold_op"] == "abstain":
                        final_ok = (subj == "" and op == "abstain")
                        val = None
                    else:
                        try:
                            ok_c, val = compute_subject(item, subj, op)
                            final_ok = bool(ok_c and round(float(val), 2) == round(float(item["gold_answer"]), 2))
                        except Exception:
                            ok_c, val, final_ok = False, None, False
                    rec["arms"][arm] = {"json": gen[:160], "subject": subj, "op": op,
                                        "span_exact": s_ok, "op_ok": s_ok,
                                        "final": final_ok, "strict": final_ok, "computed": val}
                    continue
                spans = j.get("spans")
                op = j.get("op") or ""
                try:
                    span_exact = (sorted(spans) == sorted(item["gold_spans"])) if (
                        arm == "open" and isinstance(spans, list)) else (spans == [])
                except Exception:
                    span_exact = False
                op_ok = (re.sub(r"\s+", "", op) == re.sub(r"\s+", "", item["gold_op"]))
                ok_calc, val = compute(item, spans, op, abstain=(item["gold_op"] == "abstain"))
                if item["gold_op"] == "abstain":
                    final_ok = ok_calc and (spans == [])
                    final_strict = final_ok
                else:
                    final_ok, final_strict = match_value(val, item["gold_answer"]) if ok_calc else (False, False)
                rec["arms"][arm] = {"json": gen[:160], "spans": spans, "op": op,
                                    "span_exact": span_exact, "op_ok": op_ok,
                                    "final": final_ok, "strict": final_strict,
                                    "computed": val}
            rows.append(rec)
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            s = rec["arms"].get("open", {})
            c = rec["arms"].get("corrupt", {})
            print(rec["id"], rec["kind"],
                  "open span", s.get("span_exact"), "op", s.get("op_ok"),
                  "final", s.get("final"), "| corrupt abstain", c.get("final"), flush=True)
    n = len(rows)
    arms = [k for k in ("open", "corrupt") if any(k in r["arms"] for r in rows)]
    summ = {}
    for arm in arms:
        summ[arm] = {k: round(sum(1 for r in rows if r["arms"].get(arm, {}).get(k)) / n, 3)
                     for k in ("span_exact", "op_ok", "final", "strict")}
    summ["n"] = n
    summ["by_kind"] = {k: round(sum(1 for r in rows if r["kind"] == k and r["arms"].get("open", {}).get("final"))
                                / max(1, sum(1 for r in rows if r["kind"] == k)), 3)
                       for k in sorted({r["kind"] for r in rows})}
    print("SUMMARY", json.dumps(summ, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
