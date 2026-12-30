# -*- coding: utf-8 -*-
"""S816 —— 「让学生先写中间步、再写 JSON」**要不要改评测契约**？

⛔ 零 GPU、零 API。只 `import` 官方判分器 `evals/run.py:SCORERS` 与
`_s299.last_json`（当年产 `ok` 的那一个，准则 32），喂 5 种响应形状给
**冻结面第 1 题**，看判分结果是否仍为 True。

## 为什么必须量
`DISSECT-COMPUTE-FACE-20261107.md` §4.15 写了一句很强的话：
「任何『这块面超越老师』的说法都只能来自改契约给工具 = 换任务」。
⚠ 若判分器其实**容忍** JSON 前面有中间步，那这句话是**错的** ——
scratchpad 这条路**不改契约**也能走，§4.15 的裁定就要收回一半。

## 判据（跑前写死，双向）
- **正控**：纯 JSON 必须 True（否则判分器/金标取错，本件作废）。
- **反向控**：把 answer 改坏 0.02 元必须 False（否则容忍变成「什么都对」）。
- **待测**：链 + JSON ⇒ 若 True，则**不改契约**；若 False，则 §4.15 原话成立。
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path("C:/Users/<USER>/finagent")
sys.path.insert(0, str(REPO / "evals"))
from run import SCORERS  # noqa: E402


def _load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


last_json = _load("s299", REPO / "logs/tmp/_mc4/_s299_s4_compute_elicitation_20261104.py").last_json
FENCE = "`" * 3


def main() -> int:
    tasks = [json.loads(l) for l in
             (REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    t = tasks[0]
    gold = dict(t["criteria"]["fields"])
    good = json.dumps({"fields": gold}, ensure_ascii=False)
    bad = dict(gold)
    k = "answer"
    bad[k] = round(float(gold[k]) + 0.02, 4)
    bads = json.dumps({"fields": bad}, ensure_ascii=False)
    chain = ("Sum step: 16.28+17.15=33.43; +16.48=49.91; +16.09=66.00. "
             "Total/20 = 15.26.\n")

    cases = [
        ("① 纯 JSON（正控）", good, True),
        ("② 链 + JSON", chain + good, None),
        ("③ 链 + 围栏 JSON", chain + FENCE + "json\n" + good + "\n" + FENCE, None),
        ("④ JSON 在前、链在后", good + "\n" + chain, None),
        ("⑤ 先给错的、再给对的", chain + bads + "\n" + good, None),
        ("⑥ 反向控：纯 JSON 改坏 0.02", bads, False),
    ]

    print("题：%s  type=%s" % (t["id"], t["type"]))
    print("金标：%s" % json.dumps(gold, ensure_ascii=False))
    print("=" * 78)
    res = {}
    for name, raw, want in cases:
        resp = last_json(raw) or {}
        ok, why = SCORERS[t["type"]](resp, t["criteria"])   # ⚠ 返回 (bool, why) 二元组
        res[name] = ok
        if want is not None and ok != want:
            print("%-28s ok=%-5s why=%s  ⛔ 与预期相反" % (name, ok, why))
        flag = "" if want is None else ("  ✓" if ok == want else "  ⛔ 与预期相反")
        print("%-28s ok=%-5s last_json=%s%s"
              % (name, ok, json.dumps(resp, ensure_ascii=False)[:52], flag))

    print("=" * 78)
    if res["① 纯 JSON（正控）"] is not True:
        print("⛔ 正控未过 ⇒ 本件作废")
        return 5
    if res["⑥ 反向控：纯 JSON 改坏 0.02"] is not False:
        print("⛔ 反向控未过 ⇒ 判分器在这儿「什么都对」，本件作废")
        return 6
    print("✓ 正控 + 反向控都过")
    scratchpad_ok = all(res[k] for k in
                        ("② 链 + JSON", "③ 链 + 围栏 JSON", "④ JSON 在前、链在后",
                         "⑤ 先给错的、再给对的"))
    print("⇒ scratchpad 不改契约？ %s" % ("**是**（判分器容忍 JSON 前的中间步）" if scratchpad_ok else "**否**"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
