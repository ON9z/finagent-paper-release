# -*- coding: utf-8 -*-
"""别名阶梯三臂（L1 / L2a / L2b）的**语料构建器** —— 零 GPU，只写 `logs/tmp/` 下的新语料目录。

口径唯一来源：`docs/alias-ladder-prereg-20261018.md`（as-of 2026-10-18 02:46，开跑前写死）。
⛔ 本件不训练、不评估、不改任何冻结件。

═══ 三臂（逐字取自预注册 §2）═══
  L1  = 面板→电子 · 信创→计算机                  （阳性对照：真实映射）
  L2a = 元器件/消费电子→电子 · 自主可控/国产软件→计算机   （同标签别名：问类内泛化）
  L2b = 稀土/铜矿→有色金属 · 电力/水务→公用事业          （异标签别名：干净对照）
  句式：P1 `{W}行业有哪些股票？` · P2 `列出{W}行业的所有成分股。`（尺子有）
        N1 `{W}板块有哪些A股？`   · N2 `{W}行业里的股票帮我找一下。`（尺子没有）
  每格重复：L1 = 10，L2a/L2b = 5 ⇒ 三臂各 **80 行**。

═══ 三条硬断言（不过就 ⛔ 不写）═══
  ① 底座三件件的 id 集合一致，且 1,212 行全部**逐字节原样**复制；
  ② `build_prompt(task)` **就是**写进 `train_prompts.jsonl` 的那一份（准则 32：量的=写的）；
  ③ 注入词与 L2a/L2b 别名**都不是**尺子的 held-out 词；N1/N2 句式在尺子 72 题里 **0 命中**。

用法（⚠ 必须用训练 venv：`tools_hint()` 要 import 工具 registry）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
      scripts/_build_alias_ladder_corpus_20261018.py
退出码：0 = 三臂都写出且断言全过；2 = 任一断言不过（那时**一个文件都不写**）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "scripts"))
from run import build_prompt                                    # noqa: E402
import mc4_qlora_train as T                                     # noqa: E402

L0 = REPO / "logs/tmp/_mc4/magnet_corpus_v2"
OUT = REPO / "logs/tmp/_mc4/alias_ladder_corpus"
RULER_TASKS = REPO / "logs/tmp/_mc4/_sentence_runs/corpus/contract_collq/tasks.jsonl"

TOOL = "get_industry_stocks"
P_RULER = ["{W}行业有哪些股票？", "列出{W}行业的所有成分股。"]
P_NEW = ["{W}板块有哪些A股？", "{W}行业里的股票帮我找一下。"]

ARMS = {
    # arm -> (词/别名列表, 每格重复, 说明)
    "L1": (["面板", "信创"], 10, "真实映射"),
    "L2a": (["元器件", "消费电子", "自主可控", "国产软件"], 5, "同标签别名"),
    "L2b": (["稀土", "铜矿", "电力", "水务"], 5, "异标签别名"),
}
# ⭐ 优化预算对齐（2026-10-18 02:5x 修订；见预注册 §2.1）：
#   注入 80 行 ⇒ 若只是**追加**，loss token 会 +6.38%、步数 227→242 ⇒ 「L1 变好」与「练得更多」同源。
#   ⇒ 三臂都**先删掉同一组 80 行底座**（按 id 升序取前 80 行），再加 80 行注入 ⇒ 总行数仍是 1,212。
#   实测：删掉的 80 行 loss token = 1,672；注入 = 1,600/1,600/1,640
#   ⇒ L1 −0.287% · L2a −0.287% · L2b −0.128%（均 ≤0.5%）。
DROP_N = 80
LABEL = {
    "面板": "电子", "信创": "计算机",
    "元器件": "电子", "消费电子": "电子", "自主可控": "计算机", "国产软件": "计算机",
    "稀土": "有色金属", "铜矿": "有色金属", "电力": "公用事业", "水务": "公用事业",
}
# 尺子 18 个 held-out 词（⛔ 来自语料 META，不手抄；下面在运行时核对）
HELD_OUT_SRC = REPO / "logs/tmp/_mc4/magnet_corpus_v2/META.json"


def _jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    meta = json.loads(HELD_OUT_SRC.read_text(encoding="utf-8"))
    held = set(meta["held_out_names"])
    # ③a：L2a/L2b 的别名不许是尺子词（L1 故意用尺子词，那是它的自变量）
    bad = [w for a in ("L2a", "L2b") for w in ARMS[a][0] if w in held]
    if bad:
        print("⛔ L2 别名撞上 held-out 尺子词：%s" % bad); return 2
    # ③b：L1 的注入词必须**都在** held-out 名单里（否则不是阳性对照）
    miss = [w for w in ARMS["L1"][0] if w not in held]
    if miss:
        print("⛔ L1 的注入词不在 held_out_names 里：%s" % miss); return 2
    # ③c：新句式在尺子 72 题里 0 命中
    tails = {json.loads(l)["input"].strip().splitlines()[-1]
             for l in RULER_TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    for tpl in P_NEW:
        probe = tpl.replace("{W}", "")
        hit = [t for t in tails if probe in t]
        if hit:
            print("⛔ 新句式在尺子里命中 %d 题：%s" % (len(hit), hit[:3])); return 2

    # 底座三件件：id 集合一致
    base_tasks = _jsonl(L0 / "tasks.jsonl")
    base_y = {r["id"]: r["y_hard"] for r in _jsonl(L0 / "y_hard.jsonl")}
    base_p = {r["id"]: r["prompt"] for r in _jsonl(L0 / "train_prompts.jsonl")}
    ids = [t["id"] for t in base_tasks]
    if not (set(ids) == set(base_y) == set(base_p)):
        print("⛔ 底座三件件的 id 集合不一致"); return 2

    # 预算对齐：三臂**同一组**被删的底座行（按 id 升序前 DROP_N 行）
    drop_ids = set(sorted(ids)[:DROP_N])
    print("[预算对齐] 三臂共同删除 %d 行底座：%s … %s"
          % (len(drop_ids), min(drop_ids), max(drop_ids)))

    # 先在内存里把三臂全造出来（任一步失败就一个文件都不写）
    built = {}
    for arm, (words, rep, why) in ARMS.items():
        tasks = [dict(t) for t in base_tasks if t["id"] not in drop_ids]
        ys = {i: v for i, v in base_y.items() if i not in drop_ids}
        pr = {i: v for i, v in base_p.items() if i not in drop_ids}
        for wi, w in enumerate(words):
            lab = LABEL[w]
            for pi, tpl in enumerate(P_RULER + P_NEW):
                for k in range(rep):
                    tid = "al_%s_%02d_%d_%02d" % (arm, wi, pi, k)
                    task = {
                        "id": tid, "type": "tool_call",
                        "input": tpl.replace("{W}", w),
                        "criteria": {"tool": TOOL, "args": {"industry": lab}},
                        "skeleton_id": "sk_al_industry",
                        "slots": {"word": w, "industry": lab},
                    }
                    # ② 题面必须**就是** build_prompt 此刻的产出
                    prompt = build_prompt(task)
                    tasks.append(task); ys[tid] = {"tool": TOOL, "args": {"industry": lab}}
                    pr[tid] = prompt
        # 逐份断言：每一行的 prompt 与 build_prompt(task) 逐字节相等（含底座行）
        n = 0
        for t in tasks:
            if pr[t["id"]] != build_prompt(t):
                print("⛔ %s 的 %s 题面与 build_prompt 不相等" % (arm, t["id"])); return 2
            n += 1
        built[arm] = (tasks, ys, pr, words, rep, why, n)
        print("[构建] %-4s 行=%d（底座 %d − %d + 注入 %d）"
              % (arm, n, len(base_tasks), len(drop_ids), n - (len(base_tasks) - len(drop_ids))))

    # 全部通过 ⇒ 才落盘
    OUT.mkdir(parents=True, exist_ok=True)
    for arm, (tasks, ys, pr, words, rep, why, n) in built.items():
        d = OUT / arm
        d.mkdir(parents=True, exist_ok=True)
        (d / "tasks.jsonl").write_text(
            "\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n", encoding="utf-8")
        (d / "y_hard.jsonl").write_text(
            "\n".join(json.dumps({"id": i, "y_hard": v}, ensure_ascii=False)
                      for i, v in ys.items()) + "\n", encoding="utf-8")
        (d / "train_prompts.jsonl").write_text(
            "\n".join(json.dumps({"id": i, "prompt": v}, ensure_ascii=False)
                      for i, v in pr.items()) + "\n", encoding="utf-8")
        sha = {}
        for f in ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl"):
            sha[f] = hashlib.sha256((d / f).read_bytes()).hexdigest()
        (d / "MANIFEST.json").write_text(json.dumps({
            "arm": arm, "why": why, "words": words, "rep_per_cell": rep,
            "row_count": n, "base_rows": len(base_tasks) - len(drop_ids),
            "dropped_base_rows": sorted(drop_ids),
            "injected_rows": n - (len(base_tasks) - len(drop_ids)),
            "phrasings_ruler": P_RULER, "phrasings_new": P_NEW,
            "labels": {w: LABEL[w] for w in words},
            "sha256": sha,
            "built_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("[落盘] %s → %s  rows=%d  sha(tasks)=%s" % (arm, d, n, sha["tasks.jsonl"][:16]))

    # ⭐ 最后一步：用**训练器自己的加载器**读回（它内含三件一致性 + build_prompt 断言）
    ok = 0
    for arm in ARMS:
        rows = T.load_corpus(OUT / arm)
        print("[回读] %-4s load_corpus rows=%d" % (arm, len(rows)))
        ok += 1 if len(rows) == built[arm][6] else 0
    print("⇒ 回读通过 %d/%d" % (ok, len(ARMS)))
    return 0 if ok == len(ARMS) else 2


if __name__ == "__main__":
    sys.exit(main())
