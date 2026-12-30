# -*- coding: utf-8 -*-
"""`arms_L0_rat` 的**训练入口**：在冻结的 7B 学生训练器之上，只换【语料装载】。

═══ 它为什么存在 ═══
`scripts/mc4_qlora_train.py:load_corpus()` 断言「题面必须逐字节 == `build_prompt(task)`」，
而 §16.4 的两格式语料里有 957 行是 `build_prompt(task) + SUFFIX` ⇒ 实测 rc=1。
⛔ 不改冻结件；本件把 `T.load_corpus` **猴补**成放宽版（只多允许一个 SUFFIX），
   `T.encode`（遮罩/截断/token 级断言）**原样不动** —— 逐字复用它的唯一生产者。

═══ 接线自证（准则 9：接线 ≠ 生效）═══
猴补之后**当场**读回 `T.load_corpus is load_corpus_rat`，并在训练前打印
「loader=rat · reasoned N · plain M」；⛔ 不靠「我 patch 过了」这句话。

═══ 用法（⚠ 必须用 train-qlora venv 的 python，⛔ 不是裸 `python`）═══
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 evals/_mc4_train_rat.py \
      --corpus logs/tmp/_mc4/arms_L0_rat \
      --out logs/tmp/_mc4/_arms_7b/arms_L0_rat/s20261019 --seed 20261019
  # 只验装载、⛔ 不开 GPU：加 --preflight-only
  ═══ 猴补 ②（2026-10-19 13:00 · 用户裁定「两臂都用 keep」）═══
`main()` 之后再对 `peft.get_peft_model` 包一层，给建好的模型装 `_mc4_logits_keep.install()`
（只对监督段算 logits）。实测 rat 语料 **50.66 → 4.66 s/iter**，peak_res **11300 → 9770 MiB**。
⚠ 等价性 = **bf16 归约噪声量级**（loss 相对差 ≤1.5e-7），⛔ 不是逐位相等 —— 数字见该模块 docstring。
⚠ 本件**同一实现也用于同 seed 基线臂**（`--corpus logs/tmp/_mc4/arms_L0`）⇒ 这一对之间仍只差语料。

⚠⚠ 裸 `python` = 3.14.6，**没有 structlog** ⇒ `run.build_prompt` 降级成
  「（取工具 schema 失败：…）」⇒ 题面短 1247 字节 ⇒ 本件 preflight **rc=1 假红**
  （报「题面既不是 build_prompt 也不是它 + SUFFIX」）。2026-10-19 06:2x 亲踩一次。
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(HERE))

import mc4_qlora_train as T                                        # noqa: E402
from _mc4_rat_length_probe import load_corpus_rat                   # noqa: E402  ⭐ 同一把尺，⛔ 不抄第二份

FROZEN_7B = REPO / "logs/tmp/_mc4/_train7b_student.py"


def _load_7b_module():
    """⭐ 以**模块**方式载入冻结的 7B 训练器（它的 `__main__` 保护会阻止 main() 自动跑）。"""
    spec = importlib.util.spec_from_file_location("_frozen_7b", FROZEN_7B)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="logs/tmp/_mc4/arms_L0_rat")
    ap.add_argument("--out", required=False)
    ap.add_argument("--seed", type=int, default=20261019)
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--max-steps", type=int, default=0, help=">0 = 冒烟（跑 N 个 micro-step 即停，⛔ 不落盘）")
    a = ap.parse_args()
    if not a.preflight_only and not a.out:
        raise SystemExit("⛔ 不给 --out ⇒ 不训")

    m7 = _load_7b_module()                       # ⚠ 它 import 的 T 与我这里是**同一个模块对象**
    T.load_corpus = load_corpus_rat              # ⭐ 猴补（冻结件零改动）
    if T.load_corpus is not load_corpus_rat or getattr(m7.T, "load_corpus", None) is not load_corpus_rat:
        raise SystemExit("⛔ 猴补没生效（两处 T 不是同一个模块对象）")

    # ⭐ 猴补 ②（用户 2026-10-19 13:00 裁定「两臂都用 keep」）：只对监督段算 logits。
    #   实测 rat 语料：50.66 → 4.66 s/iter · peak_res 11300 → 9770 MiB（数字与等价性见该模块 docstring）。
    #   ⛔ 不改冻结件；main() 里是 `from peft import get_peft_model`（**调用时**才取）⇒ 改 peft 模块属性即可。
    import peft
    from _mc4_logits_keep import install as _install_keep
    _gpm = peft.get_peft_model

    def _patched_gpm(*args, **kw):
        mdl = _gpm(*args, **kw)
        _install_keep(mdl)
        return mdl

    peft.get_peft_model = _patched_gpm

    cdir = (REPO / a.corpus).resolve()
    rows = T.load_corpus(cdir)
    n_reasoned = sum(1 for r in rows if r.get("kind") == "reasoned")
    n_plain = len(rows) - n_reasoned
    print("[rat] loader=rat（已读回确认）· corpus=%s" % cdir)
    print("[rat] rows=%d · reasoned=%d · plain=%d" % (len(rows), n_reasoned, n_plain))
    if n_reasoned == 0:
        print("[rat] ⚠ 一行 SUFFIX 都没有 ⇒ 这不是 rat 语料（普通的可走冻结入口）")
    if a.preflight_only:
        print("[rat] PREFLIGHT OK（⛔ 未开 GPU）")
        return 0

    # ⭐ 训练循环、超参、遮罩全部走冻结的 7B 入口 ⇒ 与 arms_L0 臂**同一切片**
    sys.argv = ["_train7b_student.py", "--corpus", str(a.corpus), "--out", a.out,
                "--config", "full", "--seed", str(a.seed), "--max-steps", str(a.max_steps)]
    return m7.main()


if __name__ == "__main__":
    sys.exit(main())
