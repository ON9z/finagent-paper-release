# -*- coding: utf-8 -*-
"""在 advisor-corrected grouped test 上顺序评测 v3 adapter 与 base Qwen（单 GPU）。"""
from __future__ import annotations
import json, pathlib, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
PY = sys.executable
out = TMP / "redflag_llm_grouped_direct"
src = str(out / "test_prompts.jsonl")
rcs = {}
for tag, adapter in (("label_sft_v3_test300", str(TMP / "_adapter_redflag_label_sft_v3")),
                     ("base_qwen_test300_v3", "")):
    cmd = [PY, "-u", "-X", "utf8", str(ROOT / "scripts/_mc4_redflag_local_gen_eval.py"),
           "--src", src, "--adapter", adapter, "--limit", "300", "--tag", tag,
           "--max-new", "320", "--out-dir", str(out)]
    with (TMP / f"_eval_{tag}.log").open("w", encoding="utf-8") as f:
        rc = subprocess.call(cmd, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
    rcs[tag] = rc
    print(tag, rc, flush=True)
(TMP / "_eval_v3_driver_done.json").write_text(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "rc": rcs}, ensure_ascii=False, indent=1), encoding="utf-8")
