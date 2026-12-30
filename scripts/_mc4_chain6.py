# -*- coding: utf-8 -*-
"""chain6：等 chain5 ⇒ base 评测（v2 题：30 基础 + 40 计算面）⇒ SFT v2 ⇒ adapter 评测。

⛔ 一卡一作业；每步单日志。
"""
from __future__ import annotations

import pathlib
import subprocess
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
TMP = ROOT / "logs/tmp/_mc4"
PYV = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
LOG = TMP / "_chain6.log"


def log(m: str) -> None:
    with LOG.open("a", encoding="utf-8") as f:
        f.write(m + "\n")


def run(name: str, args: list[str], out: pathlib.Path) -> None:
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w", encoding="utf-8", errors="replace") as f:
        subprocess.run([PYV, "-u", "-X", "utf8"] + args, cwd=str(ROOT),
                       stdout=f, stderr=subprocess.STDOUT)


def main() -> int:
    t0 = time.time()
    while True:
        try:
            if "CHAIN5_DONE" in (TMP / "_chain5.log").read_text(encoding="utf-8", errors="replace"):
                break
        except Exception:
            pass
        if time.time() - t0 > 5400:
            log("WARN chain5 未见 DONE，90 分钟后继续")
            break
        time.sleep(20)
    T = "logs/tmp/_mc4/_quote_eval_tasks_v2.jsonl"
    run("QUOTE_EVAL_BASE_V2", ["scripts/_mc4_quote_eval.py", "--tasks", T,
                               "--out", "logs/tmp/_mc4/_quote_eval_base_v2.jsonl"],
        TMP / "_quote_eval_base_v2.log")
    run("QUOTE_SFT_V2", ["scripts/mc4_qlora_train.py",
                         "--corpus", "logs/tmp/_mc4/quote_corpus_v2",
                         "--out", "logs/tmp/_mc4/_adapter_quote_v2", "--config", "full",
                         "--seq", "1024", "--epochs", "1", "--target-raw"],
        TMP / "_train_quote_v2.log")
    run("QUOTE_EVAL_ADAPTER_V2", ["scripts/_mc4_quote_eval.py",
                                  "--adapter", "logs/tmp/_mc4/_adapter_quote_v2",
                                  "--tasks", T,
                                  "--out", "logs/tmp/_mc4/_quote_eval_adapter_v2.jsonl"],
        TMP / "_quote_eval_adapter_v2.log")
    log(f"CHAIN6_DONE {time.strftime('%H:%M')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
