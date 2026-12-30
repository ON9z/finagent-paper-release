# -*- coding: utf-8 -*-
"""quote 语料 v2：基础 4 算子（240）+ 计算面 5 算子（125）合并；评测 30+40。"""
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

TMP = REPO / "logs/tmp/_mc4"
OUT = TMP / "quote_corpus_v2"


def load(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def to_task(it):
    return {"id": it["id"], "type": "format", "input": render_user(it),
            "criteria": {}, "skeleton_id": "sk_quote", "slots": {"kind": it["kind"]}}


def dump(p, rows):
    p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")


def main() -> int:
    tr = load(TMP / "_quote_train.jsonl") + load(TMP / "_quote_battery_train.jsonl")
    ev = load(TMP / "_quote_eval.jsonl") + load(TMP / "_quote_battery_eval.jsonl")
    OUT.mkdir(parents=True, exist_ok=True)
    tasks, prompts, ys = [], [], []
    for it in tr:
        t = to_task(it)
        tasks.append(t)
        prompts.append({"id": t["id"], "prompt": build_prompt(t)})
        ys.append({"id": t["id"], "y_hard": json.dumps(
            {"spans": it["gold_spans"], "op": it["gold_op"]}, ensure_ascii=False)})
    dump(OUT / "tasks.jsonl", tasks)
    dump(OUT / "train_prompts.jsonl", prompts)
    dump(OUT / "y_hard.jsonl", ys)
    ev_t = []
    for it in ev:
        # ⚠ 2026-12-13 实伤：ROE 查询题把「日频日期」写进题面，而证据期间是报告期
        #   ⇒ 适配器正确地按期间不匹配弃答，被误判为错。评测题面改成「最新一期」。
        if it["kind"] == "lookup" and "ROE" in it["question"]:
            rpt = next((c["date"] for c in it["cands"]
                        if c["field"] == "roe" and c["code"] == it["code"]), "")
            it = dict(it)
            it["question"] = (f"{it['code']} 最新一期（报告期 {rpt}）的ROE(%)是多少？"
                              f"只答数值/名称。")
        # ⚠ id 加 v2_ 前缀：v1/v2 两套候选顺序不同 ⇒ 同 id 会在汇总里互相覆盖
        it = dict(it)
        it["id"] = "v2_" + it["id"]
        t = to_task(it)
        t["_item"] = it
        t["_prompt"] = build_prompt(t)
        ev_t.append(t)
    dump(TMP / "_quote_eval_tasks_v2.jsonl", ev_t)
    print("train", len(tasks), "eval", len(ev_t))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
