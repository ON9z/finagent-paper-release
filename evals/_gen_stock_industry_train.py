# -*- coding: utf-8 -*-
"""把 `stock_industry_v1` 的 **ex 半边**冻成金标监督训练语料。

## 这份语料要证明的事（与 v9 那份**不同**，别混）
  · v9（`mc4_v9_l3map_train`）：契约 4784 字 ⇒ 学生内化后只赢**成本轴**。
  · 本份：知识库 **58882 字 / 5203 行**，学生上下文 **32768 token 装不下整表** ⇒
    ⭐ 学生**只能**用权重；老师装得下 ⇒ 必须**从上下文里找**。
    ⇒ 这是 F18 三条逃逸里的**第一条（契约大到写不进提示）**，不是成本轴。

## 金标（⛔ 不从老师来）
`tasks.jsonl` 的 `criteria.fields`，逐条来自 `market_data.db::stocks.industry_sw_l1`。

## 两种题面都进训练（否则批量轴对学生不公平）
  · `stock_l1_single`（1 只 ⇒ 1 个字段）
  · `stock_l1_batch10`（10 只 ⇒ 10 个字段）
  ⚠ 只在单条上训练、却拿批量题去评 ⇒ 评的是**格式泛化**，不是**知识**（S7_format 的老坑）。

## 留出
`split == "ex"` 进训练；`split == "ev"` **永不进训练**。按**股票名**留出。

## 自证（准则 10：全绿才落盘）
  ① 题面与 `build_prompt` 逐字节相等 ② 每条金标过 `_score_extract`
  ③ 训练名 ∩ 评测名 == ∅ ④ 题面里不含契约正文（且加契约后必含 ⇒ 反证 ④ 不是恒真）
  ⑤ 两种子轴的条数与 split 计数对得上 ⑥ 批量题的 10 个字段与 slots 逐项一致
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

from evals.run import _score_extract, build_prompt  # noqa: E402

RULER = ROOT / "logs" / "tmp" / "_mc4" / "stock_industry_v1"
OUT = ROOT / "evals" / "frozen" / "stock_industry_v1_train"


def _jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> int:
    single = _jsonl(RULER / "tasks_single.jsonl")
    batch = _jsonl(RULER / "tasks_batch10.jsonl")
    contracts = json.loads((RULER / "contracts.json").read_text(encoding="utf-8"))
    tasks = single + batch

    train = [t for t in tasks if t["slots"]["split"] == "ex"]
    ev = [t for t in tasks if t["slots"]["split"] == "ev"]
    bad = 0
    print("[1] ex（训练）%d / ev（评测）%d / 合计 %d"
          % (len(train), len(ev), len(tasks)))
    print("    训练：单条 %d · 批量 %d"
          % (sum(1 for t in train if t["sub_axis"] == "stock_l1_single"),
             sum(1 for t in train if t["sub_axis"].startswith("stock_l1_batch"))))
    bad += (len(train) + len(ev)) != len(tasks)

    # ⓪ 量具自证（F19）：本题型是 `extract`，`build_prompt` **不调** `tools_hint()`
    #    ⇒ 这条在**结构上**就恒为 0。仍写出来并**标注它是结构性的**，⛔ 不冒充一道真闸。
    DEGRADED = "取工具 schema 失败"
    dg = [t["id"] for t in train if DEGRADED in build_prompt(t)]
    print("[0] 题面含「%s」：%d（结构性必为 0：extract 题型不追加工具清单）· 解释器 %s"
          % (DEGRADED, len(dg), sys.executable))
    bad += len(dg)

    ys = [{"id": t["id"], "y_hard": t["criteria"]} for t in train]
    prompts = [{"id": t["id"], "prompt": build_prompt(t)} for t in train]

    pm = {p["id"]: p["prompt"] for p in prompts}
    off = [t["id"] for t in train if pm[t["id"]] != build_prompt(t)]
    print("[2] prompt 与 build_prompt 逐字节相等：%d/%d" % (len(train) - len(off), len(train)))
    bad += len(off)

    ok = sum(1 for y in ys if _score_extract(y["y_hard"], y["y_hard"])[0])
    print("[3] 金标过打分器：%d/%d" % (ok, len(ys)))
    bad += (ok != len(ys))

    # ⭐ 负控（准则 10）：上面那条对**任何** dict 都可能为真 ⇒ 不篡改一次就证明不了它真在判。
    #   改一个字段值 ⇒ 必须变红；批量题改**中间那一个** ⇒ 也必须变红（证明逐字段比，不是比整体）。
    neg = 0
    for y in ys[:200]:
        f = y["y_hard"]["fields"]
        if not f:
            neg += 1
            continue
        k = sorted(f)[len(f) // 2]
        fake = {"fields": dict(f)}
        fake["fields"][k] = "__WRONG__"
        if _score_extract(fake, y["y_hard"])[0]:
            neg += 1
    print("[3b] 负控：篡改一个字段后**仍判对**的：%d（必须 0；抽样 200）" % neg)
    bad += neg

    def names_of(t):
        return set(t["slots"]["names"]) if "names" in t["slots"] else {t["slots"]["name"]}

    tr_n = set().union(*(names_of(t) for t in train)) if train else set()
    ev_n = set().union(*(names_of(t) for t in ev)) if ev else set()
    inter = tr_n & ev_n
    print("[4] 训练名 ∩ 评测名：%d（必须 0）· 训练名 %d · 评测名 %d"
          % (len(inter), len(tr_n), len(ev_n)))
    bad += len(inter)

    cf = contracts["T_full"]["text"]
    hit = sum(1 for p in prompts if cf in p["prompt"])
    print("[5] 训练题面含契约正文：%d（必须 0）" % hit)
    bad += hit
    with_c = sum(1 for t in train if cf in (build_prompt(t) + cf))
    print("[5b] 加契约后含正文：%d/%d（必须满 ⇒ 反证 [5] 不是恒真）" % (with_c, len(train)))
    bad += (with_c != len(train))

    # ⑥ 批量题字段逐项核对（⛔ 不靠「都是 10 个字段」就放行）
    fb = 0
    for t in train:
        if not t["sub_axis"].startswith("stock_l1_batch"):
            continue
        want = {"股%d" % (i + 1): v for i, v in enumerate(t["slots"]["l1s"])}
        if t["criteria"]["fields"] != want:
            fb += 1
    print("[6] 批量题字段与 slots 不符：%d（必须 0）" % fb)
    bad += fb

    if bad:
        print("\n⛔ 自证不全绿（%d 项）⇒ 不落盘" % bad)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("tasks.jsonl", train), ("y_hard.jsonl", ys), ("train_prompts.jsonl", prompts)):
        (OUT / name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                                encoding="utf-8")
    (OUT / "EVAL_ONLY.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in ev) + "\n", encoding="utf-8")
    # ⭐ 引擎（`mc4_probe_eval.py::load_rows`）只认 `<corpus>/tasks.jsonl`
    #   ⇒ ev 那半必须另立一个目录、文件名就叫 tasks.jsonl，否则 `--corpus` 指不过去。
    #   ⚠ 放在**另一个目录**（⛔ 不写回 RULER 根）：那个目录是尺子的产出，⛔ 不许被本件覆盖。
    EC = RULER / "eval"
    EC.mkdir(parents=True, exist_ok=True)
    (EC / "tasks.jsonl").write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in ev) + "\n", encoding="utf-8")
    # ⭐ **训练面**探针：50 条 ex（见过的名字）。用来看两件事：
    #   ① 学生「见过 vs 没见过」差多少（`ex` 高 `ev` 低 ⇒ 学的是记忆，不是规则）；
    #   ② 底模在 ex 上也一样差 ⇒ 证明 ev 的低分**不是**留出造成的（⛔ 没有泄漏）。
    #   ⚠ 它不是评测集，⛔ 不许拿它当判决分母（判决只在 ev 上）。
    exs = [t for t in train if t["sub_axis"] == "stock_l1_single"]
    step = max(1, len(exs) // 50)
    probe = [exs[i] for i in range(0, len(exs), step)][:50]
    (OUT / "EX_PROBE_IDS.txt").write_text(
        "\n".join(t["id"] for t in probe) + "\n", encoding="utf-8")
    (OUT / "MANIFEST.json").write_text(json.dumps({
        "ruler": str(RULER),
        "n_train": len(train), "n_eval_holdout": len(ev),
        "n_train_single": sum(1 for t in train if t["sub_axis"] == "stock_l1_single"),
        "n_train_batch": sum(1 for t in train if t["sub_axis"].startswith("stock_l1_batch")),
        "holdout": "name-level，按 slots.split=='ev'；训练名与评测名交集必须为空",
        "label_source": "tasks.jsonl 的 criteria.fields（源自 market_data.db::stocks.industry_sw_l1）—— ⛔ 不是老师给的",
        "prompt_source": "evals/run.py:build_prompt 原样，**裸题面**（无契约）",
        "built_with": sys.executable,
        "prompt_len_example": len(build_prompt(train[0])),
        "eval_corpus": str(EC / "tasks.jsonl") + "（ev 半，供 `--corpus` 指过去）",
        "instrument_guard": "本题型为 extract ⇒ build_prompt 不追加 tools_hint，F19 那条在本文件结构性不适用",
        "claim_boundary": ("角色：知识库 58882 字装不进学生 32768 token 上下文 ⇒ 学生只能用权重、老师可查表。"
                           "⛔ 不许写成『推理更强』；批量轴赢只能写成『批量检索稳定性』。"),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 %s（train %d / eval 隔离 %d）" % (OUT, len(train), len(ev)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
