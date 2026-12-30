# -*- coding: utf-8 -*-
"""**零 GPU** 的长度探针：`arms_L0_rat`（957 行带 SUFFIX 理由 + 255 行裸题面）能不能塞进 seq=1024？

═══ 为什么先量这个 ═══
§16.4 的两格式 SFT 只是**设计**。若 SUFFIX + `{"reasoning", "answer"}` 让样本超过 seq，
冻结的 `encode()` 会**从左边砍题面**（砍到放得下），砍不进去就 `return None` ⇒ 丢样本。
这两件事都会**静默改变训练分布**（尤其是「题面被砍」——它不报错、不计数，只是少了开头几行工具 schema）。
⇒ 在花 5 小时 GPU 之前，必须先数出来：**丢几条、砍几条、理由占多少监督 token**。

═══ 用什么判 ═══
⭐ 逐字复用冻结的 `T.load_corpus`（做**对照基线**）与 `T.encode`（遮罩规则唯一生产者）。
本件**只加一个 loader**（允许题面 = `build_prompt(task)` + SUFFIX），其余全部原样调用。

用法（⚠ 必须用 train-qlora venv 的 python，GPU 不参与）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 evals/_mc4_rat_length_probe.py --selftest
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 evals/_mc4_rat_length_probe.py
  ⚠ 裸 `python`(3.14.6) 缺 structlog ⇒ `build_prompt` 静默降级 ⇒ 题面短 1247 字节 ⇒ 假红。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(HERE))
import mc4_qlora_train as T                                        # noqa: E402
from run import build_prompt                                       # noqa: E402
from _mc4_rationale_distill import SUFFIX                          # noqa: E402


def load_corpus_rat(cdir: pathlib.Path) -> list[dict]:
    """与 `T.load_corpus` **逐字同序**，只把「题面必须逐字节等于 build_prompt」放宽为
    「题面 == build_prompt 或 build_prompt + SUFFIX」。⛔ 其它任何差异都是红。"""
    def _jsonl(n):
        p = cdir / n
        if not p.exists():
            raise SystemExit(f"⛔ 缺件 {p}")
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]

    tasks = {t["id"]: t for t in _jsonl("tasks.jsonl")}
    ys = {y["id"]: y["y_hard"] for y in _jsonl("y_hard.jsonl")}
    pr = {p["id"]: p["prompt"] for p in _jsonl("train_prompts.jsonl")}
    if not (set(tasks) == set(ys) == set(pr)):
        raise SystemExit("⛔ 三份件的 id 集合不一致 ⇒ 不许开始训练")
    rows = []
    for tid, t in tasks.items():
        want = build_prompt(t)
        got = pr[tid]
        if got == want:
            kind = "plain"
        elif got == want + SUFFIX:
            kind = "reasoned"
        else:
            raise SystemExit(f"⛔ {tid} 的题面既不是 build_prompt(task) 也不是它 + SUFFIX "
                             f"（多出 {len(got) - len(want)} 字节）")
        rows.append({"id": tid, "type": t["type"], "prompt": got,
                     "answer": ys[tid], "kind": kind})
    return rows


def _tok():
    """⭐ 用**训练器实际会用的**那个 tokenizer（7B snapshot），⛔ 不用 `T.SNAP`（那是 3B 默认）。"""
    import glob
    import os
    from transformers import AutoTokenizer
    c = [d for d in glob.glob(r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*")
         if os.path.isfile(os.path.join(d, "config.json"))]
    if not c:
        raise SystemExit("⛔ 找不到 7B snapshot")
    snap = sorted(c, key=lambda d: os.path.getmtime(os.path.join(d, "config.json")))[-1]
    print("tokenizer =", snap)
    tok = AutoTokenizer.from_pretrained(snap)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok


def measure(tok, rows, seq):
    """返回逐行读数。⛔ 不解释，只量。"""
    out = []
    for r in rows:
        ids, labs = T.encode(tok, r, seq=10 ** 9)          # ⭐ 先不截断 ⇒ 拿真实全长
        n_sup = sum(1 for x in labs if x != -100)
        # 理由段 / 答案段各自占多少监督 token：按 assistant 内容切成两半再 tokenize
        ans = r["answer"]
        if isinstance(ans, dict) and "reasoning" in ans:
            n_reason = len(tok(json.dumps(ans["reasoning"], ensure_ascii=False),
                               add_special_tokens=False).input_ids)
            n_ans = len(tok(json.dumps(ans["answer"], ensure_ascii=False),
                            add_special_tokens=False).input_ids)
        else:
            n_reason, n_ans = 0, len(tok(json.dumps(ans, ensure_ascii=False),
                                         add_special_tokens=False).input_ids)
        out.append({"id": r["id"], "type": r["type"], "kind": r.get("kind", "baseline"),
                    "n_tok": len(ids), "n_sup": n_sup,
                    "n_reason": n_reason, "n_ans": n_ans,
                    "fits": len(ids) <= seq,
                    "truncated_prompt": len(ids) > seq})
    return out


def report(rows_m):
    seq = T.CONFIGS["full"]["seq"]
    n = len(rows_m)
    over = [m for m in rows_m if not m["fits"]]
    # ⭐ 真丢弃 = **assistant 段本身**就放不下（`encode` 的 `room < 1` 分支）；⛔ 不是我猜的
    dropped = [m for m in rows_m if m["n_sup"] > seq]
    by_kind = {}
    for m in rows_m:
        d = by_kind.setdefault(m["kind"], {"n": 0, "over": 0, "sup": 0, "reason": 0})
        d["n"] += 1
        d["over"] += 0 if m["fits"] else 1
        d["sup"] += m["n_sup"]
        d["reason"] += m["n_reason"]
    lens = sorted(m["n_tok"] for m in rows_m)
    print("行数 %d · seq=%d" % (n, seq))
    print("总长 最小 %d · 中位 %d · p90 %d · 最大 %d"
          % (lens[0], lens[n // 2], lens[int(n * 0.9)], lens[-1]))
    print("超长（必须砍题面）%d 条 · 其中答案本身就超长（丢弃）%d 条" % (len(over), len(dropped)))
    for k, d in sorted(by_kind.items()):
        print("  %-9s n=%4d  超长=%4d  监督token合计=%8d  其中理由=%8d (%.1f%%)"
              % (k, d["n"], d["over"], d["sup"], d["reason"],
                 100.0 * d["reason"] / max(1, d["sup"])))
    if over:
        worst = sorted(over, key=lambda m: -m["n_tok"])[:5]
        print("  最长的 5 条：", [(m["id"], m["n_tok"]) for m in worst])
    return len(dropped)


def selftest() -> int:
    import tempfile
    fails = 0
    tasks = {"a": {"id": "a", "type": "classify", "input": "题面A",
                   "criteria": {"labels": ["x", "y"], "label": "x"}, "prompt": "P"}}
    base = build_prompt(tasks["a"])

    def _mk(d, prompt):
        d.mkdir(parents=True, exist_ok=True)
        (d / "tasks.jsonl").write_text(json.dumps(tasks["a"], ensure_ascii=False) + "\n",
                                       encoding="utf-8", newline="\n")
        (d / "train_prompts.jsonl").write_text(
            json.dumps({"id": "a", "prompt": prompt}, ensure_ascii=False) + "\n",
            encoding="utf-8", newline="\n")
        (d / "y_hard.jsonl").write_text(
            json.dumps({"id": "a", "y_hard": {"label": "x"}}, ensure_ascii=False) + "\n",
            encoding="utf-8", newline="\n")

    with tempfile.TemporaryDirectory() as td:
        # ① 已知该绿：裸题面 / +SUFFIX 两种都必须被正确分类
        for i, p, want_kind in [("裸", base, "plain"), ("+SUFFIX", base + SUFFIX, "reasoned")]:
            d = pathlib.Path(td) / ("ok" + str(len(i)))
            _mk(d, p)
            rows = load_corpus_rat(d)
            ok = rows[0]["kind"] == want_kind and rows[0]["prompt"] == p
            print("  ①已知该绿 %-8s ⇒ kind=%s 期望 %s ⇒ %s"
                  % (i, rows[0]["kind"], want_kind, "PASS" if ok else "FAIL"))
            fails += 0 if ok else 1
        # ② 已知坏：题面多一个空格 ⇒ 必须 refuse
        d = pathlib.Path(td) / "bad1"
        _mk(d, base + " ")
        try:
            load_corpus_rat(d)
            print("  ②已知坏·题面多一个空格 ⇒ 未拒 ⇒ FAIL")
            fails += 1
        except SystemExit as e:
            print("  ②已知坏·题面多一个空格 ⇒ 拒收（%s…）⇒ PASS" % str(e)[:26])
        # ③ 已知坏：双 SUFFIX ⇒ 必须 refuse（防「任意后缀都能过」）
        d = pathlib.Path(td) / "bad2"
        _mk(d, base + SUFFIX + SUFFIX)
        try:
            load_corpus_rat(d)
            print("  ③已知坏·双 SUFFIX ⇒ 未拒 ⇒ FAIL")
            fails += 1
        except SystemExit:
            print("  ③已知坏·双 SUFFIX ⇒ 拒收 ⇒ PASS")
    print("SELFTEST:", "PASS" if fails == 0 else "FAIL")
    return 0 if fails == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--corpus", default="logs/tmp/_mc4/arms_L0_rat")
    ap.add_argument("--baseline", default="logs/tmp/_mc4/arms_L0")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    rows = load_corpus_rat((REPO / a.corpus).resolve())
    print("loader：%d 行（reasoned %d / plain %d）"
          % (len(rows), sum(r["kind"] == "reasoned" for r in rows),
             sum(r["kind"] == "plain" for r in rows)))
    tok = _tok()
    m = measure(tok, rows, T.CONFIGS["full"]["seq"])
    n_over = report(m)

    # ⭐ 对照：同一把 tokenizer 量**基线语料**（无 SUFFIX）⇒ 分开「SUFFIX 带来的增长」与「本来就这么长」
    base_rows = T.load_corpus((REPO / a.baseline).resolve())
    mb = measure(tok, base_rows, T.CONFIGS["full"]["seq"])
    lb = sorted(x["n_tok"] for x in mb)
    print("基线 %s：中位 %d · p90 %d · 最大 %d · 超长 %d"
          % (a.baseline, lb[len(lb) // 2], lb[int(len(lb) * 0.9)], lb[-1],
             sum(1 for x in mb if not x["fits"])))
    # ⭐ 逐 id 配对差（SUFFIX 的净增量）
    bb = {x["id"]: x["n_tok"] for x in mb}
    diffs = sorted(x["n_tok"] - bb[x["id"]] for x in m if x["kind"] == "reasoned")
    print("SUFFIX 净增 token（reasoned 行）：中位 %d · p90 %d · 最大 %d"
          % (diffs[len(diffs) // 2], diffs[int(len(diffs) * 0.9)], diffs[-1]))
    out = REPO / "logs/tmp/_mc4/rat_length_probe.json"
    out.write_text(json.dumps({"rows": m, "baseline": mb}, ensure_ascii=False), encoding="utf-8")
    print("落盘", out)
    return 0 if n_over == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
