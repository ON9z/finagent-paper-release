# -*- coding: utf-8 -*-
"""把 quote 语料转成 mc4_qlora_train 的冻结格式（tasks/prompts/y_hard 三件一致）。

⚠ 题面必须 == evals/run.py:build_prompt(task) 的**逐字节**产出（训练器会自证）。
目标 = '{"spans":[..],"op":".."}' 字符串 ⇒ 训练时加 --target-raw。
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "evals"))
from run import build_prompt  # noqa: E402
from _mc4_quote_common import render_user  # noqa: E402

TRAIN = pathlib.Path("logs/tmp/_mc4/_quote_train.jsonl")
EVAL = pathlib.Path("logs/tmp/_mc4/_quote_eval.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/quote_corpus_v1")


def to_task(it):
    return {"id": it["id"], "type": "format", "input": render_user(it),
            "criteria": {}, "skeleton_id": "sk_quote", "slots": {"kind": it["kind"]}}


def dump(p, rows):
    p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")


def main() -> int:
    tr = [json.loads(l) for l in TRAIN.read_text(encoding="utf-8").splitlines() if l.strip()]
    ev = [json.loads(l) for l in EVAL.read_text(encoding="utf-8").splitlines() if l.strip()]
    OUT.mkdir(parents=True, exist_ok=True)
    tasks, prompts, ys = [], [], []
    for it in tr:
        t = to_task(it)
        tasks.append(t)
        prompts.append({"id": t["id"], "prompt": build_prompt(t)})
        target = {"spans": it["gold_spans"], "op": it["gold_op"]}
        ys.append({"id": t["id"], "y_hard": json.dumps(target, ensure_ascii=False)})
    dump(OUT / "tasks.jsonl", tasks)
    dump(OUT / "train_prompts.jsonl", prompts)
    dump(OUT / "y_hard.jsonl", ys)
    # 评测面：同一份题面（供 _mc4_quote_eval 直接读，避免二次渲染漂移）
    ev_t = []
    for it in ev:
        t = to_task(it)
        t["_item"] = it          # 评测脚本直接用原 item（cands/gold）
        t["_prompt"] = build_prompt(t)
        ev_t.append(t)
    dump(pathlib.Path("logs/tmp/_mc4/_quote_eval_tasks.jsonl"), ev_t)
    print("corpus", len(tasks), "eval", len(ev_t))
    print("sample prompt:\n", prompts[0]["prompt"][:500])
    print("sample y:", ys[0]["y_hard"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
