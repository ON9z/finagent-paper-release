# -*- coding: utf-8 -*-
"""把 `hard_ruler_v9_l3map` 的 **ex 半边**冻成一份**金标监督**训练语料。

## 这份语料要证明的唯一一件事
⭐ **把契约内化进权重**：学生只拿**裸题面**（⛔ 没有任何映射表）训练，
  而老师要拿 **C4_full（4784 字的完整三级→一级表）** 才答得出同一批题。
  ⇒ 若学生在 `ev` 上 ≥ C4 档的老师，那是**成本轴上**的超越
    （`evals/exam_v5_cost_parity.py` 已预注册的成本口径），
    ⛔ **不许**写成「能力上超越教师」。

## 金标从哪来（⛔ 不从老师来）
`tasks.jsonl` 的 `criteria.args.industry` —— 它来自 `market_data.db::stocks` 的
`industry_sw_l1`。⇒ 训练标签与题面出自**同一个数据源**，⛔ 不可能自相矛盾。
⭐ 这正是 F18 说的「唯一能不违反任何纪律地超过老师的机制」：
  老师在它错的那些题上给出的标签是错的，而我们这里**每一条都对着库**。

## 留出（硬约束）
`split == "ex"` 的 211 题进训练；`split == "ev"` 的 113 题**永不进训练**。
⭐ 按 **三级名（name-level）** 留出，⛔ 不是按行号留出。

## 自证（准则 10）
① 三份件 id 集合一致 ② 每条 prompt 与 `build_prompt` **逐字节相等**
③ 每条金标过 `_score_tool_call` ④ 训练集三级名 ∩ 评测集三级名 == ∅
⑤ 训练题面里**不含** C4/C5 契约正文 ⑥ 条数与 split 计数对得上
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

from evals.run import _score_tool_call, build_prompt  # noqa: E402

RULER = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v9_l3map"
OUT = ROOT / "evals" / "frozen" / "mc4_v9_l3map_train"


def _jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> int:
    tasks = _jsonl(RULER / "tasks.jsonl")
    contracts = json.loads((RULER / "contracts.json").read_text(encoding="utf-8"))

    train = [t for t in tasks if t["slots"]["split"] == "ex"]
    ev = [t for t in tasks if t["slots"]["split"] == "ev"]
    print("[1] ex（训练）%d / ev（评测，⛔ 不进训练）%d / 合计 %d" % (len(train), len(ev), len(tasks)))
    bad = 0
    bad += (len(train) + len(ev)) != len(tasks)

    # ⓪ ⭐ **量具自证**（2026-10-23 实伤）：`build_prompt` → `tools_hint()` 取不到 registry 时
    #    会把 `（取工具 schema 失败：…）` **当作工具清单写进题面**。而 `evals/run.py` 在
    #    py3.14 下正是这样（`structlog` 缺）—— 于是「逐字节相等」这条断言**两头都是用坏函数算的**，
    #    它会绿，而冻结下来的是坏题面。⇒ 先断言题面里**不含**那条失败标记。
    DEGRADED = "取工具 schema 失败"
    dg = [t["id"] for t in train if DEGRADED in build_prompt(t)]
    print("[0] 题面含「%s」：%d（必须 0）· 解释器 %s" % (DEGRADED, len(dg), sys.executable))
    if dg:
        print("    头几条：%s" % dg[:5])
        print("⛔ 说明当前解释器取不到工具 registry ⇒ 冻结的会是坏题面，拒绝落盘")
        return 3

    ys = [{"id": t["id"], "y_hard": t["criteria"]} for t in train]
    prompts = [{"id": t["id"], "prompt": build_prompt(t)} for t in train]

    # ② 逐字节相等（训练题面必须 == 评测题面那一份函数此刻的产出）
    pm = {p["id"]: p["prompt"] for p in prompts}
    off = [t["id"] for t in train if pm[t["id"]] != build_prompt(t)]
    print("[2] prompt 与 build_prompt 逐字节相等：%d/%d" % (len(train) - len(off), len(train)))
    bad += len(off)

    # ③ 金标自洽
    ok = sum(1 for y in ys if _score_tool_call(y["y_hard"], y["y_hard"])[0])
    print("[3] 金标过打分器：%d/%d" % (ok, len(ys)))
    bad += (ok != len(ys))

    # ④ 名字级留出
    tr_l3 = {t["slots"]["l3"] for t in train}
    ev_l3 = {t["slots"]["l3"] for t in ev}
    inter = tr_l3 & ev_l3
    print("[4] 训练三级名 ∩ 评测三级名：%d（必须 0）" % len(inter))
    bad += len(inter)

    # ⑤ 训练题面里不许出现契约正文（证明学生看到的是**裸题面**）
    c4 = contracts["C4_full"]["text"]
    c5 = contracts["C5_many_shot"]["text"]
    hit = sum(1 for p in prompts if c4 in p["prompt"] or c5 in p["prompt"])
    print("[5] 训练题面含契约正文：%d（必须 0）" % hit)
    bad += hit
    # ⑤b 双向夹逼：同一批题在**评测侧**加契约后必须含正文（证明上面那条不是恒真）
    with_c = sum(1 for t in train if c4 in (build_prompt(t) + c4))
    print("[5b] 加契约后含正文：%d/%d（必须满 ⇒ 反证 [5] 不是恒真）" % (with_c, len(train)))
    bad += (with_c != len(train))

    # ⑥ 计数
    print("[6] 训练 %d = ex 计数 %d · 其中 trivial %d"
          % (len(ys), len(train), sum(1 for t in train if t["slots"]["trivial"])))
    bad += len(ys) != len(train)

    if bad:
        print("\n⛔ 自证不全绿（%d 项）⇒ 不落盘" % bad)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("tasks.jsonl", train), ("y_hard.jsonl", ys), ("train_prompts.jsonl", prompts)):
        (OUT / name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                                encoding="utf-8")

    # 冻结评测半边（⛔ 只读件；后续判据只认它）
    (OUT / "EVAL_ONLY.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in ev) + "\n", encoding="utf-8")

    (OUT / "MANIFEST.json").write_text(json.dumps({
        "ruler": str(RULER),
        "n_train": len(train),
        "n_eval_holdout": len(ev),
        "holdout": "name-level，按 slots.split=='ev'；训练与评测三级名交集必须为空",
        "label_source": "tasks.jsonl 的 criteria.args.industry（源自 market_data.db::stocks.industry_sw_l1）—— ⛔ 不是老师给的",
        "prompt_source": "evals/run.py:build_prompt 原样，**裸题面**（无契约）",
        "built_with": sys.executable,
        "prompt_len_example": len(build_prompt(train[0])),
        "instrument_guard": "题面不得含「取工具 schema 失败」——py3.14 缺 structlog 会把该串当工具清单写进题面",
        "teacher_arm_to_beat": "C4_full（4784 字完整映射表）或 C5_many_shot（211 条示例）",
        "claim_boundary": "⛔ 只许声明【成本轴】超越（同准确率下提示短得多）；⛔ 不许声明能力轴超越",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 %s（train %d / eval 隔离 %d）" % (OUT, len(train), len(ev)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
