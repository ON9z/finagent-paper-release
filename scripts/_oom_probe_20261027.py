# -*- coding: utf-8 -*-
"""诊断 2026-10-27 13:1x 学生臂 CUDA OOM 的**根因**（⛔ 不改评测代码，只量）。

事实（`student_run.log`，13:15 落盘）：
  - 崩在第 26 题 `exd_0026`（prompt 5708 tokens），前 25 题最大 4953 tokens，全过；
  - 报错 `Tried to allocate 914.00 MiB` / `13.06 GiB is allocated by PyTorch`（8 GiB 卡）。

假设（按可测性排序）：
  H1 **prefill 全量 logits**：`[1, seq, 151936]`，seq≈5708 ⇒ bf16 1.73 GB / fp32 3.47 GB。
     transformers 5.15 本会自动加 `logits_to_keep=1`（`generation/utils.py:2615`），
     ⚠ 但本仓用的是 **PeftModel**，它把 `prepare_inputs_for_generation` 换成了自己的方法
     （`peft_model.py:2231`）⇒ 该优化**可能被吃掉**。⛔ 这只是读代码，不是实测。
  H2 KV cache + 激活随 seq 线性增长（不至于 8 GB，但可测）。

⚠ 本件**只读**：不写语料、不改 `mc4_probe_eval.py`、不落判决。
⚠ 单卡 8 GB ⇒ 开跑前确认无别的 GPU 任务（并发实测 rc=139）。

用法：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_oom_probe_20261027.py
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
MAX_NEW = 8                     # ⚠ 诊断只看 **prefill 峰值**；输出长度与 OOM 无关


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def resolve_snap() -> str:
    c = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    if not c:
        raise SystemExit("⛔ 未找到 7B snapshot：%s" % SNAP7B_GLOB)
    c.sort(key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))
    return c[-1]


def main() -> int:
    sys.path.insert(0, str(REPO / "scripts"))
    M = _load("mc4_probe_eval", REPO / "scripts/mc4_probe_eval.py")
    M.SNAP = resolve_snap()
    M.MAX_NEW = MAX_NEW

    task = None
    for line in TASKS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r["id"] == CRASH_ID:
            task = r
            break
    if task is None:
        raise SystemExit("⛔ 找不到题 %s" % CRASH_ID)

    import torch
    from transformers import AutoTokenizer, BitsAndBytesConfig

    m = M.build_arm("R_nf4", str(ADAPTER), torch, BitsAndBytesConfig)
    tok = AutoTokenizer.from_pretrained(M.SNAP)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    prompt = M.build_prompt(task)
    print("[题] %s prompt chars=%d" % (CRASH_ID, len(prompt)))
    msgs = [{"role": "system", "content": M.SYSTEM}, {"role": "user", "content": prompt}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, add_special_tokens=False, return_tensors="pt").input_ids.to(m.device)
    seq = ids.shape[1]
    print("[序列] %d tokens" % seq)

    # ── 接线自证：这台机器上 `_supports_logits_to_keep()` 在**哪个对象**上为真 ──
    print("[自证] PeftModel._supports_logits_to_keep() =", m._supports_logits_to_keep(),
          "（PeftModel.forward 签名是 *args/**kwargs ⇒ 预期 False）")
    print("[自证] base Qwen2 支持 logits_to_keep =",
          "logits_to_keep" in set(__import__("inspect").signature(m.base_model.forward).parameters))
    print("[自证] 被换掉的 prepare_inputs_for_generation =", type(m.base_model.prepare_inputs_for_generation))
    pk = m.base_model.prepare_inputs_for_generation(ids, do_sample=False, max_new_tokens=MAX_NEW,
                                                    pad_token_id=tok.pad_token_id or tok.eos_token_id)
    print("[自证] 它返回的 model_inputs 键 =", sorted(pk.keys()))
    print("[自证] 其中含 logits_to_keep 吗 =", "logits_to_keep" in pk)

    # ── 臂 1：`gen_reply` 的**原样**调用（不带任何新参数）──
    def run(tag, **extra):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        try:
            with torch.no_grad():
                out = m.generate(input_ids=ids, do_sample=False, max_new_tokens=MAX_NEW,
                                 pad_token_id=tok.pad_token_id or tok.eos_token_id, **extra)
            peak = torch.cuda.max_memory_allocated() / 2**30
            print("[%s] ✅ 峰值 allocated = %.2f GiB · 新生成 %d tokens"
                  % (tag, peak, out.shape[1] - ids.shape[1]))
            return peak
        except RuntimeError as e:
            peak = torch.cuda.max_memory_allocated() / 2**30
            if "out of memory" not in str(e).lower():
                raise
            print("[%s] ⛔ OOM：%s" % (tag, str(e).splitlines()[0]))
            print("[%s]    峰值 allocated = %.2f GiB" % (tag, peak))
            return None
        finally:
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    p1 = run("臂1 原样")
    p2 = run("臂2 logits_to_keep=1", logits_to_keep=1)
    print()
    if p1 is not None and p2 is not None:
        print("★ 峰值差 = %.2f GiB（%.2f → %.2f）"
              % (p1 - p2, p1, p2))
    print("★ 结论口径：若两者**相等** ⇒ `logits_to_keep` 早已生效，OOM 不是 H1；"
          "若臂 2 明显更低 ⇒ H1 成立，修法是在 `gen_reply` 里显式传 `logits_to_keep=1`。")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
