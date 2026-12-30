# -*- coding: utf-8 -*-
"""R+2 开训前的**长度体检**：抽取题在 `--config full`（`seq=1024`）下放得下吗？

⚠ 为什么这必须先量（准则 01：先量再改）：
   训练器 `mc4_qlora_train.encode()` 在 `len(ids_f) > seq` 时**从左边砍题面**，
   砍到答案放得下为止；答案本身放不下就**丢样本**。
   而公告的**证券代码/证券简称就在正文开头** —— 从左边砍 = 把题砍成不可答，
   学生学到的是「没有代码的公告」←→ 判据却要代码。
   ⇒ 若大多数抽取行都被左砍，「抽取面训不上来」的结论会**归因错**（写成「模型能力」，
      真因是「训练时题面被砍」）。

本件只读快照/语料 + tokenizer，⛔ 不训练、不写语料。

用法：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_r2_seq_fit_20261027.py
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
R2 = REPO / "logs/tmp/_mc4/r2_corpus_20261027"
V5 = REPO / "logs/tmp/_mc4/magnet_corpus_v5_axes_20261026"
SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"


def resolve_snap() -> str:
    c = sorted(glob.glob(SNAP7B_GLOB))
    if not c:
        raise SystemExit("⛔ 找不到底模快照")
    return c[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, action="append", default=[])
    a = ap.parse_args()

    sys.path.insert(0, str(REPO / "evals"))
    from run import SYSTEM, build_prompt            # noqa: E402  ⛔ 与训练/评测同一个函数
    from transformers import AutoTokenizer          # noqa: E402

    snap = resolve_snap()
    tok = AutoTokenizer.from_pretrained(snap)
    seq = 1024                                      # = mc4_qlora_train.CFGS["full"]["seq"]
    print("[tokenizer] %s" % snap)
    print("[seq] %d（--config full）" % seq)

    def measure(key: str, rows):
        fits = trimmed = dropped = 0
        tok_p, tok_a, tok_all = [], [], []
        for r in rows:
            msgs = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": r["prompt"]},
                    {"role": "assistant", "content": json.dumps(r["answer"], ensure_ascii=False)}]
            full = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
            pre = tok.apply_chat_template(msgs[:2], tokenize=False, add_generation_prompt=True)
            nf = len(tok(full, add_special_tokens=False).input_ids)
            np_ = len(tok(pre, add_special_tokens=False).input_ids)
            na = len(tok(msgs[2]["content"], add_special_tokens=False).input_ids) + 1
            tok_p.append(np_); tok_a.append(na); tok_all.append(nf)
            if nf <= seq:
                fits += 1
            elif seq - na >= 1:
                trimmed += 1
            else:
                dropped += 1
        n = len(rows)
        s = sorted(tok_all)
        print("  %-14s n=%4d · 放得下 %4d (%.1f%%) · **左砍** %4d (%.1f%%) · 丢掉 %3d"
              % (key, n, fits, 100.0 * fits / n, trimmed, 100.0 * trimmed / n, dropped))
        print("                 总 token 中位 %5d · 最短 %4d · 最长 %5d · 题面中位 %4d · 答案中位 %3d"
              % (s[n // 2], s[0], s[-1],
                 sorted(tok_p)[n // 2], sorted(tok_a)[n // 2]))
        return {"n": n, "fits": fits, "trimmed": trimmed, "dropped": dropped,
                "median_total_tokens": s[n // 2], "max_total_tokens": s[-1]}

    # ── v5 基线 ──
    tk = [json.loads(l) for l in (V5 / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    tp = {json.loads(l)["id"]: json.loads(l)["prompt"]
          for l in (V5 / "train_prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    yh = {json.loads(l)["id"]: json.loads(l)["y_hard"]
          for l in (V5 / "y_hard.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    v5rows = [{"prompt": tp[t["id"]], "answer": yh[t["id"]]} for t in tk]
    print("\n[v5 语料]")
    r_v5 = measure("v5", v5rows)

    # ── R+2 抽取题 ──
    print("\n[R+2 抽取题]")
    out = {}
    for n in (a.n or [300, 900]):
        p = R2 / ("ext_N%d.jsonl" % n)
        if not p.exists():
            print("  ⛔ 缺 %s（先跑 `_r2_build_ext_corpus_20261027.py --build`）" % p.name)
            return 2
        recs = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        rows = [{"prompt": build_prompt(r), "answer": r["y"]} for r in recs]
        out["N=%d" % n] = measure("ext N=%d" % n, rows)

    print("\n[提示] 左砍会砍掉正文开头（证券代码行在那儿）⇒ 若这一栏不为 0，"
          "R+2 的训练配置需先决定「加长 seq」还是「换更短的文档」——⛔ 不许直接开训。")
    print(json.dumps({"v5": r_v5, **out}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
