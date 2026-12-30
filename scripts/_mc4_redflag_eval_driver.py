# -*- coding: utf-8 -*-
"""等待 label SFT 训练完成 → 同 grouped test 上跑 adapter 与 base Qwen 生成评测（顺序，单 GPU）。"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
PY = sys.executable


def run(script: str, args: list[str], log: pathlib.Path) -> int:
    cmd = [PY, "-u", "-X", "utf8", str(ROOT / "scripts" / script)] + args
    with log.open("w", encoding="utf-8") as f:
        return subprocess.call(cmd, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)


def main() -> int:
    manifest = TMP / "_adapter_redflag_label_sft_v1" / "TRAIN_MANIFEST.json"
    t0 = time.time()
    while not manifest.exists():
        if time.time() - t0 > 45 * 60:
            print("WAIT_TIMEOUT", flush=True)
            return 2
        time.sleep(5)
    print("TRAIN_MANIFEST_READY", flush=True)
    src = str(TMP / "redflag_llm_grouped_direct" / "test_prompts.jsonl")
    out = TMP / "redflag_llm_grouped_direct"
    rc1 = run("_mc4_redflag_local_gen_eval.py",
              ["--src", src, "--adapter", str(TMP / "_adapter_redflag_label_sft_v1"),
               "--limit", "300", "--tag", "label_sft_v1_test300", "--max-new", "320",
               "--out-dir", str(out)], TMP / "_eval_label_sft_v1.log")
    print("EVAL_ADAPTER_RC", rc1, flush=True)
    rc2 = run("_mc4_redflag_local_gen_eval.py",
              ["--src", src, "--adapter", "", "--limit", "300", "--tag", "base_qwen_test300",
               "--max-new", "320", "--out-dir", str(out)], TMP / "_eval_base_qwen.log")
    print("EVAL_BASE_RC", rc2, flush=True)
    (TMP / "_eval_driver_done.json").write_text(json.dumps(
        {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "adapter_rc": rc1, "base_rc": rc2}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return 0 if rc1 == 0 and rc2 == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
