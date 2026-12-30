# -*- coding: utf-8 -*-
"""GPU 队列 chain5：等 chain4 收尾 ⇒ 开卷 eval（base 三臂）⇒ quote SFT ⇒ quote eval（base/adapter）。

⛔ 一卡一作业；每步日志单独落盘；chain 自身只写 _chain5.log。
"""
from __future__ import annotations

import pathlib
import subprocess
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
TMP = ROOT / "logs/tmp/_mc4"
PYV = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
LOG = TMP / "_chain5.log"


def log(msg: str) -> None:
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def run(name: str, args: list[str], out: pathlib.Path) -> None:
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w", encoding="utf-8", errors="replace") as f:
        subprocess.run([PYV, "-u", "-X", "utf8"] + args, cwd=str(ROOT),
                       stdout=f, stderr=subprocess.STDOUT)


def main() -> int:
    # 等 chain4 的完成标记；最多等 60 分钟（它要是崩了，不无限卡）
    t0 = time.time()
    while True:
        try:
            txt = (TMP / "_chain4.log").read_text(encoding="utf-8", errors="replace")
        except Exception:
            txt = ""
        if "CHAIN4_DONE" in txt:
            break
        if time.time() - t0 > 3600:
            log("WARN chain4 未见 DONE，60 分钟后继续")
            break
        time.sleep(20)
    run("OPENBOOK_EVAL", ["scripts/_mc4_openbook_eval.py", "--per-kind", "10",
                          "--max-new", "120", "--out", "logs/tmp/_mc4/_openbook_eval.jsonl"],
        TMP / "_openbook_eval.log")
    run("QUOTE_EVAL_BASE", ["scripts/_mc4_quote_eval.py",
                            "--out", "logs/tmp/_mc4/_quote_eval_base.jsonl"],
        TMP / "_quote_eval_base.log")
    run("QUOTE_SFT", ["scripts/mc4_qlora_train.py", "--corpus", "logs/tmp/_mc4/quote_corpus_v1",
                      "--out", "logs/tmp/_mc4/_adapter_quote_v1", "--config", "full",
                      "--seq", "1024", "--epochs", "2", "--target-raw"],
        TMP / "_train_quote.log")
    run("QUOTE_EVAL_ADAPTER", ["scripts/_mc4_quote_eval.py",
                               "--adapter", "logs/tmp/_mc4/_adapter_quote_v1",
                               "--out", "logs/tmp/_mc4/_quote_eval_adapter.jsonl"],
        TMP / "_quote_eval_adapter.log")
    log(f"CHAIN5_DONE {time.strftime('%H:%M')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
