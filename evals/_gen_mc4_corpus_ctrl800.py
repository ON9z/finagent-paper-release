# -*- coding: utf-8 -*-
"""L2 对照语料 `mc4_corpus_ctrl800` —— 出处 = DeepSeek round-36 Q1（设计 B）。

目的：把「契约覆盖」从「行数/步数/类占比」里**干净分离**出来。
    · 处理臂 F_treat = `mc4_corpus_v2`(= D1 | D_add) —— **已训好**（`sweep_v2fix/s20261011`）。
    · 对照臂 F_ctrl  = D1 | D_ctrl（本件产出）。
两臂：N 都 = 800 · epochs 都 = 3 · grad_accum 都 = 16 ⇒ steps 都 = 150 ·
      每步 16 行的**类组成矩阵 M_{b,k} 逐 step 相同**（都类块状）·
      前 512 行**内容逐行相同**（已实测 512/512）。
⇒ **唯一变量 = 那 288 行扩不扩契约覆盖**（D_add = 新契约行；D_ctrl = D1 自己的行重复）。

D_ctrl 构造（round-36 Q1 逐字）：类计数 = 覆盖层(tc132/cl108/ex48/fm0)，
行**取自 D1 自己**（`cov(x) ⊆ C1` 恒真）⇒ 不引入 C1 之外的新覆盖。
D1 类块状 ⇒ 「各类前 n_k 行」= 索引切片 D1[0:132] + D1[208:316] + D1[368:416]。

⛔ 关键坑：训练器 `load_corpus` 用 **dict 按 id 去重**（`mc4_qlora_train.py:75-79`）
⇒ 这 288 行**必须换新 id**，否则被去重掉、fallback 成 96 步（⛔ 静默改变实验）。
本件因此对所有 800 行重发 id `c8_NNNN`。

⛔ 不碰 v1/v2 语料、不改 run.py、不改训练器。
"""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
FROZEN = ROOT / "evals" / "frozen"
SRC = FROZEN / "mc4_corpus_v1"
DST = FROZEN / "mc4_corpus_ctrl800"
sys.path.insert(0, str(ROOT / "evals"))
from run import build_prompt  # noqa: E402

# round-36 Q1：D_ctrl 的类计数
NEED = {"tool_call": 132, "classify": 108, "extract": 48, "format": 0}


def _jsonl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]


def _sha(p):
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    tasks = _jsonl(SRC / "tasks.jsonl")
    ys = {y["id"]: y["y_hard"] for y in _jsonl(SRC / "y_hard.jsonl")}
    pr = {p["id"]: p["prompt"] for p in _jsonl(SRC / "train_prompts.jsonl")}
    order = [t["id"] for t in tasks]
    by_id = {t["id"]: t for t in tasks}
    if not (set(order) == set(ys) == set(pr)):
        raise SystemExit("⛔ v1 三份件 id 集不一致")

    types = [by_id[i]["type"] for i in order]
    from collections import Counter
    print("D1(N=%d) 类计数 = %s" % (len(order), dict(Counter(types))))

    # ── D_ctrl：D1 各类的「前 n_k 行」（D1 类块状 ⇒ 连续切片）──────────────────
    def first_n(t, n):
        return [i for i, tt in enumerate(types) if tt == t][:n]

    sel = []
    for t, n in NEED.items():
        got = first_n(t, n)
        if len(got) != n:
            raise SystemExit("⛔ D1 里 %s 只有 %d 行 < 需要 %d" % (t, len(got), n))
        sel += got
    sel_types = Counter(types[i] for i in sel)
    if dict(sel_types) != {k: v for k, v in NEED.items() if v}:
        raise SystemExit("⛔ D_ctrl 类计数不对: %s" % dict(sel_types))
    print("D_ctrl(288) 类计数 = %s（= 覆盖层）" % dict(sel_types))

    all_rows = list(range(len(order))) + sel          # 512 + 288
    assert len(all_rows) == 800
    # 逐 step 类组成：512+288 都类块状 ⇒ 与 v2 的 M_{b,k} 同形
    full_types = [types[i] for i in all_rows]
    assert full_types[:208] == ["tool_call"] * 208 and full_types[208:368] == ["classify"] * 160
    assert full_types[368:464] == ["extract"] * 96 and full_types[464:512] == ["format"] * 48
    assert full_types[512:644] == ["tool_call"] * 132 and full_types[644:752] == ["classify"] * 108
    assert full_types[752:800] == ["extract"] * 48
    print("✅ 800 行类块布局 = v2 逐块相同 ⇒ M_{b,k} 与处理臂逐 step 同形")

    # ── 落盘（重发 id；prompt 由 build_prompt 现算并断言 == v1 存的那份）──────
    DST.mkdir(parents=True, exist_ok=True)
    t_out, y_out, p_out = [], [], []
    for k, i in enumerate(all_rows):
        old = order[i]
        nid = "c8_%04d" % k
        task = dict(by_id[old])
        task["id"] = nid
        want = build_prompt(task)
        if want != pr[old]:
            raise SystemExit("⛔ %s→%s：build_prompt 现算 != v1 存的那份（题面漂了）" % (old, nid))
        t_out.append(task)
        y_out.append({"id": nid, "y_hard": ys[old]})
        p_out.append({"id": nid, "prompt": want})

    for name, rows in (("tasks.jsonl", t_out), ("y_hard.jsonl", y_out),
                       ("train_prompts.jsonl", p_out)):
        (DST / name).write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    man = {
        "purpose": "L2 对照臂（round-36 Q1 设计 B）：D1 | D_ctrl",
        "design": "F_ctrl = D1(512=v1 全部) | D_ctrl(288= D1 自己的行重复，类计数 tc132/cl108/ex48/fm0)",
        "source": "evals/frozen/mc4_corpus_v1",
        "composition": {"D1": 512, "D_ctrl": 288, "total": 800},
        "class_counts": {"tool_call": 340, "classify": 268, "extract": 144, "format": 48},
        "steps_full_cfg": (800 * 3) // 16,
        "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sha256": {n: _sha(DST / n) for n in
                   ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl")},
        "by": "evals/_gen_mc4_corpus_ctrl800.py",
    }
    (DST / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    print("✅ 落盘", DST)
    print("   tasks=%d  y_hard=%d  prompts=%d" % (len(t_out), len(y_out), len(p_out)))
    print("   sha:", json.dumps(man["sha256"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
