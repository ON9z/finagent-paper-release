# -*- coding: utf-8 -*-
"""MC-4 蒸馏 v2：把 pilot 生成件（`pilot_train_fit.jsonl`）→ 训练器可读的**三件语料**。

下游 = `scripts/mc4_qlora_train.py`，它的 `load_corpus` 有**硬断言**：
    set(tasks) == set(y_hard) == set(train_prompts) 且 train_prompts[id] == build_prompt(task)
⭐ 本脚本**逐条重算** `build_prompt(task)` 并与生成件里存的 `prompt` **逐字节比**（准则 32：
   量到的那一份 == 写下的那一份）—— ⛔ 不手抄、⛔ 不「看起来一样」。

出处：冻结件 `docs/mc4-distill-v2-frozen-20261010.md` §1 第 3 条字段表 + 顾问第 32 轮 Q4
    （pilot 过门后**训练 pilot 读 `Delta_p_pp`** 才允许放大）。

⛔ 只读生成件、只写 `--out`（默认 `logs/tmp/_mc4/distill_v2_corpus`）；⛔ 不碰尺子/`run.py`。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "evals"))

from run import build_prompt                                          # noqa: E402

DEFAULT_IN = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_pilot" / "pilot_train_fit.jsonl"
DEFAULT_OUT = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus"


def _write_jsonl(p: pathlib.Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=str(DEFAULT_IN))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args()

    src = pathlib.Path(a.inp)
    out = pathlib.Path(a.out)
    recs = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not recs:
        print("⛔ 生成件为空"); return 1

    tasks, prompts, ys = [], [], []
    for r in recs:
        if "input" not in r:
            print(f"⛔ {r['id']} 缺 `input` 字段 ⇒ 生成件是旧版（⛔ 不许反推题面）"); return 1
        task = {"id": r["id"], "type": r["type"], "input": r["input"], "criteria": r["criteria"]}
        # ⭐ 重算并逐字节比 —— 训练题面必须 == 评测面函数此刻的产出
        got = build_prompt(task)
        if got != r["prompt"]:
            print(f"⛔ {r['id']}：重算 build_prompt(task) ≠ 生成件里的 prompt ⇒ 题面漂了")
            return 1
        tasks.append(task)
        prompts.append({"id": r["id"], "prompt": got})
        ys.append({"id": r["id"], "y_hard": r["canonical"]})

    _write_jsonl(out / "tasks.jsonl", tasks)
    _write_jsonl(out / "train_prompts.jsonl", prompts)
    _write_jsonl(out / "y_hard.jsonl", ys)
    byt = {t: sum(1 for r in recs if r["type"] == t) for t in ("tool_call", "classify", "extract", "format")}
    print(f"✅ 语料落盘 {out}")
    print(f"   n={len(recs)}  {byt}")
    print(f"   源 = {src.name}（§1 字段表逐条满足 · build_prompt 重算逐字节相等）")
    print("   ⚠ 下游：python -X utf8 scripts/mc4_qlora_train.py --corpus <相对ROOT路径> --out <adapterdir> [--dry-run]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
