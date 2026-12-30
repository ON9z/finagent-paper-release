# -*- coding: utf-8 -*-
"""P-2 · 学生侧四肢（BASE / Z / A / B）在单步拆解题面上的读数。⛔ 零 API，只吃 GPU。

预注册：`docs/research/marathon-20261103/PREREG-SINGLE-STEP-DIVIDE-20261107.md`
    主判臂 = **BASE**（其余三臂只是副读数，⛔ 不许事后挑最高分）。

协议**逐字复用** `logs/tmp/_mc4/_s301_base_no_adapter_20261104.py`：
    greedy · `max_new=8192` · `SYSTEM`/`build_prompt`/`SCORERS` 全部 import 自 `evals/run.py`
    ⛔ 不改任何冻结件；⛔ 不改训练器；⛔ 不碰在跑的 T 臂。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        scripts/_s805_single_step_student_20261107.py --arm base
    ... --arm z|a|b        # 单个已训臂
    ... --arm all          # 依次四个臂（一次加载、逐个挂/卸 adapter）
"""
from __future__ import annotations

import os

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import argparse
import importlib.util
import json
import pathlib
import sys
import time

REPO = pathlib.Path("C:/Users/<USER>/finagent")
sys.path.insert(0, str(REPO / "evals"))

from run import SYSTEM, build_prompt, SCORERS          # noqa: E402

SNAP7B = ("D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/"
          "a09a35458c702b33eeacc393d103063234e8bc28")
TASKS = REPO / "logs/tmp/_mc4/s804_single_step_divide_tasks.jsonl"

# ⚠ 路径取自各臂**自己产物里的 `meta.adapter` 字段**（⛔ 不解析文件名反推）
ARMS = {
    "base": None,
    "z": "logs/tmp/_mc4/arms_v9dose_n0_20261103",
    "a": "logs/tmp/_mc4/arms_v9dose_n200_20261103",
    "b": "logs/tmp/_mc4/arms_v10process_n200_20261104",
}


def _load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s299 = _load("s299", REPO / "logs/tmp/_mc4/_s299_s4_compute_elicitation_20261104.py")
last_json = s299.last_json          # ⚠ 与 `_s301` 同源（准则 32：⛔ 不重写）
free_mib = s299.free_mib


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="base", choices=list(ARMS) + ["all"])
    ap.add_argument("--snapshot", default=SNAP7B)
    ap.add_argument("--tasks", default=str(TASKS))
    ap.add_argument("--max-new", type=int, default=8192)   # ⭐ 与 s301 同口径，⛔ 不是 24/256
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    tp = pathlib.Path(a.tasks)
    if not tp.is_file():
        print("⛔ 没有题面件 %s —— 先跑 `_s804 --dry`" % tp)
        return 4
    rows = [json.loads(x) for x in tp.read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.limit:
        rows = rows[:a.limit]
    print("题面 = %s · n = %d" % (tp.name, len(rows)))
    for arm in (list(ARMS) if a.arm == "all" else [a.arm]):
        ad = ARMS[arm]
        if ad and not pathlib.Path(ad).is_dir():
            print("⛔ arm %s 的 adapter 目录不存在：%s" % (arm, ad))
            return 4

    f = free_mib()
    if f < 6500:
        print("⛔ GPU 只剩 %d MiB (<6500) ⇒ 不跑（同驻 = 34× 慢）" % f)
        return 6
    print("✓ GPU 空闲 %d MiB" % f, flush=True)

    from transformers import AutoTokenizer, BitsAndBytesConfig, AutoModelForCausalLM
    import torch

    tok = AutoTokenizer.from_pretrained(a.snapshot)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    base = AutoModelForCausalLM.from_pretrained(
        a.snapshot, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    base.eval()

    todo = list(ARMS) if a.arm == "all" else [a.arm]
    for arm in todo:
        ad = ARMS[arm]
        model = base
        if ad:
            from peft import PeftModel
            model = PeftModel.from_pretrained(base, str(REPO / ad))
            model.eval()
        print("\n=== arm=%s adapter=%s ===" % (arm, ad or "none"), flush=True)

        out = REPO / "logs/tmp/_mc4" / ("s805_divide_%s.json" % arm)
        recs, t0 = [], time.time()
        for i, t in enumerate(rows, 1):
            msgs = [{"role": "system", "content": SYSTEM},          # ⛔ 原样
                    {"role": "user", "content": build_prompt(t)}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt").input_ids.to(model.device)
            with torch.no_grad():
                o = model.generate(ids, do_sample=False, max_new_tokens=a.max_new,
                                   pad_token_id=tok.pad_token_id or tok.eos_token_id)
            new = o[0][ids.shape[1]:]
            n_out = int(new.shape[0])
            raw = tok.decode(new, skip_special_tokens=True)
            resp = last_json(raw)
            if resp is None:
                ok, why = False, "非JSON:" + raw[:40]
            else:
                ok, why = SCORERS[t["type"]](resp, t["criteria"])
            ans = (resp or {}).get("fields", {}).get("answer") if isinstance(resp, dict) else None
            recs.append({"id": t["id"], "arm": t["slots"]["arm"], "ok": bool(ok), "why": why,
                         "raw": raw[:400], "answer": ans,
                         "sum": t["slots"]["sum"],
                         "copied_sum": (str(ans).strip() == t["slots"]["sum"]),
                         "finish": "length" if n_out >= a.max_new else "stop", "n_out": n_out})
            if i % 20 == 0 or i == len(rows):
                el = time.time() - t0
                print("  %3d/%3d ok=%3d 截断=%d  %.0fs 剩%.0fs"
                      % (i, len(rows), sum(r["ok"] for r in recs),
                         sum(1 for r in recs if r["finish"] == "length"),
                         el, el / i * (len(rows) - i)), flush=True)
                out.write_text(json.dumps(
                    {"meta": {"probe": "s804_single_step", "arm": arm,
                              "adapter": ad, "snapshot": a.snapshot,
                              "max_new": a.max_new, "n_done": len(recs),
                              "n_total": len(rows), "done": len(recs) == len(rows),
                              "prereg": "docs/research/marathon-20261103/"
                                        "PREREG-SINGLE-STEP-DIVIDE-20261107.md"},
                     "recs": recs}, ensure_ascii=False, indent=1), encoding="utf-8")

        print("\n── arm %s 分臂读数 ──" % arm)
        for sub in ("D", "E"):
            rs = [r for r in recs if r["arm"] == sub]
            okn = sum(r["ok"] for r in rs)
            print("   %s: %3d/%3d = %6.2f%%   抄和 %d   截断 %d"
                  % (sub, okn, len(rs), 100.0 * okn / max(1, len(rs)),
                     sum(r["copied_sum"] for r in rs),
                     sum(1 for r in rs if r["finish"] == "length")))
        print("落盘 %s" % out, flush=True)
        if model is not base:
            del model
            torch.cuda.empty_cache()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
