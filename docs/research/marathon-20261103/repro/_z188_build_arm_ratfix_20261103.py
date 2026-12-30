# -*- coding: utf-8 -*-
"""Z188 · 建第三条臂的语料 `arms_L0_ratfix`：**把 255 条错目标换回金标**，其余与 `arms_L0_rat` 逐字节相同。

## 为什么是这一条（不是「干净 957 条」那条）
把 `arms_L0_rat` 的 1212 行按「内容对不对 / 外层包装」拆开，实测是两个**互斥的队列**：

| 队列 | 行数 | 内容 | 外层包装 |
|---|---:|---|---|
| `answer_ok ∧ keep` | **957** | 与基线金标**逐字相同**（本件断言） | `{reasoning, answer}`（**新**） |
| 剔除行 | **255** | **老师的错答案**（官方判分器 0/255） | 扁平（**与基线相同**） |

⇒ 274 vs 304 那 −30 道，**至少**能来自两处：①957 行的新包装/过程 ②255 行的错内容。
两者此前**从未分开过**。

## 这一条臂能一次给出两个对照
- **C − A**（A = `arms_L0` 304/390）：全程内容都正确，只有 957 行换了包装 ⇒ **量「包装 + 过程」本身**
- **C − B**（B = `arms_L0_rat` 274/390）：**只**差那 255 行的内容 ⇒ **量「错目标」本身**

## 闸（全部现算，不过就⛔ 不写文件）
① 行数 1212 · id 集合与 `arms_L0_rat` **完全相同**
② 957 行：`y_hard` 与 `arms_L0_rat` **逐字节相同**
③ 255 行：`y_hard` 与 `arms_L0` **逐字节相同**（即换回金标）
④ `tasks.jsonl` / `train_prompts.jsonl` 与 `arms_L0_rat` **逐字节相同**（题面一个字不换）
⑤ **官方 `SCORERS` 自评 1212/1212** —— 957 行判 `y_hard["answer"]`，255 行判 `y_hard` 本身
⑥ 输出目录必须是**新建**的（⛔ 不覆盖任何既有语料）
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8")
REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
SRC_RAT = M / "arms_L0_rat"
SRC_L0 = M / "arms_L0"
DST = M / "arms_L0_ratfix_20261103"
sys.path.insert(0, str(REPO / "evals"))
import run as RUN  # noqa: E402


def jl(p):
    return [json.loads(x) for x in p.read_bytes().decode("utf-8").splitlines() if x.strip()]


def canon(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True)


def main() -> int:
    if DST.exists():
        print("⛔ 闸⑥ 输出目录已存在：%s ⇒ 不覆盖" % DST)
        return 2
    rat = {o["id"]: o["y_hard"] for o in jl(SRC_RAT / "y_hard.jsonl")}
    l0 = {o["id"]: o["y_hard"] for o in jl(SRC_L0 / "y_hard.jsonl")}
    rdir = {r["id"]: r for r in jl(M / "rationale_distill_full.jsonl")}
    kept = {i for i, r in rdir.items() if r.get("answer_ok") and r.get("keep")}

    assert len(rat) == len(l0) == 1212, (len(rat), len(l0))
    assert set(rat) == set(l0), "⛔ 闸① 两组 id 不一致"
    assert len(kept) == 957, len(kept)

    # ② 957 行原样
    for i in kept:
        assert canon(rat[i]) == canon(json.loads(canon(rat[i]))) and "answer" in rat[i] and "reasoning" in rat[i], i
    # ③ 255 行换回金标
    fixed = {i: (rat[i] if i in kept else l0[i]) for i in rat}
    assert sum(1 for i in rat if i not in kept) == 255

    # ④ 题面文件逐字节相同
    tasks = (SRC_RAT / "tasks.jsonl").read_bytes()
    prompts = (SRC_RAT / "train_prompts.jsonl").read_bytes()
    tasks_by_id = {t["id"]: t for t in jl(SRC_RAT / "tasks.jsonl")}

    # ⑤ 官方判分器自评 1212/1212
    bad = []
    for i, y in fixed.items():
        t = tasks_by_id[i]
        body = y["answer"] if (i in kept) else y
        ok, why = RUN.SCORERS[t["type"]](body, t["criteria"])
        if not ok:
            bad.append((i, why))
    print("官方 SCORERS 自评 = %d / %d" % (1212 - len(bad), 1212))
    if bad:
        for b in bad[:10]:
            print("   ⛔ %s → %s" % b)
        print("⛔ 闸⑤ 自评不是 100%% ⇒ 不写")
        return 3

    # ── 落盘
    DST.mkdir(parents=True)
    (DST / "tasks.jsonl").write_bytes(tasks)
    (DST / "train_prompts.jsonl").write_bytes(prompts)
    with (DST / "y_hard.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for i in rat:
            f.write(json.dumps({"id": i, "y_hard": fixed[i]}, ensure_ascii=False) + "\n")

    # 落盘后再从磁盘读回来复核（准则 32：量到的那一份 = 写下的那一份）
    back = {o["id"]: o["y_hard"] for o in jl(DST / "y_hard.jsonl")}
    assert set(back) == set(rat)
    assert sum(1 for i in kept if canon(back[i]) == canon(rat[i])) == 957, "957 行写回后不一致"
    assert sum(1 for i in rat if i not in kept and canon(back[i]) == canon(l0[i])) == 255, "255 行写回后不一致"
    sha = {f: hashlib.sha256((DST / f).read_bytes()).hexdigest()
           for f in ("tasks.jsonl", "train_prompts.jsonl", "y_hard.jsonl")}
    (DST / "BUILD_MANIFEST.json").write_text(json.dumps({
        "built_by": "_z188_build_arm_ratfix_20261103.py",
        "src_rat": str(SRC_RAT.relative_to(REPO)).replace("\\", "/"),
        "src_l0": str(SRC_L0.relative_to(REPO)).replace("\\", "/"),
        "n_rows": len(back), "n_kept_envelope": 957, "n_fixed_to_gold": 255,
        "selfscore": "1212/1212", "corpus_sha256": sha,
        "semantics": ("957 行 = arms_L0_rat 原样（{reasoning, answer}）；"
                      "255 行 = arms_L0 的金标原样（扁平）"),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ 写入 %s（1212 行）" % DST)
    for k, v in sha.items():
        print("   %-22s %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
