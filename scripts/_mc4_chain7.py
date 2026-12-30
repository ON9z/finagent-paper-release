# -*- coding: utf-8 -*-
"""chain7：SFT v3（vol 算子改「定实体」）⇒ adapter 评测（70 题）。"""
from __future__ import annotations
import pathlib, subprocess, time
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
TMP = ROOT / "logs/tmp/_mc4"
PYV = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
LOG = TMP / "_chain7.log"
def log(m):
    with LOG.open("a", encoding="utf-8") as f: f.write(m + "\n")
def run(name, args, out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w", encoding="utf-8", errors="replace") as f:
        subprocess.run([PYV, "-u", "-X", "utf8"] + args, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
def main():
    log(f"START {time.strftime('%H:%M')}")
    run("QUOTE_SFT_V3", ["scripts/mc4_qlora_train.py", "--corpus", "logs/tmp/_mc4/quote_corpus_v2",
                         "--out", "logs/tmp/_mc4/_adapter_quote_v2", "--config", "full",
                         "--seq", "1024", "--epochs", "1", "--target-raw"], TMP / "_train_quote_v3.log")
    run("QUOTE_EVAL_ADAPTER_V2", ["scripts/_mc4_quote_eval.py", "--adapter", "logs/tmp/_mc4/_adapter_quote_v2",
                                  "--tasks", "logs/tmp/_mc4/_quote_eval_tasks_v2.jsonl",
                                  "--out", "logs/tmp/_mc4/_quote_eval_adapter_v2.jsonl"],
        TMP / "_quote_eval_adapter_v2.log")
    log(f"CHAIN7_DONE {time.strftime('%H:%M')}")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
