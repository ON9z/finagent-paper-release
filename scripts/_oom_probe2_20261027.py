# -*- coding: utf-8 -*-
"""OOM 根因**第二量**：模型到底驻留了多少、峰值随 seq 怎么长（⛔ 仍不改代码）。

第一量（`_oom_probe_20261027.py`）读数：
  - `exd_0026` 序列 5764 tokens ⇒ 两臂**都 OOM**，峰值 allocated **13.84 GiB**（卡 8 GiB）；
  - 显式传 `logits_to_keep=1` **无效**（读数一模一样）。
⚠ 第一量里有一条**恒真**自证（准则 06）：我调 `prepare_inputs_for_generation` 时**没传** `logits_to_keep`，
  却问「返回里有它吗」⇒ 必然是 False，证明不了任何事。本件改成**传进去再看它活不活**。

本件要分开的三件事（⛔ 别混着改）：
  A. 权重到底占多少（nf4 ≈ 4.5 GiB vs bf16 ≈ 14 GiB）—— 一条 `memory_allocated` 就定性；
  B. 峰值随 seq 的**增长形状**（线性 ⇒ logits/KV；超线性 ⇒ 注意力物化）；
  C. `logits_to_keep` 到底有没有穿过 PeftModel 到达 forward。
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"
ADAPTER = REPO / "logs/tmp/_mc4/arms_v5_20261026/s20261019"
TASKS = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
CRASH_ID = "exd_0026"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    snaps = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    snaps.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    M.SNAP = snaps[-1]
    M.MAX_NEW = 8

    import inspect

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    # ── A. 权重足迹 ──
    print("=" * 70)
    print("A. 权重足迹")
    print("=" * 70)
    print("type(m)                =", type(m).__module__ + "." + type(m).__name__)
    print("type(m.base_model)     =", type(m.base_model).__module__ + "." + type(m.base_model).__name__)
    inner = getattr(m.base_model, "model", None)
    print("type(m.base_model.model=", type(inner).__module__ + "." + type(inner).__name__ if inner is not None else None)
    print("m.is_loaded_in_4bit    =", getattr(m, "is_loaded_in_4bit", None))
    print("m.forward 来自          =", getattr(m.forward, "__qualname__", "?"))
    print("m.base_model.forward 来自=", getattr(m.base_model.forward, "__qualname__", "?"))
    dt = {}
    for p in m.parameters():
        dt[str(p.dtype)] = dt.get(str(p.dtype), 0) + p.numel()
    print("参数 dtype 分布(numel)  =", dt)
    print("CUDA allocated 载入后   = %.2f GiB" % (torch.cuda.memory_allocated() / 2**30))
    print("CUDA reserved  载入后   = %.2f GiB" % (torch.cuda.memory_reserved() / 2**30))
    print("config.use_cache        =", getattr(m.generation_config, "use_cache", None))
    print("attn_implementation     =", getattr(getattr(m.base_model, "config", None), "_attn_implementation", None))

    # ── C. logits_to_keep 穿不穿得过 PeftModel ──
    print()
    print("=" * 70)
    print("C. `logits_to_keep` 是否到达 forward")
    print("=" * 70)
    base_pk = m.base_model.prepare_inputs_for_generation
    print("prepare_inputs_for_generation 归属 =", getattr(base_pk, "__qualname__", "?"))
    dummy = torch.zeros((1, 64), dtype=torch.long, device=m.device)
    kw = dict(do_sample=False, max_new_tokens=8,
              pad_token_id=tok.pad_token_id or tok.eos_token_id)
    pk_no = base_pk(dummy, **kw)
    pk_yes = base_pk(dummy, logits_to_keep=1, **kw)
    print("  不传 ⇒ 键 =", sorted(pk_no.keys()), "含 logits_to_keep =", "logits_to_keep" in pk_no)
    print("  传   ⇒ 键 =", sorted(pk_yes.keys()), "含 logits_to_keep =", "logits_to_keep" in pk_yes)
    print("  ⭐ 这才是双向夹逼：同一函数，唯一差别是传不传。")

    # ── B. 峰值随 seq 的增长形状 ──
    print()
    print("=" * 70)
    print("B. 峰值 allocated 随序列长度（同一 prompt 反复截断）")
    print("=" * 70)
    task = None
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)["id"] == CRASH_ID:
            task = json.loads(line)
            break
    msgs = [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": M.build_prompt(task)}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    full = tok(text, add_special_tokens=False, return_tensors="pt").input_ids
    print("  完整序列 = %d tokens" % full.shape[1])

    rows = []
    for n in (512, 1024, 2048, 4096, full.shape[1]):
        ids = full[:, :n].to(m.device)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated() / 2**30
        try:
            with torch.no_grad():
                m.generate(input_ids=ids, do_sample=False, max_new_tokens=4,
                           pad_token_id=tok.pad_token_id or tok.eos_token_id)
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("  seq=%5d  峰值 %6.2f GiB（基线 %5.2f，增量 %6.2f）"
                  % (n, peak, base, peak - base))
            rows.append((n, peak - base))
        except RuntimeError as e:
            if "out of memory" not in str(e).lower():
                raise
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("  seq=%5d  ⛔ OOM（峰值 %6.2f GiB，基线 %5.2f）" % (n, peak, base))
            rows.append((n, None))
            break

    print()
    print("增长形状：")
    prev = None
    for n, inc in rows:
        if inc is None:
            print("  seq %5d ⇒ OOM" % n)
            continue
        if prev:
            dn = n - prev[0]
            di = inc - prev[1]
            print("  seq %5d ⇒ 增量 %6.2f GiB；相对上一档 +%.2f GiB / +%d tokens = %.3f MiB/token"
                  % (n, inc, di, dn, di * 1024 / dn))
        else:
            print("  seq %5d ⇒ 增量 %6.2f GiB" % (n, inc))
        prev = (n, inc)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
