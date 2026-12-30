# -*- coding: utf-8 -*-
"""把**理由蒸馏**的产物拼成一份**可直接训练**的语料目录（⛔ 不需要 GPU）。

═══ 它解决的问题 ═══
`evals/_mc4_rationale_distill.py` 产出 1,212 行（其中 957 行 `keep=True`）。
那 957 行的新信息 = **教师理由**；但冻结的 `scripts/mc4_qlora_train.py:load_corpus()`
有两条**逐字节**断言（`:83-86` prompt == `build_prompt(task)`；`:99` assistant 段前缀）
⇒ 直接吃理由语料会 `SystemExit`。本件**不改冻结件**，而是产出一份**混合语料**：

| 来源 | 行数 | user 段 | assistant 段 |
|---|---|---|---|
| `keep=True` | **957** | `build_prompt(task)` **+ SUFFIX** | `{"reasoning": 教师理由, "answer": **y_hard**}` |
| `keep=False` | **255** | `build_prompt(task)`（逐字节） | `y_hard` |

⭐ **答案一律用 `y_hard`，⛔ 不用教师答案**（实测：957 条里教师答案与 `y_hard` 逐字相等的只有
**506 / 957 = 52.9%**；其余 451 条语义等价但结构不同，例：教师多给了 `days`/`limit`）。
⇒ 本件蒸馏的**只有理由**；答案契约与 `arms_L0` **完全一致** ⇒ 评测格式不漂。

⭐ 为什么**不丢掉**那 255 行：它们是**教师答错**的题（难样本）；丢掉 = 训练分布向「教师会做的题」偏移。
它们的 gold 本来就来自 `y_hard`，⛔ 不依赖教师。

⭐ 为什么混合能保住**评测契约**：评测面送**无 SUFFIX** 的冻结题面 ⇒ 与那 255 行同形；
模型必须学会「有 SUFFIX 才写理由」。⚠ 这是**设计声明，⛔ 未实测**（GPU 被占，本件不训练）。

═══ 禁令 / 可测差别（A5 §2.5.1f 四列）═══
- **⛔ 禁止什么**：禁止给 `keep=False` 的行编一个理由；禁止任何一行的 user 段**不是**
  `build_prompt(task)` 开头；禁止把教师答案当目标。可测形态：`n_prefix_bad > 0` /
  `n_answer_not_gold > 0` / 落盘读回 != 打算写的那份 ⇒ 红。
- **⭐ 强制作出什么可测差别**：输出目录必须与 `arms_L0` **行数相同（1212）**；
  `keep=False` 的 255 行 `prompt` 与源**逐字节相等**；三件 sha256 打印出来。
- **谁生产输入**：`arms_L0/{tasks,train_prompts,y_hard}.jsonl` + `rationale_distill_full.jsonl`。
- **谁在判**：本件（`--selftest` 三投：正常 ⇒ 绿；题面被改 ⇒ 红；落盘被改 ⇒ 红）。
  ⚠ 判据的独立性：题面用 `run.build_prompt(task)` 现算，落盘用**读回字节**比 —— ⛔ 不拿同一个对象自比。

用法：
  python -X utf8 evals/_mc4_rationale_corpus.py --selftest
  python -X utf8 evals/_mc4_rationale_corpus.py --out logs/tmp/_mc4/arms_L0_rat
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from run import build_prompt                       # noqa: E402  ⭐ 题面的唯一生产者
from _mc4_rationale_distill import SUFFIX          # noqa: E402  ⭐ 复用同一个后缀，⛔ 不抄第二份


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def build(tasks: dict, ys: dict, dist: list):
    """返回 (rows, stats)。`rows` = [{id, prompt, target, kind}]。"""
    st = {"n_keep": 0, "n_plain": 0, "n_prefix_bad": 0, "n_answer_not_gold": 0,
          "n_teacher_shape_diff": 0, "bad": []}
    rows = []
    for r in dist:
        tid = r["id"]
        if tid not in tasks or tid not in ys:
            raise SystemExit("⛔ 语料行 %s 在源件里找不到" % tid)
        base = build_prompt(tasks[tid])                    # ⭐ 权威题面（现算）
        gold = ys[tid]
        if r["keep"]:
            prompt = base + SUFFIX
            target = {"reasoning": r["reasoning"], "answer": gold}
            kind = "reasoned"
            st["n_keep"] += 1
            if r["answer"] != gold:
                st["n_teacher_shape_diff"] += 1
        else:
            prompt, target, kind = base, gold, "plain"
            st["n_plain"] += 1
        if not prompt.startswith(base):
            st["n_prefix_bad"] += 1
            st["bad"].append((tid, "prefix"))
        got = target["answer"] if kind == "reasoned" else target
        if got != gold:
            st["n_answer_not_gold"] += 1
            st["bad"].append((tid, "gold"))
        rows.append({"id": tid, "prompt": prompt, "target": target, "kind": kind})
    return rows, st


def write_dir(out: pathlib.Path, rows: list, tasks_text: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "tasks.jsonl").write_text(tasks_text, encoding="utf-8", newline="\n")
    with (out / "train_prompts.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps({"id": r["id"], "prompt": r["prompt"]}, ensure_ascii=False) + "\n")
    with (out / "y_hard.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps({"id": r["id"], "y_hard": r["target"]}, ensure_ascii=False) + "\n")


def verify_dir(out: pathlib.Path, rows: list, tasks_text: str) -> list:
    """⭐ 从**盘上读回**比，⛔ 不拿内存里那份自比（准则 32 + CRLF 教训）。"""
    bad = []
    if (out / "tasks.jsonl").read_text(encoding="utf-8") != tasks_text:
        bad.append(("<tasks>", "tasks_not_byte_equal"))
    pr = {json.loads(l)["id"]: json.loads(l)["prompt"] for l in
          (out / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    ys = {json.loads(l)["id"]: json.loads(l)["y_hard"] for l in
          (out / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    if set(pr) != {r["id"] for r in rows} or set(ys) != {r["id"] for r in rows}:
        bad.append(("<ids>", "id_set_mismatch"))
    for r in rows:
        if pr.get(r["id"]) != r["prompt"]:
            bad.append((r["id"], "prompt_readback"))
        if ys.get(r["id"]) != r["target"]:
            bad.append((r["id"], "target_readback"))
    return bad


# ───────────────────────────────────────────────────────── 自证（准则 10：双向）
def selftest() -> int:
    import tempfile
    tasks = {"a": {"id": "a", "type": "classify", "input": "题面A",
                   "criteria": {"labels": ["x", "y"], "label": "x"}, "prompt": "P"},
             "b": {"id": "b", "type": "classify", "input": "题面B",
                   "criteria": {"labels": ["x", "y"], "label": "y"}, "prompt": "Q"}}
    ys = {"a": {"label": "x"}, "b": {"label": "y"}}
    dist = [{"id": "a", "keep": True, "reasoning": "理由" * 50, "answer": {"label": "x", "extra": 1}},
            {"id": "b", "keep": False}]
    fails = 0

    rows, st = build(tasks, ys, dist)
    want_a = build_prompt(tasks["a"]) + SUFFIX
    ok = (st["n_keep"] == 1 and st["n_plain"] == 1 and not st["bad"]
          and rows[0]["prompt"] == want_a
          and rows[0]["target"]["answer"] == ys["a"]          # ⭐ 答案是 gold 不是教师答案
          and rows[1]["prompt"] == build_prompt(tasks["b"])
          and rows[1]["target"] == ys["b"])
    print("  ①已知该绿（1 有理由 + 1 无理由）⇒ bad=%d、教师形状不同=%d 期望 0/1 ⇒ %s"
          % (len(st["bad"]), st["n_teacher_shape_diff"], "PASS" if ok else "FAIL"))
    fails += 0 if ok else 1

    # ② 已知坏：「源件里存的题面」与 build_prompt(task) 脱钩（一个字节）⇒ main() 的漂移闸必须红
    #    ⚠ 不能用改 task 的办法造这个坏样本：build_prompt 现算 ⇒ 改了 task 两边一起变，**恒绿**
    src_pr = {t: build_prompt(tasks[t]) for t in tasks}
    src_pr["b"] = src_pr["b"] + " "
    drift = [t for t in tasks if src_pr[t] != build_prompt(tasks[t])]
    print("  ②已知坏·源件题面多一个空格 ⇒ 漂移闸检出 %d 条 ⇒ %s"
          % (len(drift), "PASS" if len(drift) == 1 else "FAIL"))
    fails += 0 if len(drift) == 1 else 1

    # ③ 已知坏：落盘后被人改了一个字节 ⇒ verify_dir 必须红
    with tempfile.TemporaryDirectory() as td:
        out = pathlib.Path(td) / "c"
        text = '{"id":"a"}\n{"id":"b"}\n'
        write_dir(out, rows, text)
        good = verify_dir(out, rows, text)
        p = out / "y_hard.jsonl"
        p.write_text(p.read_text(encoding="utf-8").replace('"y"', '"Y"'), encoding="utf-8", newline="\n")
        bad = verify_dir(out, rows, text)
    print("  ③落盘读回：未篡改 bad=%d（期望 0）· 改一个字节后 bad=%d（期望 >0）⇒ %s"
          % (len(good), len(bad), "PASS" if (not good and bad) else "FAIL"))
    fails += 0 if (not good and bad) else 1

    print("SELFTEST:", "PASS" if fails == 0 else "FAIL")
    return 0 if fails == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", default="logs/tmp/_mc4/arms_L0")
    ap.add_argument("--dist", default="logs/tmp/_mc4/rationale_distill_full.jsonl")
    ap.add_argument("--out", default="logs/tmp/_mc4/arms_L0_rat")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    src = ROOT / a.src

    def _jsonl(p):
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

    tasks_text = (src / "tasks.jsonl").read_text(encoding="utf-8")
    tasks = {t["id"]: t for t in _jsonl(src / "tasks.jsonl")}
    prompts = {p["id"]: p["prompt"] for p in _jsonl(src / "train_prompts.jsonl")}
    ys = {y["id"]: y["y_hard"] for y in _jsonl(src / "y_hard.jsonl")}
    if not (set(tasks) == set(prompts) == set(ys)):
        raise SystemExit("⛔ 源三件的 id 集合不一致")
    # ⭐ 源件题面必须 == build_prompt(task)：这是**它们自己**的规矩，先验一遍再谈别的
    drift = [i for i in tasks if prompts[i] != build_prompt(tasks[i])]
    print("源件题面 vs build_prompt：脱钩 %d / %d" % (len(drift), len(tasks)))
    if drift:
        raise SystemExit("⛔ 源件题面已漂（%s）⇒ 先修源，⛔ 别在建语料时掩盖" % drift[:3])

    dist = _jsonl(ROOT / a.dist)
    if {r["id"] for r in dist} != set(tasks):
        raise SystemExit("⛔ 蒸馏件与源三件 id 集合不一致（%d vs %d）"
                         % (len({r["id"] for r in dist}), len(tasks)))

    rows, st = build(tasks, ys, dist)
    print("源 %d 行 · 蒸馏件 %d 行" % (len(tasks), len(dist)))
    print("有理由 %d 行 · 无理由（原样 gold）%d 行 · 合计 %d"
          % (st["n_keep"], st["n_plain"], len(rows)))
    print("教师答案与 gold 形状不同（⛔ 已按 gold 写目标）：%d / %d"
          % (st["n_teacher_shape_diff"], st["n_keep"]))
    print("prefix 违规 %d · 目标非 gold %d" % (st["n_prefix_bad"], st["n_answer_not_gold"]))
    if st["bad"]:
        print("⛔ 坏行：", st["bad"][:5])
        return 2
    if len(rows) != len(tasks):
        print("⛔ 行数 != 源行数 ⇒ 分布被改变")
        return 2

    out = ROOT / a.out
    write_dir(out, rows, tasks_text)
    rb = verify_dir(out, rows, tasks_text)
    print("落盘读回：不一致 %d 条" % len(rb))
    if rb:
        print("⛔", rb[:5])
        return 2
    for n in ("tasks.jsonl", "train_prompts.jsonl", "y_hard.jsonl"):
        t = (out / n).read_text(encoding="utf-8")
        print("  %-20s %d 行  sha256=%s" % (n, len(t.splitlines()), _sha(t)[:16]))
    print("落盘", out)
    print("⚠ 冻结训练器的 `load_corpus` 会对有理由的 957 行报 ⛔（prompt != build_prompt）—— "
          "这是**预期**：本语料需要支持 SUFFIX 的入口，⛔ 不是去改冻结件。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
